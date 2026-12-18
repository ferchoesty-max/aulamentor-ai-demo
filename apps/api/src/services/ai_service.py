import hashlib
import json
import logging
import os
import threading
import time
from datetime import datetime, timezone
from typing import Protocol

from src.core.errors import ApiError
from src.repositories.base import FirestoreRepository
from src.services.access import ROLE_ADMIN, ROLE_STUDENT, ROLE_TEACHER, assert_course_manager, can_manage_course
from src.services.analytics_service import get_course_analytics
from src.services.course_service import fetch_course
from src.services.repos import (
    courses_repo,
    enrollments_repo,
    mastery_repo,
    questions_repo,
    recommendations_repo,
)

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
PRACTICE_MASTERY_THRESHOLD = 85.0
PRACTICE_SET_SIZE = 3

ai_feedback_repo = FirestoreRepository("aiFeedback")
practice_sets_repo = FirestoreRepository("practiceSets")
practice_answers_repo = FirestoreRepository("practiceSetAnswers")
ai_usage_repo = FirestoreRepository("aiUsage")
ai_summaries_repo = FirestoreRepository("aiSummaries")

_burst_lock = threading.Lock()
_burst_windows: dict[str, list[float]] = {}


class AIClient(Protocol):
    def generate_feedback(self, context: dict) -> dict: ...
    def generate_practice(self, context: dict) -> list[dict]: ...
    def generate_summary(self, context: dict) -> dict: ...


_custom_client: AIClient | None = None


def set_ai_client(client: AIClient | None) -> None:
    """Permite inyectar un cliente de IA o doble falso en pruebas."""
    global _custom_client
    _custom_client = client


def _get_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    try:
        value = int(raw)
        return value if value > 0 else default
    except ValueError:
        return default


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d")


def _ai_configured() -> bool:
    if _custom_client is not None:
        return True
    return bool(os.getenv("ANTHROPIC_API_KEY", "").strip())


def reset_burst_limiter() -> None:
    with _burst_lock:
        _burst_windows.clear()


def _check_burst_limit(uid: str) -> None:
    limit = _get_int_env("AI_BURST_LIMIT_PER_MIN", 5)
    now = time.monotonic()
    cutoff = now - 60.0
    with _burst_lock:
        recent = [ts for ts in _burst_windows.get(uid, []) if ts > cutoff]
        if len(recent) >= limit:
            raise ApiError(
                "Demasiadas solicitudes de apoyo en poco tiempo. Intenta de nuevo en un minuto.",
                429,
                "AI_QUOTA_EXCEEDED",
            )
        recent.append(now)
        _burst_windows[uid] = recent


def _consume_daily_quota(uid: str) -> dict:
    _check_burst_limit(uid)
    user_limit = _get_int_env("AI_DAILY_LIMIT_PER_USER", 10)
    global_limit = _get_int_env("AI_DAILY_LIMIT_GLOBAL", 200)
    day = _today_key()
    user_doc_id = f"{uid}_{day}"
    global_doc_id = f"_global_{day}"

    user_doc = ai_usage_repo.find_by_id(user_doc_id)
    user_count = int(user_doc.get("count", 0)) if user_doc else 0
    if user_count >= user_limit:
        raise ApiError(
            "Alcanzaste el límite diario de solicitudes de apoyo. Intenta mañana.",
            429,
            "AI_QUOTA_EXCEEDED",
        )

    global_doc = ai_usage_repo.find_by_id(global_doc_id)
    global_count = int(global_doc.get("count", 0)) if global_doc else 0
    if global_count >= global_limit:
        raise ApiError(
            "El servicio alcanzó el límite diario global. Intenta mañana.",
            429,
            "AI_QUOTA_EXCEEDED",
        )

    now = datetime.now(timezone.utc).isoformat()
    if user_doc is None:
        ai_usage_repo.create({"uid": uid, "day": day, "count": 1, "updated_at": now}, doc_id=user_doc_id)
    else:
        ai_usage_repo.update(user_doc_id, {"count": user_count + 1})

    if global_doc is None:
        ai_usage_repo.create({"uid": "_global", "day": day, "count": 1, "updated_at": now}, doc_id=global_doc_id)
    else:
        ai_usage_repo.update(global_doc_id, {"count": global_count + 1})

    return {"used_today": user_count + 1, "daily_limit": user_limit, "remaining_today": max(0, user_limit - user_count - 1)}


