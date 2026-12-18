# API REST — AulaMentor AI (v1)

Base: `/api/v1`. Autenticación: `Authorization: Bearer <Firebase ID token>` (en pruebas: `mock-teacher`, `mock-student`, `mock-admin`).

**Éxito:** `{"success": true, "data": ...}` — **Error:** `{"success": false, "error": {"code", "message", "details"}}`.

| Código | Cuándo |
|---|---|
| 401 `UNAUTHENTICATED` | Falta token o es inválido |
| 403 `FORBIDDEN` / `NOT_ENROLLED` | Rol sin permiso, docente ajeno o estudiante sin inscripción `enrolled` |
| 404 `COURSE_NOT_FOUND` / `QUESTION_NOT_FOUND` | El recurso no existe |
| 409 | `DUPLICATE_CODE`, `ALREADY_ENROLLED`, `COURSE_ARCHIVED`, `TOPIC_IN_USE` |
| 422 `VALIDATION_ERROR` / `INVALID_TOPIC` / `INVALID_QUESTION` / `DUPLICATE_ANSWER` | Datos inválidos (`details.fields` lista cada campo) |

## Cursos

| Método y ruta | Roles | Descripción |
|---|---|---|
| `GET /courses` | todos | Docente: sus cursos · Admin: todos · Estudiante: catálogo activo + `enrollment_status` |
| `POST /courses` | teacher, admin | Crea curso `{title, code, description?, topics[]}` → 201 |
| `GET /courses/<id>` | todos | Detalle (estudiante solo si el curso está activo) |
| `PATCH /courses/<id>` | dueño, admin | Edición parcial `{title?, description?, topics?, status?}`. No se puede quitar un tema con preguntas activas (409 `TOPIC_IN_USE`) |
| `DELETE /courses/<id>` | dueño, admin | **Baja lógica**: `status = "archived"` (el documento se conserva) |

## Preguntas

| Método y ruta | Roles | Descripción |
|---|---|---|
| `GET /courses/<id>/questions` | todos | Staff: banco completo con `correct_index`. Estudiante inscrito: solo activas **sin** `correct_index` ni actividad de refuerzo |
| `POST /courses/<id>/questions` | dueño, admin | Crea pregunta `{topic, difficulty 1-3, statement, options[4], correct_index, reinforcement_activity?}` → 201 |
| `PATCH /courses/<id>/questions/<qid>` | dueño, admin | Edición parcial (mismos campos + `active`) |
| `DELETE /courses/<id>/questions/<qid>` | dueño, admin | **Baja lógica**: `active = false` (sale del examen, queda en el historial) |

## Inscripciones

| Método y ruta | Roles | Descripción |
|---|---|---|
| `POST /enrollments` | student | Body `{course_id}`. Crea `enrollments/<course_id>_<uid>` con `status="enrolled"` → 201. Curso archivado → 409, repetida → 409 `ALREADY_ENROLLED` |
| `GET /enrollments/my` | student | Mis inscripciones (con `course_title`) |
| `GET /courses/<id>/enrollments` | dueño, admin | Lista de estudiantes inscritos |

## Intentos de examen

| Método y ruta | Roles | Descripción |
|---|---|---|
| `POST /attempts` | student | Body `{course_id, answers: [{question_id, selected_index 0-3}]}`. Requiere inscripción `enrolled` (403 `NOT_ENROLLED`). El servidor califica con `correct_index` (que nunca sale), guarda el intento y ejecuta el motor adaptativo → 201 |
| `GET /attempts?course_id=&student_uid=` | todos | Estudiante: solo los suyos · Docente: de sus cursos · Admin: todos |

**Respuesta de `POST /attempts`:** `score` (0-100, ponderado por dificultad 1.0 / 1.5 / 2.0), `attempt_number`, `correct_count`, `total_questions`, `answers[]` (`question_id, topic, difficulty, selected_index, is_correct`), `topic_breakdown[]` (`topic, correct, total, accuracy, weighted_accuracy`), más `mastery_profiles[]` y `recommendations[]` generados por el motor de dominio.

## Dominio y recomendaciones (motor adaptativo)

