from datetime import datetime, timezone

from src.core.errors import ApiError
from src.services.access import assert_course_manager
from src.services.course_service import fetch_course
from src.services.repos import attempts_repo, enrollments_repo, mastery_repo, recommendations_repo

ALERT_MASTERY_THRESHOLD = 60.0

def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None

def get_course_analytics(user: dict, course_id: str) -> dict:
    course = fetch_course(course_id)
    assert_course_manager(user, course)

    enrollments = enrollments_repo.where({"course_id": course_id})
    attempts = attempts_repo.where({"course_id": course_id})
    profiles = mastery_repo.where({"course_id": course_id})
    recommendations = recommendations_repo.where({"course_id": course_id})

    attempts_by_student: dict[str, list[dict]] = {}
    for attempt in attempts:
        attempts_by_student.setdefault(attempt["student_uid"], []).append(attempt)
    profiles_by_student: dict[str, list[dict]] = {}
    for profile in profiles:
        profiles_by_student.setdefault(profile["student_uid"], []).append(profile)
    pending_by_student: dict[str, int] = {}
    for rec in recommendations:
        if rec.get("status") != "completed":
            pending_by_student[rec["student_uid"]] = pending_by_student.get(rec["student_uid"], 0) + 1

    topic_order = {topic: index for index, topic in enumerate(course.get("topics", []))}

    # --- Tabla por estudiante ---
    students = []
    for enrollment in enrollments:
        uid = enrollment["student_uid"]
        own_attempts = sorted(attempts_by_student.get(uid, []), key=lambda a: a.get("submitted_at", ""))
        own_profiles = sorted(
            profiles_by_student.get(uid, []), key=lambda p: (topic_order.get(p["topic"], 999), p["topic"])
        )
        weakest = min(own_profiles, key=lambda p: p["mastery_score"]) if own_profiles else None
        students.append(
            {
                "student_uid": uid,
                "student_name": enrollment.get("student_name", ""),
                "enrollment_status": enrollment.get("status"),
                "attempts_count": len(own_attempts),
                "last_score": own_attempts[-1]["score"] if own_attempts else None,
                "best_score": max((a["score"] for a in own_attempts), default=None),
                "average_mastery": _avg([p["mastery_score"] for p in own_profiles]),
                "weakest_topic": weakest["topic"] if weakest else None,
                "topics": [
                    {"topic": p["topic"], "mastery_score": p["mastery_score"], "level": p["level"]}
                    for p in own_profiles
                ],
                "open_recommendations": pending_by_student.get(uid, 0),
            }
        )
    students.sort(key=lambda s: s["student_name"].casefold())

    # --- Métricas por tema ---
    topics = []
    for topic in course.get("topics", []):
        rows = [p for p in profiles if p["topic"] == topic]
        needing = [p for p in rows if p["level"] == "requiere_refuerzo"]
        average_mastery = _avg([p["mastery_score"] for p in rows])
        topics.append(
            {
                "topic": topic,
                "students_evaluated": len(rows),
                "average_mastery": average_mastery,
                "average_accuracy": _avg([p["accuracy_rate"] for p in rows]),
                "failure_rate": round(len(needing) / len(rows) * 100, 2) if rows else None,
                "students_needing_reinforcement": len(needing),
                "alert": average_mastery is not None and average_mastery < ALERT_MASTERY_THRESHOLD,
            }
        )

    evaluated = [t for t in topics if t["average_mastery"] is not None]
    weakest_topic = (
        min(evaluated, key=lambda t: (t["average_mastery"], -t["failure_rate"], topic_order.get(t["topic"], 999)))
        if evaluated
        else None
    )

    # Promedio general: media del último intento de cada estudiante
    latest_scores = [
        sorted(rows, key=lambda a: a.get("submitted_at", ""))[-1]["score"] for rows in attempts_by_student.values()
    ]
    return {
        "course": {
            "id": course["id"],
            "title": course.get("title"),
            "code": course.get("code"),
            "status": course.get("status"),
            "topics": course.get("topics", []),
        },
        "summary": {
            "students_enrolled": len(enrollments),
            "students_with_attempts": len(attempts_by_student),
            "total_attempts": len(attempts),
            "average_score": _avg(latest_scores),
            "average_mastery": _avg([p["mastery_score"] for p in profiles]),
            "open_recommendations": sum(pending_by_student.values()),
        },
        "weakest_topic": weakest_topic,
        "topics": topics,
        "students": students,
    }


def assign_manual_recommendation(user: dict, course_id: str, payload) -> dict:
    """El docente asigna un refuerzo manual: se guarda en `recommendations` como cualquier otro."""
    course = fetch_course(course_id)
    assert_course_manager(user, course)
    if course.get("status") != "active":
        raise ApiError("El curso está archivado", 409, "COURSE_ARCHIVED")

    data = payload.model_dump()
    enrollment = enrollments_repo.find_by_id(f"{course_id}_{data['student_uid']}")
    if enrollment is None or enrollment.get("status") not in ("enrolled", "completed"):
        raise ApiError("El estudiante no está inscrito en este curso", 422, "STUDENT_NOT_ENROLLED")
    if data["topic"] not in course.get("topics", []):
        valid = ", ".join(course.get("topics", []))
        raise ApiError(f"El tema '{data['topic']}' no pertenece al curso. Temas válidos: {valid}", 422, "INVALID_TOPIC")

    profiles = mastery_repo.where({"course_id": course_id, "student_uid": data["student_uid"]})
    profile = next((p for p in profiles if p["topic"] == data["topic"]), None)
    teacher = user.get("display_name") or user["uid"]
    explanation = f"Actividad asignada manualmente por {teacher} para reforzar '{data['topic']}'."
    if data["note"]:
        explanation += f" Nota del docente: {data['note']}"
    now = datetime.now(timezone.utc).isoformat()
    return recommendations_repo.create(
        {
            "course_id": course_id,
            "student_uid": data["student_uid"],
            "attempt_id": "",
            "topic": data["topic"],
            "recommended_level": data["recommended_level"],
            "mastery_score": profile["mastery_score"] if profile else 0,
            "mastery_level": profile["level"] if profile else "requiere_refuerzo",
            "activity_title": data["activity_title"],
            "activity_description": data["activity_description"],
            "explanation": explanation,
            "status": "pending",
            "source": "manual",
            "assigned_by": user["uid"],
            "created_at": now,
            "updated_at": now,
        }
    )