def get_ai_status(user: dict) -> dict:
    user_limit = _get_int_env("AI_DAILY_LIMIT_PER_USER", 10)
    day = _today_key()
    user_doc = ai_usage_repo.find_by_id(f"{user['uid']}_{day}")
    used = int(user_doc.get("count", 0)) if user_doc else 0
    available = _ai_configured()
    return {
        "ai_available": available,
        "mode": "ai" if available else "deterministic_fallback",
        "prompt_version": PROMPT_VERSION,
        "daily_limit": user_limit,
        "used_today": used,
        "remaining_today": max(0, user_limit - used),
    }


def _build_deterministic_feedback(rec: dict, course_title: str) -> dict:
    topic = rec.get("topic", "el tema")
    score = rec.get("mastery_score", 0)
    level = rec.get("mastery_level", "requiere_refuerzo")
    activity = rec.get("activity_title", "Repaso dirigido")
    base_explanation = rec.get("explanation", "")
    if level == "requiere_refuerzo":
        action = f"Empieza resolviendo ejercicios básicos de {topic} y revisa cada error antes de pasar a mayor dificultad."
    elif level == "en_progreso":
        action = f"Ya tienes bases en {topic}; enfócate en preguntas intermedias y practica con casos variados."
    else:
        action = f"Mantienes buen dominio en {topic}; consolida con un repaso breve o ejercicios de aplicación."
    text = f"En {course_title} ({topic}), tu dominio actual es {score}/100 ({level.replace('_', ' ')}). {action} Actividad sugerida: {activity}."
    if base_explanation and len(text.split()) < 75:
        text = f"{text} {base_explanation}"
    words = text.split()
    if len(words) > 120:
        text = " ".join(words[:120]).rstrip(".,;") + "."
    return {
        "feedback": text,
        "source": "adaptive",
        "ai_available": False,
        "fallback_reason": "AI_UNAVAILABLE" if not _ai_configured() else "AI_ERROR_FALLBACK",
    }


def generate_recommendation_feedback(user: dict, recommendation_id: str) -> dict:
    rec = recommendations_repo.find_by_id(recommendation_id)
    if rec is None:
        raise ApiError("Recomendación no encontrada", 404, "RECOMMENDATION_NOT_FOUND")

    is_admin = user["role"] == ROLE_ADMIN
    is_owner = user["role"] == ROLE_STUDENT and rec.get("student_uid") == user["uid"]
    if not (is_admin or is_owner):
        raise ApiError("No tienes permiso para pedir retroalimentación de esta recomendación", 403, "FORBIDDEN")

    attempt_key = rec.get("attempt_id") or rec["id"]
    cache_id = hashlib.sha256(
        f"{rec['student_uid']}:{rec['course_id']}:{attempt_key}:{rec.get('topic', '')}:{PROMPT_VERSION}".encode("utf-8")
    ).hexdigest()[:32]

    cached = ai_feedback_repo.find_by_id(cache_id)
    if cached is not None:
        return cached

    _consume_daily_quota(user["uid"])

    course = courses_repo.find_by_id(rec.get("course_id", "")) or {}
    course_title = course.get("title", "la materia")

    # Contexto mínimo sin datos personales (sin nombre, correo ni uid).
    prompt_context = {
        "course_title": course_title,
        "topic": rec.get("topic", ""),
        "mastery_score": rec.get("mastery_score", 0),
        "mastery_level": rec.get("mastery_level", "requiere_refuerzo"),
        "activity_title": rec.get("activity_title", ""),
        "explanation": rec.get("explanation", ""),
    }

    result = None
    if _custom_client is not None:
        try:
            candidate = _custom_client.generate_feedback(prompt_context)
            feedback_text = str(candidate.get("feedback", "")).strip()
            if feedback_text and len(feedback_text.split()) <= 120:
                result = {
                    "feedback": feedback_text,
                    "source": "ai",
                    "ai_available": True,
                    "fallback_reason": None,
                }
        except Exception as exc:
            logger.warning("Fallback determinista en feedback: %s", type(exc).__name__)

    if result is None:
        result = _build_deterministic_feedback(rec, course_title)

    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "course_id": rec.get("course_id", ""),
        "student_uid": rec.get("student_uid", ""),
        "recommendation_id": rec["id"],
        "attempt_id": attempt_key,
        "topic": rec.get("topic", ""),
        "prompt_version": PROMPT_VERSION,
        "note": (
            "Explicación generada con IA (puede equivocarse, verifica con tu docente)."
            if result["source"] == "ai"
            else "Retroalimentación automática basada en tu resultado determinista."
        ),
        "created_at": now,
        **result,
    }
    return ai_feedback_repo.create(doc, doc_id=cache_id)