`GET /mastery/<course_id>`, `GET /recommendations`, `PATCH /recommendations/<id>/status` — ver la sección del algoritmo en `docs/model.md`.

## Analítica del docente y refuerzo manual (R3)

| Método y ruta | Roles | Descripción |
|---|---|---|
| `GET /courses/<id>/analytics` | dueño, admin | Consolida inscripciones, intentos y perfiles de dominio de todo el grupo |
| `POST /courses/<id>/recommendations` | dueño, admin | Asigna un refuerzo **manual** a un estudiante inscrito → 201 |

**`GET /courses/<id>/analytics` → `data`:**

```json
{
  "course": {"id": "...", "title": "...", "code": "EDA-101", "status": "active", "topics": ["..."]},
  "summary": {
    "students_enrolled": 2, "students_with_attempts": 2, "total_attempts": 2,
    "average_score": 50.0, "average_mastery": 50.0, "open_recommendations": 4
  },
  "weakest_topic": {"topic": "Árboles Binarios", "average_mastery": 0.0, "failure_rate": 100.0, "alert": true, "...": "..."},
  "topics": [
    {"topic": "Arreglos y Listas", "students_evaluated": 2, "average_mastery": 100.0, "average_accuracy": 100.0,
     "failure_rate": 0.0, "students_needing_reinforcement": 0, "alert": false}
  ],
  "students": [
    {"student_uid": "...", "student_name": "...", "enrollment_status": "enrolled", "attempts_count": 1,
     "last_score": 50.0, "best_score": 50.0, "average_mastery": 50.0, "weakest_topic": "Árboles Binarios",
     "topics": [{"topic": "...", "mastery_score": 100.0, "level": "dominado"}], "open_recommendations": 2}
  ]
}
```

- `average_score`: media del **último** intento de cada estudiante. `average_mastery`: media de los perfiles de dominio.
- `failure_rate` (por tema): % de estudiantes evaluados en nivel `requiere_refuerzo`.
- `alert = true` cuando el dominio promedio del tema es menor a `60` (requiere intervención grupal).
- `weakest_topic`: tema con menor dominio promedio (`null` si aún no hay intentos). Los campos numéricos son `null` si no hay datos.

**`POST /courses/<id>/recommendations`** — body:
`{"student_uid", "topic", "activity_title", "activity_description", "recommended_level": 1-3 (opcional, default 2), "note" (opcional)}`.
Errores: `422 STUDENT_NOT_ENROLLED`, `422 INVALID_TOPIC`, `409 COURSE_ARCHIVED`, `403 FORBIDDEN`. El documento se guarda en `recommendations` con `source: "manual"` y `status: "pending"`; el estudiante lo ve en `GET /recommendations` y avanza su estado con `PATCH /recommendations/<id>/status`.


## Endpoints agregados en Sprint 3 (Demo y capa de apoyo)

- `POST /api/v1/auth/demo`: emite un custom token de Firebase Auth para `demo-student-aulamentor` o `demo-teacher-aulamentor`. Requiere `DEMO_MODE=true` (en caso contrario responde `403 DEMO_DISABLED`).
- `PUT /api/v1/auth/role`: endurecido; pasar a `teacher` requiere rol `admin` o `invite_code` coincidente con `TEACHER_INVITE_CODE`.
- `GET /api/v1/ai/status`: indica `ai_available`, `mode` (`ai` o `deterministic_fallback`), `prompt_version` y cuota diaria restante.
- `POST /api/v1/recommendations/<recommendation_id>/feedback`: retroalimentación idempotente (<= 120 palabras, sin PII) para el estudiante dueño.
- `POST /api/v1/practice-sets`: crea un set de 3 preguntas de práctica para temas con dominio < 85 sin exponer `correct_index`.
- `POST /api/v1/practice-sets/<set_id>/answers`: califica un set de práctica en el servidor sin alterar el dominio oficial.
- `GET /api/v1/courses/<course_id>/ai-summary`: resumen ejecutivo agregado del grupo para el docente titular o admin (caché por hash de agregados, admite `?refresh=true`).
