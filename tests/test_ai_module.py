import pytest

from src.services import ai_service
from src.services.adaptive_service import process_attempt_adaptation
from tests.mentor_support import STUDENT, TEACHER, course, db  # noqa: F401


@pytest.fixture(autouse=True)
def _reset_ai_state():
    ai_service.set_ai_client(None)
    ai_service.reset_burst_limiter()
    yield
    ai_service.set_ai_client(None)
    ai_service.reset_burst_limiter()


def _setup_student_attempt(db, course):
    course_doc = db.collection("courses").document(course["id"]).get().to_dict()
    course_doc["id"] = course["id"]
    questions = [
        {"id": qid, **data}
        for qid, data in db.dump("questions").items()
        if data.get("course_id") == course["id"]
    ]
    db.collection("enrollments").document(f"{course['id']}_mock-student-uid").set(
        {
            "course_id": course["id"],
            "student_uid": "mock-student-uid",
            "student_name": "Estudiante Prueba",
            "status": "enrolled",
        }
    )
    out = process_attempt_adaptation(
        course_doc,
        {
            "id": "att-ai-1",
            "course_id": course["id"],
            "student_uid": "mock-student-uid",
            "attempt_number": 1,
        },
        graded_items=[
            {"topic": "Arreglos y Listas", "difficulty": 1, "is_correct": False},
            {"topic": "Árboles Binarios", "difficulty": 3, "is_correct": True},
        ],
        course_questions=questions,
    )
    return course_doc, questions, out


def test_duplicate_pending_recommendations_are_replaced(course, db):
    course_doc, questions, _ = _setup_student_attempt(db, course)
    process_attempt_adaptation(
        course_doc,
        {
            "id": "att-ai-2",
            "course_id": course["id"],
            "student_uid": "mock-student-uid",
            "attempt_number": 2,
        },
        graded_items=[{"topic": "Arreglos y Listas", "difficulty": 1, "is_correct": False}],
        course_questions=questions,
    )
    pending_arrays = [
        rec
        for rec in db.dump("recommendations").values()
        if rec["student_uid"] == "mock-student-uid"
        and rec["topic"] == "Arreglos y Listas"
        and rec["status"] == "pending"
    ]
    assert len(pending_arrays) == 1
    assert pending_arrays[0]["attempt_id"] == "att-ai-2"


def test_ai_status_reports_deterministic_fallback_without_key(client, db, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    res = client.get("/api/v1/ai/status", headers=STUDENT)
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["ai_available"] is False
    assert data["mode"] == "deterministic_fallback"
    assert data["prompt_version"] == "v1"


def test_recommendation_feedback_fallback_idempotency_and_ownership(client, course, db):
    _, _, out = _setup_student_attempt(db, course)
    rec = next(r for r in out["recommendations"] if r["topic"] == "Arreglos y Listas")

    first = client.post(f"/api/v1/recommendations/{rec['id']}/feedback", headers=STUDENT)
    assert first.status_code == 200
    body1 = first.get_json()["data"]
    assert body1["source"] == "adaptive"
    assert body1["ai_available"] is False
    assert len(body1["feedback"].split()) <= 120

    # Idempotente: no consume cuota extra en la segunda llamada
    second = client.post(f"/api/v1/recommendations/{rec['id']}/feedback", headers=STUDENT)
    assert second.status_code == 200
    assert second.get_json()["data"]["id"] == body1["id"]
    usage_docs = list(db.dump("aiUsage").values())
    student_usage = next(u for u in usage_docs if u["uid"] == "mock-student-uid")
    assert student_usage["count"] == 1

    # Otro estudiante no puede pedirla
    denied = client.post(
        f"/api/v1/recommendations/{rec['id']}/feedback",
        headers={"Authorization": "Bearer mock-teacher"},
    )
    assert denied.status_code == 403


def test_feedback_uses_injected_ai_client_without_pii_and_falls_back_on_error(client, course, db):
    _, _, out = _setup_student_attempt(db, course)
    rec = next(r for r in out["recommendations"] if r["topic"] == "Arreglos y Listas")
    captured = {}

    class FakeAI:
        def generate_feedback(self, context):
            captured.update(context)
            return {"feedback": "Repasa índices y recorridos lineales antes de intentar ejercicios de nivel intermedio."}

        def generate_practice(self, context):
            raise RuntimeError("timeout")

        def generate_summary(self, context):
            return {"summary": "Resumen IA", "critical_topics": [], "suggested_actions": ["Repasar arreglos"]}

    ai_service.set_ai_client(FakeAI())
    res = client.post(f"/api/v1/recommendations/{rec['id']}/feedback", headers=STUDENT)
    assert res.status_code == 200
    assert res.get_json()["data"]["source"] == "ai"
    assert "email" not in captured and "student_uid" not in captured and "uid" not in captured

    # Cuando el proveedor falla al generar práctica, cae al banco/plantilla
    ps = client.post(
        "/api/v1/practice-sets",
        json={"course_id": course["id"], "topic": "Arreglos y Listas"},
        headers=STUDENT,
    )
    assert ps.status_code == 201
    assert ps.get_json()["data"]["source"] == "bank"


def test_practice_set_hides_correct_index_and_does_not_alter_mastery(client, course, db):
    _setup_student_attempt(db, course)
    mastery_before = dict(db.dump("masteryProfiles"))

    # Tema ya dominado (>=85) -> 409
    mastered = client.post(
        "/api/v1/practice-sets",
        json={"course_id": course["id"], "topic": "Árboles Binarios"},
        headers=STUDENT,
    )
    assert mastered.status_code == 409

    created = client.post(
        "/api/v1/practice-sets",
        json={"course_id": course["id"], "topic": "Arreglos y Listas"},
        headers=STUDENT,
    )
    assert created.status_code == 201
    ps = created.get_json()["data"]
    assert len(ps["questions"]) == 3
    for q in ps["questions"]:
        assert "correct_index" not in q

    answers = [{"question_id": q["id"], "selected_index": 0} for q in ps["questions"]]
    graded = client.post(f"/api/v1/practice-sets/{ps['id']}/answers", json={"answers": answers}, headers=STUDENT)
    assert graded.status_code == 200
    gdata = graded.get_json()["data"]
    assert gdata["affects_mastery"] is False
    assert len(gdata["results"]) == 3
    assert db.dump("masteryProfiles") == mastery_before


def test_course_ai_summary_and_quota_enforcement(client, course, db, monkeypatch):
    _setup_student_attempt(db, course)
    assert client.get(f"/api/v1/courses/{course['id']}/ai-summary", headers=STUDENT).status_code == 403

    res = client.get(f"/api/v1/courses/{course['id']}/ai-summary", headers=TEACHER)
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["source"] == "adaptive"
    assert len(data["critical_topics"]) >= 1
    assert "mock-student-uid" not in str(data)
    assert "Estudiante Prueba" not in str(data)

    # Cache hit en segunda consulta
    res2 = client.get(f"/api/v1/courses/{course['id']}/ai-summary", headers=TEACHER)
    assert res2.status_code == 200
    assert res2.get_json()["data"]["id"] == data["id"]

    # Límite diario por usuario -> 429 AI_QUOTA_EXCEEDED
    monkeypatch.setenv("AI_DAILY_LIMIT_PER_USER", "1")
    limited = client.get(f"/api/v1/courses/{course['id']}/ai-summary?refresh=true", headers=TEACHER)
    assert limited.status_code == 429
    assert limited.get_json()["error"]["code"] == "AI_QUOTA_EXCEEDED"