def _validate_practice_items(items: list[dict]) -> list[dict] | None:
    if not isinstance(items, list) or len(items) != PRACTICE_SET_SIZE:
        return None
    normalized = []
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            return None
        statement = str(item.get("statement", "")).strip()
        options = item.get("options")
        correct_index = item.get("correct_index")
        explanation = str(item.get("explanation", "")).strip()
        difficulty = int(item.get("difficulty", 1))
        if not statement or not explanation:
            return None
        if not isinstance(options, list) or len(options) != 4:
            return None
        clean_options = [str(opt).strip() for opt in options]
        if any(not opt for opt in clean_options) or len(set(clean_options)) != 4:
            return None
        if not isinstance(correct_index, int) or isinstance(correct_index, bool) or correct_index not in (0, 1, 2, 3):
            return None
        normalized.append(
            {
                "id": f"pq-{idx}",
                "statement": statement,
                "options": clean_options,
                "correct_index": correct_index,
                "explanation": explanation,
                "difficulty": min(max(difficulty, 1), 3),
            }
        )
    return normalized


def _build_bank_or_template_practice(course: dict, topic: str, difficulty: int) -> list[dict]:
    bank = [
        q
        for q in questions_repo.where({"course_id": course["id"], "topic": topic})
        if q.get("active", True) and isinstance(q.get("options"), list) and len(q["options"]) == 4
    ]
    items: list[dict] = []
    for idx, q in enumerate(bank[:PRACTICE_SET_SIZE], start=1):
        correct_idx = int(q.get("correct_index", 0))
        if correct_idx not in (0, 1, 2, 3):
            correct_idx = 0
        raw_reinf = q.get("reinforcement_activity")
        if isinstance(raw_reinf, dict):
            explanation = (
                str(raw_reinf.get("description") or raw_reinf.get("title") or "").strip()
            )
        elif isinstance(raw_reinf, str):
            explanation = raw_reinf.strip()
        else:
            explanation = ""
        if not explanation:
            explanation = (
                f"Revisa el concepto clave de {topic} correspondiente a esta respuesta."
            )
        items.append(
            {
                "id": f"pq-{idx}",
                "statement": q.get("statement", f"Repaso de {topic}"),
                "options": [str(opt) for opt in q["options"]],
                "correct_index": correct_idx,
                "explanation": explanation,
                "difficulty": int(q.get("difficulty", difficulty)),
            }
        )

    templates = [
        (
            f"Al estudiar {topic} en {course.get('title', 'el curso')}, ¿cuál es el mejor primer paso al resolver un problema nuevo?",
            [
                "Identificar datos de entrada, salida esperada y restricciones",
                "Escribir código al azar sin leer el enunciado",
                "Ignorar los casos límite hasta el final",
                "Copiar una solución de otro tema sin adaptarla",
            ],
            0,
            f"Antes de implementar una solución en {topic}, definir entradas, salidas y restricciones evita errores lógicos.",
        ),
        (
            f"Si una solución de {topic} falla en un caso de prueba, ¿qué práctica ayuda más a corregirla?",
            [
                "Eliminar la prueba que falla",
                "Reproducir el caso con pasos pequeños y revisar la condición afectada",
                "Reiniciar todo el proyecto sin analizar la causa",
                "Adivinar valores hasta que compile",
            ],
            1,
            f"Trazar paso a paso el caso que falla en {topic} permite ubicar el supuesto incorrecto rápidamente.",
        ),
        (
            f"¿Cómo compruebas que realmente dominas {topic}?",
            [
                "Memorizar una sola pregunta de ejemplo",
                "Leer una vez el título del tema",
                "Explicar el concepto con tus palabras y resolver ejercicios distintos",
                "Evitar los ejercicios de dificultad intermedia",
            ],
            2,
            f"Dominar {topic} requiere aplicar el concepto en distintos contextos y justificar cada decisión.",
        ),
    ]

    while len(items) < PRACTICE_SET_SIZE:
        idx = len(items) + 1
        statement, options, correct_index, explanation = templates[len(items) % len(templates)]
        items.append(
            {
                "id": f"pq-{idx}",
                "statement": statement,
                "options": options,
                "correct_index": correct_index,
                "explanation": explanation,
                "difficulty": difficulty,
            }
        )
    return items


