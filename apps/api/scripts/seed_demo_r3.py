import argparse
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

from firebase_admin import auth as fb_auth

API_ROOT = Path(__file__).resolve().parents[1]  # apps/api
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from scripts import seed_courses  # noqa: E402
from src.schemas.attempts import AttemptCreate  # noqa: E402
from src.schemas.recommendations import ManualRecommendationCreate  # noqa: E402
from src.services import adaptive_service, analytics_service, attempt_service  # noqa: E402
from src.services.repos import (  # noqa: E402
    attempts_repo,
    enrollments_repo,
    questions_repo,
    recommendations_repo,
    users_repo,
)

# Cuentas demo sin contraseñas fijas en el repositorio (se lee DEMO_SEED_PASSWORD o se genera aleatoria).
DEMO_ACCOUNTS = [
    ("docente@aulamentor.test", "Prof. Marco Aurelio Demo", "teacher"),
    ("alumno1@aulamentor.test", "Elizabeth Rodríguez", "student"),
    ("alumno2@aulamentor.test", "Carlos Méndez", "student"),
    ("alumno3@aulamentor.test", "Sofía Ramírez", "student"),
    ("alumno4@aulamentor.test", "Diego Hernández", "student"),
]

EXTRA_COURSES = {
    "seed-course-bd201": {
        "title": "Bases de Datos NoSQL y Modelado",
        "code": "BD-201",
        "description": "Diseño de colecciones documentales, consultas indexadas y reglas de seguridad en Firestore.",
        "topics": ["Modelado Documental", "Consultas e Índices", "Reglas de Seguridad"],
        "status": "active",
    },
    "seed-course-web301": {
        "title": "Desarrollo Web Moderno con Vue y APIs",
        "code": "WEB-301",
        "description": "Arquitectura SPA en Nuxt 4, consumo tipado de APIs REST y control de acceso por roles.",
        "topics": ["Arquitectura SPA y Nuxt", "APIs REST y Validación", "Autenticación y Roles"],
        "status": "active",
    },
    "seed-course-py102": {
        "title": "Programación Backend en Python",
        "code": "PY-102",
        "description": "Estructuras de datos, endpoints con Flask + Pydantic v2 y pruebas automatizadas con pytest.",
        "topics": ["Estructuras y Tipado", "Servicios con Flask", "Pruebas Automatizadas"],
        "status": "active",
    },
}