def _strip_answers(items: list[dict]) -> list[dict]:
    return [
        {
            "id": item["id"],
            "statement": item["statement"],
            "options": item["options"],
            "difficulty": item["difficulty"],
        }
        for item in items
    ]


def create_practice_set(user: dict, course_id: str, topic: str) -> dict:
    if user["role"] not in (ROLE_STUDENT, ROLE_ADMIN):
        raise ApiError("Solo los estudiantes inscritos pueden generar sets de práctica", 403, "FORBIDDEN")

    course = fetch_course(course_id)
    if topic not in course.get("topics", []):
        raise ApiError(f"El tema '{topic}' no pertenece al curso", 422, "INVALID_TOPIC")

    if user["role"] == ROLE_STUDENT:
        enrollment = enrollments_repo.find_by_id(f"{course_id}_{user['uid']}")
        if enrollment is None or enrollment.get("status") not in ("enrolled", "completed"):
            raise ApiError("No estás inscrito en este curso", 403, "NOT_ENROLLED")

    profile = mastery_repo.find_by_id(f"{course_id}_{user['uid']}_{topic.lower().replace(' ', '-')}")
    if profile is None:
        matches = mastery_repo.where({"course_id": course_id, "student_uid": user["uid"], "topic": topic})
        profile = matches[0] if matches else None

    if profile is not None and float(profile.get("mastery_score", 0)) >= PRACTICE_MASTERY_THRESHOLD:
        raise ApiError(
            "Ya dominas este tema. La práctica extra se habilita para temas con dominio menor a 85.",
            409,
            "TOPIC_ALREADY_MASTERED",
        )

    _consume_daily_quota(user["uid"])

    target_difficulty = 1 if (profile is None or float(profile.get("mastery_score", 0)) < 60) else 2
    items = None
    source = "bank"
    ai_available = False

    if _custom_client is not None:
        try:
            candidate = _custom_client.generate_practice(
                {"course_title": course.get("title", ""), "topic": topic, "difficulty": target_difficulty}
            )
            validated = _validate_practice_items(candidate)
            if validated is not None:
                items = validated
                source = "ai"
                ai_available = True
        except Exception as exc:
            logger.warning("Fallback de banco en practice-sets: %s", type(exc).__name__)

    if items is None:
        items = _build_bank_or_template_practice(course, topic, target_difficulty)

    now = datetime.now(timezone.utc).isoformat()
    set_doc = practice_sets_repo.create(
        {
            "course_id": course_id,
            "student_uid": user["uid"],
            "topic": topic,
            "source": source,
            "ai_available": ai_available,
            "status": "pending",
            "is_practice": True,
            "questions": _strip_answers(items),
            "created_at": now,
            "updated_at": now,
        }
    )
    practice_answers_repo.create(
        {
            "set_id": set_doc["id"],
            "answers": {
                item["id"]: {"correct_index": item["correct_index"], "explanation": item["explanation"]}
                for item in items
            },
            "created_at": now,
        },
        doc_id=set_doc["id"],
    )
    return set_doc


def submit_practice_set(user: dict, set_id: str, answers: list[dict]) -> dict:
    practice_set = practice_sets_repo.find_by_id(set_id)
    if practice_set is None:
        raise ApiError("Set de práctica no encontrado", 404, "PRACTICE_SET_NOT_FOUND")

    if user["role"] != ROLE_ADMIN and practice_set.get("student_uid") != user["uid"]:
        raise ApiError("No puedes responder un set de práctica de otro estudiante", 403, "FORBIDDEN")

    key_doc = practice_answers_repo.find_by_id(set_id)
    if key_doc is None:
        raise ApiError("Respuestas del set de práctica no disponibles", 404, "PRACTICE_SET_NOT_FOUND")

    answer_map = {item["question_id"]: int(item["selected_index"]) for item in answers}
    correct_key = key_doc.get("answers", {})
    results = []
    correct_count = 0

    for question in practice_set.get("questions", []):
        qid = question["id"]
        expected = correct_key.get(qid, {})
        expected_index = int(expected.get("correct_index", 0))
        selected = answer_map.get(qid)
        is_correct = selected is not None and selected == expected_index
        if is_correct:
            correct_count += 1
        results.append(
            {
                "question_id": qid,
                "selected_index": selected,
                "correct_index": expected_index,
                "is_correct": is_correct,
                "explanation": expected.get("explanation", ""),
            }
        )

    total = len(practice_set.get("questions", []))
    score = round(correct_count / total * 100, 2) if total else 0.0
    updated = practice_sets_repo.update(
        set_id,
        {
            "status": "completed",
            "correct_count": correct_count,
            "total_questions": total,
            "score": score,
        },
    )
    return {
        "practice_set": updated,
        "correct_count": correct_count,
        "total_questions": total,
        "score": score,
        "affects_mastery": False,
        "results": results,
    }


def _build_deterministic_summary(analytics: dict) -> dict:
    course_title = analytics["course"].get("title", "el curso")
    summary = analytics["summary"]
    topics = sorted(
        [t for t in analytics["topics"] if t.get("average_mastery") is not None],
        key=lambda t: (t["average_mastery"], -(t.get("failure_rate") or 0)),
    )
    critical = topics[:3]
    if not critical:
        return {
            "summary": f"Aún no hay suficientes evaluaciones en {course_title} para detectar temas críticos.",
            "critical_topics": [],
            "suggested_actions": [
                "Invita al grupo a completar el primer examen diagnóstico.",
                "Verifica que el banco tenga preguntas en los temas principales.",
            ],
            "source": "adaptive",
            "ai_available": False,
            "note": "Resumen automático generado a partir de métricas agregadas.",
        }

    top_names = ", ".join(f"{t['topic']} ({t['average_mastery']}%)" for t in critical)
    text = (
        f"En {course_title}, hay {summary['students_enrolled']} estudiantes inscritos y "
        f"{summary['total_attempts']} intentos registrados (promedio de dominio: "
        f"{summary['average_mastery']}%). Los temas que requieren atención prioritaria son: {top_names}."
    )
    actions = [
        f"Dedicar un repaso breve en clase a '{t['topic']}' ({t['students_needing_reinforcement']} estudiantes en refuerzo)."
        for t in critical
    ]
    return {
        "summary": text,
        "critical_topics": [
            {
                "topic": t["topic"],
                "average_mastery": t["average_mastery"],
                "failure_rate": t["failure_rate"],
                "students_needing_reinforcement": t["students_needing_reinforcement"],
            }
            for t in critical
        ],
        "suggested_actions": actions,
        "source": "adaptive",
        "ai_available": False,
        "note": "Resumen automático generado a partir de métricas agregadas (sin datos personales).",
    }


def get_course_ai_summary(user: dict, course_id: str, force_refresh: bool = False) -> dict:
    if user["role"] not in (ROLE_TEACHER, ROLE_ADMIN):
        raise ApiError("Solo el docente titular o administrador pueden ver el resumen del grupo", 403, "FORBIDDEN")

    course = fetch_course(course_id)
    assert_course_manager(user, course)
    if not can_manage_course(user, course):
        raise ApiError("No tienes permiso para este curso", 403, "FORBIDDEN")

    analytics = get_course_analytics(user, course_id)
    # Hash calculado únicamente sobre agregados (sin nombres, correos ni uids).
    aggregate_payload = {
        "course_id": course_id,
        "summary": analytics["summary"],
        "topics": analytics["topics"],
        "prompt_version": PROMPT_VERSION,
    }
    digest = hashlib.sha256(json.dumps(aggregate_payload, sort_keys=True).encode("utf-8")).hexdigest()[:24]
    cache_id = f"{course_id}_{digest}"

    if not force_refresh:
        cached = ai_summaries_repo.find_by_id(cache_id)
        if cached is not None:
            return cached

    _consume_daily_quota(user["uid"])

    result = None
    if _custom_client is not None:
        try:
            candidate = _custom_client.generate_summary(aggregate_payload)
            if isinstance(candidate.get("summary"), str) and candidate["summary"].strip():
                result = {
                    "summary": candidate["summary"].strip(),
                    "critical_topics": candidate.get("critical_topics", []),
                    "suggested_actions": candidate.get("suggested_actions", []),
                    "source": "ai",
                    "ai_available": True,
                    "note": "Resumen generado con IA sobre datos agregados (puede equivocarse).",
                }
        except Exception as exc:
            logger.warning("Fallback determinista en ai-summary: %s", type(exc).__name__)

    if result is None:
        result = _build_deterministic_summary(analytics)

    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "course_id": course_id,
        "analytics_hash": digest,
        "prompt_version": PROMPT_VERSION,
        "generated_at": now,
        **result,
    }
    return ai_summaries_repo.create(doc, doc_id=cache_id)