# (id, course_id, topic, difficulty, statement, options, correct_index)
EXTRA_QUESTIONS = [
    # BD-201
    ("seed-bd-mod-1", "seed-course-bd201", "Modelado Documental", 1,
     "En Cloud Firestore, ¿cómo se organizan los documentos?",
     ["En tablas con llaves foráneas", "Dentro de colecciones con pares clave-valor", "En archivos CSV planos", "En bloques binarios sin esquema"], 1),
    ("seed-bd-mod-2", "seed-course-bd201", "Modelado Documental", 2,
     "¿Cuándo conviene usar un ID compuesto determinístico como '{course_id}_{student_uid}'?",
     ["Para evitar inscripciones duplicadas en una sola operación", "Para encriptar contraseñas", "Para reducir el tamaño de las imágenes", "Para desactivar los índices"], 0),
    ("seed-bd-mod-3", "seed-course-bd201", "Modelado Documental", 3,
     "¿Qué práctica evita la duplicación inconsistente al guardar perfiles de dominio por tema?",
     ["Guardar todo en un solo arreglo global sin claves", "Usar un ID determinístico por curso, alumno y tema", "Borrar el historial de intentos anteriores", "Almacenar los puntajes solo en localStorage"], 1),
    ("seed-bd-con-1", "seed-course-bd201", "Consultas e Índices", 1,
     "¿Qué garantiza por defecto Firestore respecto al rendimiento de las consultas?",
     ["Escala según el tamaño del resultado y no del total de documentos", "Escanea toda la colección siempre", "Solo permite consultar por ID", "Requiere SQL en cada petición"], 0),
    ("seed-bd-con-2", "seed-course-bd201", "Consultas e Índices", 2,
     "¿Cuándo se requiere definir un índice compuesto en firestore.indexes.json?",
     ["Al filtrar por igualdad y ordenar por otro campo distinto", "Al leer un único documento por su ID", "Al contar colecciones vacías", "Al usar variables de entorno"], 0),
    ("seed-bd-con-3", "seed-course-bd201", "Consultas e Índices", 3,
     "¿Qué ventaja aporta filtrar consultas en el backend por teacher_uid o student_uid?",
     ["Permite exponer las respuestas correctas al navegador", "Aísla datos por dueño antes de responder al cliente", "Elimina la necesidad de autenticación", "Duplica las lecturas en el cliente"], 1),
    ("seed-bd-reg-1", "seed-course-bd201", "Reglas de Seguridad", 1,
     "En firestore.rules, ¿qué valida 'request.auth != null'?",
     ["Que el usuario haya iniciado sesión con Firebase Auth", "Que el documento sea público", "Que el servidor tenga CORS activo", "Que la colección esté vacía"], 0),
    ("seed-bd-reg-2", "seed-course-bd201", "Reglas de Seguridad", 2,
     "¿Por qué se bloquea la lectura directa del cliente sobre la colección 'questions'?",
     ["Para que el alumno no lea 'correct_index' antes de responder", "Porque Firestore no soporta arreglos", "Para acelerar el CSS", "Porque los docentes no usan navegador"], 0),
    ("seed-bd-reg-3", "seed-course-bd201", "Reglas de Seguridad", 3,
     "¿Por qué toda escritura crítica (intentos y dominio) pasa por el backend Admin SDK?",
     ["Para validar esquemas, calificar en servidor y evitar manipulación de puntajes", "Porque Admin SDK no usa red", "Para guardar contraseñas en texto plano", "Para omitir el token JWT"], 0),

    # WEB-301
    ("seed-web-spa-1", "seed-course-web301", "Arquitectura SPA y Nuxt", 1,
     "¿Qué indica 'ssr: false' en nuxt.config.ts?",
     ["La app se genera como SPA estática lista para Netlify", "Se desactiva TypeScript", "No se pueden usar composables", "Solo funciona con PHP"], 0),
    ("seed-web-spa-2", "seed-course-web301", "Arquitectura SPA y Nuxt", 2,
     "¿Para qué sirve un route middleware global en Nuxt 4?",
     ["Para proteger rutas según autenticación y rol antes de renderizar la vista", "Para compilar Python en el navegador", "Para reemplazar Cloud Firestore", "Para minificar imágenes PNG"], 0),
    ("seed-web-spa-3", "seed-course-web301", "Arquitectura SPA y Nuxt", 3,
     "¿Cuál es la ventaja de usar 'useState' en composables de Nuxt frente a variables globales sueltas?",
     ["Comparte estado reactivo consistente entre componentes y páginas", "Evita que Vue actualice el DOM", "Guarda secretos en el código cliente", "Deshabilita Pinia"], 0),
    ("seed-web-api-1", "seed-course-web301", "APIs REST y Validación", 1,
     "¿Qué código HTTP indica que el cuerpo enviado incumple la validación de esquema?",
     ["200 OK", "422 Unprocessable Entity", "301 Moved Permanently", "204 No Content"], 1),
    ("seed-web-api-2", "seed-course-web301", "APIs REST y Validación", 2,
     "¿Qué cabecera HTTP envía el frontend al backend para autenticar cada petición?",
     ["Authorization: Bearer <idToken>", "X-Password: plain", "Cookie-Role: admin", "Accept-Language: es"], 0),
    ("seed-web-api-3", "seed-course-web301", "APIs REST y Validación", 3,
     "¿Por qué el backend responde con un sobre uniforme '{success, data}' o '{success, error}'?",
     ["Facilita un manejo consistente de respuestas y errores controlados en useApi.ts", "Para impedir usar JSON", "Para omitir códigos de estado HTTP", "Para evitar usar Pydantic"], 0),
    ("seed-web-auth-1", "seed-course-web301", "Autenticación y Roles", 1,
     "¿Qué código HTTP debe devolver la API cuando un alumno intenta entrar a un endpoint docente?",
     ["201 Created", "403 Forbidden", "200 OK", "404 Not Found"], 1),
    ("seed-web-auth-2", "seed-course-web301", "Autenticación y Roles", 2,
     "¿Dónde debe verificarse siempre el rol real del usuario antes de modificar datos?",
     ["En el backend consultando el perfil en Firestore tras verificar el JWT", "Únicamente ocultando botones en HTML", "En un comentario de CSS", "En el nombre del archivo .vue"], 0),
    ("seed-web-auth-3", "seed-course-web301", "Autenticación y Roles", 3,
     "¿Por qué se bloquea que un usuario se autoasigne el rol 'admin' desde /api/v1/auth/role?",
     ["Para evitar escalamiento de privilegios desde el cliente", "Porque el rol admin no existe en Firestore", "Para acelerar el login con Google", "Para permitir acceso anónimo"], 0),

    # PY-102
    ("seed-py-est-1", "seed-course-py102", "Estructuras y Tipado", 1,
     "¿Qué estructura de Python permite acceder por clave en tiempo O(1) promedio?",
     ["list", "dict", "tuple", "deque"], 1),
    ("seed-py-est-2", "seed-course-py102", "Estructuras y Tipado", 2,
     "¿Qué valida 'ConfigDict(extra=\"forbid\")' en un modelo de Pydantic v2?",
     ["Rechaza cualquier campo adicional no declarado en el esquema", "Ignora todos los errores de tipo", "Convierte listas en diccionarios", "Desactiva la validación de longitud"], 0),
    ("seed-py-est-3", "seed-course-py102", "Estructuras y Tipado", 3,
     "¿Qué ventaja da usar comprensión de conjuntos 'set()' al validar respuestas enviadas?",
     ["Detectar rápidamente IDs de preguntas duplicadas", "Ordenar alfabéticamente el JSON", "Cifrar los IDs en SHA-256", "Reducir la precisión decimal"], 0),
    ("seed-py-flk-1", "seed-course-py102", "Servicios con Flask", 1,
     "¿Para qué se utilizan los Blueprints en Flask?",
     ["Modularizar rutas REST por dominio funcional", "Compilar hojas de estilo Tailwind", "Crear tablas en SQLite automáticamente", "Ejecutar código JavaScript"], 0),
    ("seed-py-flk-2", "seed-course-py102", "Servicios con Flask", 2,
     "¿Qué hace el decorador '@require_roles(...)' antes de ejecutar un controlador?",
     ["Verifica el token Bearer y valida que el rol tenga permiso", "Reinicia la base de datos", "Genera documentación HTML", "Activa el modo debug en producción"], 0),
    ("seed-py-flk-3", "seed-course-py102", "Servicios con Flask", 3,
     "¿Por qué separar la lógica de negocio en 'src/services/' fuera de 'src/http/'?",
     ["Permite probar y reutilizar servicios sin acoplarlos al transporte HTTP", "Evita usar funciones en Python", "Hace obligatorios los archivos XML", "Elimina los códigos HTTP"], 0),
    ("seed-py-tst-1", "seed-course-py102", "Pruebas Automatizadas", 1,
     "¿Qué comando ejecuta la suite completa de pruebas en este proyecto?",
     ["python -m pytest tests -v", "npm run build", "firebase deploy", "pip freeze"], 0),
    ("seed-py-tst-2", "seed-course-py102", "Pruebas Automatizadas", 2,
     "¿Qué permite validar una base de datos en memoria durante las pruebas con pytest?",
     ["Probar reglas, permisos y cálculos sin depender de red ni ensuciar producción", "Saltarse todas las aserciones", "Desplegar en Render automáticamente", "Cambiar contraseñas reales"], 0),
    ("seed-py-tst-3", "seed-course-py102", "Pruebas Automatizadas", 3,
     "¿Qué comprueba el escenario de aceptación principal de AulaMentor AI?",
     ["Dos alumnos con respuestas distintas reciben recomendaciones diferentes justificadas", "Que todos los alumnos obtengan 100%", "Que las respuestas viajen al frontend antes del examen", "Que un alumno pueda crear cursos"], 0),
]


def ensure_account(email: str, password: str, default_name: str, role: str, sync_passwords: bool = False) -> dict:
    try:
        fb_user = fb_auth.get_user_by_email(email)
        if sync_passwords and email.endswith("@aulamentor.test"):
            fb_auth.update_user(fb_user.uid, password=password)
    except fb_auth.UserNotFoundError:
        fb_user = fb_auth.create_user(email=email, password=password, display_name=default_name)

    uid = fb_user.uid
    existing = users_repo.find_by_id(uid)
    now = datetime.now(timezone.utc).isoformat()
    display_name = (existing or {}).get("display_name") or fb_user.display_name or default_name

    if existing is None:
        doc = {
            "uid": uid,
            "email": email,
            "display_name": display_name,
            "role": role,
            "created_at": now,
            "updated_at": now,
        }
        return users_repo.create(doc, doc_id=uid)

    if existing.get("role") != role:
        existing = users_repo.update(uid, {"role": role, "updated_at": now})
    return {"id": uid, "uid": uid, "display_name": display_name, **existing}


def seed_extra_courses(db, teacher_uid: str, teacher_name: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    for course_id, course_data in EXTRA_COURSES.items():
        doc = {
            **course_data,
            "teacher_uid": teacher_uid,
            "teacher_name": teacher_name,
            "created_at": now,
            "updated_at": now,
        }
        db.collection("courses").document(course_id).set(doc, merge=True)

    for qid, course_id, topic, diff, statement, options, correct_idx in EXTRA_QUESTIONS:
        q_doc = {
            "course_id": course_id,
            "topic": topic,
            "difficulty": diff,
            "statement": statement,
            "options": options,
            "correct_index": correct_idx,
            "reinforcement_activity": seed_courses._activity(topic, seed_courses.LEVEL_HINT[diff]),
            "active": True,
            "created_by": teacher_uid,
            "created_at": now,
            "updated_at": now,
        }
        db.collection("questions").document(qid).set(q_doc, merge=True)

    return {"courses": len(EXTRA_COURSES), "questions": len(EXTRA_QUESTIONS)}


def ensure_enrollment(course_id: str, student: dict) -> bool:
    doc_id = f"{course_id}_{student['uid']}"
    if enrollments_repo.find_by_id(doc_id) is not None:
        return False
    now = datetime.now(timezone.utc).isoformat()
    enrollments_repo.create(
        {
            "course_id": course_id,
            "student_uid": student["uid"],
            "student_name": student.get("display_name", student["email"]),
            "status": "enrolled",
            "enrolled_at": now,
            "updated_at": now,
        },
        doc_id=doc_id,
    )
    return True


def build_answers_for_pattern(course_questions: list[dict], correct_per_topic: dict[str, int]) -> list[dict]:
    by_topic: dict[str, list[dict]] = {}
    for q in sorted(course_questions, key=lambda item: (item["topic"], item["difficulty"], item["id"])):
        by_topic.setdefault(q["topic"], []).append(q)

    answers = []
    for topic, qs in by_topic.items():
        target_correct = correct_per_topic.get(topic, 0)
        for idx, q in enumerate(qs):
            correct_idx = int(q["correct_index"])
            selected = correct_idx if idx < target_correct else (correct_idx + 1) % len(q["options"])
            answers.append({"question_id": q["id"], "selected_index": selected})
    return answers


def seed_student_attempts(student: dict, course_id: str, patterns: list[dict[str, int]]) -> int:
    existing = attempts_repo.where({"course_id": course_id, "student_uid": student["uid"]})
    if existing:
        return 0

    course_questions = [q for q in questions_repo.where({"course_id": course_id}) if q.get("active", True)]
    if not course_questions:
        return 0

    created = 0
    for pattern in patterns:
        answers = build_answers_for_pattern(course_questions, pattern)
        payload = AttemptCreate(course_id=course_id, answers=answers)
        attempt_service.submit_attempt(student, payload)
        created += 1
    return created


def advance_one_recommendation(student: dict, course_id: str, target_status: str) -> None:
    recs = recommendations_repo.where({"course_id": course_id, "student_uid": student["uid"]})
    pending = [r for r in recs if r.get("status") == "pending"]
    if not pending:
        return
    rec = pending[0]
    if target_status in ("in_progress", "completed"):
        adaptive_service.update_recommendation_status(student, rec["id"], "in_progress")
    if target_status == "completed":
        adaptive_service.update_recommendation_status(student, rec["id"], "completed")


def ensure_manual_recommendation(
    teacher: dict,
    student: dict,
    course_id: str,
    topic: str,
    title: str,
    description: str,
    level: int = 1,
    note: str | None = None,
) -> bool:
    existing = recommendations_repo.where(
        {"course_id": course_id, "student_uid": student["uid"], "source": "manual"}
    )
    if existing:
        return False
    payload = ManualRecommendationCreate(
        student_uid=student["uid"],
        topic=topic,
        activity_title=title,
        activity_description=description,
        recommended_level=level,
        note=note,
    )
    analytics_service.assign_manual_recommendation(teacher, course_id, payload)
    return True


def seed_demo_r3(sync_passwords: bool = False) -> dict:
    import src.config  # noqa: F401
    from src.firebase.client import get_db

    db = get_db()
    accounts: dict[str, dict] = {}
    seed_password = os.getenv("DEMO_SEED_PASSWORD", "").strip() or secrets.token_urlsafe(24)
    for email, name, role in DEMO_ACCOUNTS:
        accounts[email] = ensure_account(email, seed_password, name, role, sync_passwords=sync_passwords)

    teacher = accounts["docente@aulamentor.test"]
    a1 = accounts["alumno1@aulamentor.test"]
    a2 = accounts["alumno2@aulamentor.test"]
    a3 = accounts["alumno3@aulamentor.test"]
    a4 = accounts["alumno4@aulamentor.test"]

    # 1. Curso base EDA-101 + 3 cursos adicionales (36 reactivos en total)
    seed_courses.seed(db, teacher["uid"], teacher["display_name"])
    seed_extra_courses(db, teacher["uid"], teacher["display_name"])

    # 2. Inscripciones e intentos diferenciados por curso y estudiante
    enroll_plan = [
        (seed_courses.COURSE_ID, a1, [{"Arreglos y Listas": 3, "Árboles Binarios": 1, "Grafos y Recorridos": 2}]),
        (seed_courses.COURSE_ID, a2, [{"Arreglos y Listas": 1, "Árboles Binarios": 3, "Grafos y Recorridos": 3}]),
        (seed_courses.COURSE_ID, a3, [
            {"Arreglos y Listas": 1, "Árboles Binarios": 1, "Grafos y Recorridos": 2},
            {"Arreglos y Listas": 2, "Árboles Binarios": 2, "Grafos y Recorridos": 3},
        ]),
        (seed_courses.COURSE_ID, a4, [{"Arreglos y Listas": 1, "Árboles Binarios": 0, "Grafos y Recorridos": 1}]),

        ("seed-course-bd201", a1, [{"Modelado Documental": 2, "Consultas e Índices": 3, "Reglas de Seguridad": 1}]),
        ("seed-course-bd201", a2, [{"Modelado Documental": 3, "Consultas e Índices": 1, "Reglas de Seguridad": 2}]),
        ("seed-course-bd201", a3, [{"Modelado Documental": 2, "Consultas e Índices": 2, "Reglas de Seguridad": 1}]),
        ("seed-course-bd201", a4, [{"Modelado Documental": 1, "Consultas e Índices": 1, "Reglas de Seguridad": 0}]),

        ("seed-course-web301", a1, [{"Arquitectura SPA y Nuxt": 3, "APIs REST y Validación": 2, "Autenticación y Roles": 2}]),
        ("seed-course-web301", a3, [{"Arquitectura SPA y Nuxt": 2, "APIs REST y Validación": 1, "Autenticación y Roles": 3}]),
        ("seed-course-web301", a4, [{"Arquitectura SPA y Nuxt": 1, "APIs REST y Validación": 2, "Autenticación y Roles": 1}]),

        ("seed-course-py102", a4, [{"Estructuras y Tipado": 2, "Servicios con Flask": 1, "Pruebas Automatizadas": 2}]),
    ]

    new_enrollments = 0
    new_attempts = 0
    for course_id, student, patterns in enroll_plan:
        if ensure_enrollment(course_id, student):
            new_enrollments += 1
        new_attempts += seed_student_attempts(student, course_id, patterns)

    # 3. Progresión realista de estados en recomendaciones y asignaciones manuales del docente
    advance_one_recommendation(a1, seed_courses.COURSE_ID, "in_progress")
    advance_one_recommendation(a3, seed_courses.COURSE_ID, "completed")
    advance_one_recommendation(a1, "seed-course-bd201", "in_progress")

    new_manual = 0
    if ensure_manual_recommendation(
        teacher,
        a3,
        seed_courses.COURSE_ID,
        "Árboles Binarios",
        "Taller guiado de recorridos en árbol",
        "Traza paso a paso un recorrido Inorden y Preorden sobre un árbol binario de búsqueda de 7 nodos.",
        level=2,
        note="Refuerzo previo a la evaluación final.",
    ):
        new_manual += 1

    if ensure_manual_recommendation(
        teacher,
        a1,
        "seed-course-bd201",
        "Reglas de Seguridad",
        "Laboratorio de reglas por rol en Firestore",
        "Redacta y valida dos reglas de lectura/escritura diferenciando student y teacher en firestore.rules.",
        level=1,
        note="Enfócate en bloquear lectura directa de respuestas.",
    ):
        new_manual += 1

    totals = {
        col: len(list(db.collection(col).stream()))
        for col in ("users", "courses", "questions", "enrollments", "attempts", "masteryProfiles", "recommendations")
    }
    return {
        "new_enrollments": new_enrollments,
        "new_attempts": new_attempts,
        "new_manual_recommendations": new_manual,
        "firestore_totals": totals,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga datos demo completos R3 en Firebase Auth y Firestore")
    parser.add_argument(
        "--sync-passwords",
        action="store_true",
        help="Sincroniza las contraseñas demo (@aulamentor.test) existentes en Firebase Auth con docs/manual.md",
    )
    args = parser.parse_args()
    summary = seed_demo_r3(sync_passwords=args.sync_passwords)
    print("Seed R3 completado:", summary)


if __name__ == "__main__":
    main()
