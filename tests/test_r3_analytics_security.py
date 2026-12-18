from pathlib import Path

import pytest

from src.schemas.attempts import AttemptCreate
from src.services import attempt_service
from tests.mentor_support import ADMIN, STUDENT, TEACHER, course, db

OTHER_TEACHER = {"Authorization": "Bearer mock-teacher"}

def _enroll_doc(db, course_id, uid, name, status="enrolled"):
    db.collection("enrollments").document(f"{course_id}_{uid}").set(
        {"course_id": course_id, "student_uid": uid, "student_name": name, "status": status, "enrolled_at": "2026-12-01T00:00:00+00:00"}
    )

def _exam(client, course_id):
    return client.get(f"/api/v1/courses/{course_id}/questions", headers=STUDENT).get_json()["data"]

def _answers(exam, right_topic):
    return [{"question_id": q["id"], "selected_index": 1 if q["topic"] == right_topic else 0} for q in exam]

@pytest.fixture
def graded_group(client, course, db):
    cid = course["id"]
    client.post("/api/v1/enrollments", json={"course_id": cid}, headers=STUDENT)
    exam = _exam(client, cid)
    client.post("/api/v1/attempts", json={"course_id": cid, "answers": _answers(exam, "Arreglos y Listas")}, headers=STUDENT)
    _enroll_doc(db, cid, "alumno-2", "Zoe Alumna")
    attempt_service.submit_attempt(
        {"uid": "alumno-2", "role": "student", "display_name": "Zoe Alumna"},
        AttemptCreate(course_id=cid, answers=_answers(exam, "Arreglos y Listas")),
    )
    return cid

def test_analytics_computes_group_metrics_and_weakest_topic(client, graded_group):
    res = client.get(f"/api/v1/courses/{graded_group}/analytics", headers=TEACHER)
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["summary"]["students_enrolled"] == 2 and data["summary"]["total_attempts"] == 2
    assert data["summary"]["average_score"] == 50.0
    assert data["weakest_topic"]["topic"] == "Árboles Binarios"
    by_topic = {t["topic"]: t for t in data["topics"]}
    assert by_topic["Arreglos y Listas"]["average_mastery"] == 100.0 and by_topic["Arreglos y Listas"]["alert"] is False
    assert by_topic["Árboles Binarios"]["failure_rate"] == 100.0 and by_topic["Árboles Binarios"]["alert"] is True
    assert [s["student_name"] for s in data["students"]] == ["Usuario Student", "Zoe Alumna"]
    assert all(s["weakest_topic"] == "Árboles Binarios" and s["last_score"] == 50.0 for s in data["students"])

def test_analytics_empty_course_returns_nulls(client, course):
    data = client.get(f"/api/v1/courses/{course['id']}/analytics", headers=TEACHER).get_json()["data"]
    assert data["weakest_topic"] is None and data["summary"]["average_score"] is None
    assert data["summary"]["students_enrolled"] == 0 and data["students"] == []

def test_analytics_route_protected_by_role_and_owner(client, course, db):
    cid = course["id"]
    url = f"/api/v1/courses/{cid}/analytics"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=STUDENT).status_code == 403
    assert client.get(url, headers=ADMIN).status_code == 200
    assert client.get("/api/v1/courses/no-existe/analytics", headers=TEACHER).status_code == 404
    db.collection("courses").document("ajeno").set(
        {"title": "Ajeno", "code": "AJ-9", "teacher_uid": "otro-docente", "status": "active", "topics": ["Tema Z"]}
    )
    assert client.get("/api/v1/courses/ajeno/analytics", headers=TEACHER).status_code == 403

def test_manual_recommendation_flow_and_valid_transitions(client, graded_group):
    cid = graded_group
    body = {
        "student_uid": "mock-student-uid",
        "topic": "Árboles Binarios",
        "activity_title": "Ejercicios de recorridos",
        "activity_description": "Resuelve 3 ejercicios de inorden y preorden.",
        "recommended_level": 1,
        "note": "Repasa antes del viernes",
    }
    created = client.post(f"/api/v1/courses/{cid}/recommendations", json=body, headers=TEACHER)
    assert created.status_code == 201
    rec = created.get_json()["data"]
    assert rec["source"] == "manual" and rec["status"] == "pending" and rec["assigned_by"] == "mock-teacher-uid"
    assert "Repasa antes del viernes" in rec["explanation"]

    mine = client.get(f"/api/v1/recommendations?course_id={cid}", headers=STUDENT).get_json()["data"]
    assert rec["id"] in [r["id"] for r in mine]
    url = f"/api/v1/recommendations/{rec['id']}/status"
    assert client.patch(url, json={"status": "in_progress"}, headers=STUDENT).status_code == 200
    assert client.patch(url, json={"status": "completed"}, headers=STUDENT).status_code == 200

def test_invalid_recommendation_status_transitions(client, graded_group):
    recs = client.get(f"/api/v1/recommendations?course_id={graded_group}", headers=STUDENT).get_json()["data"]
    rec_id = recs[0]["id"]
    url = f"/api/v1/recommendations/{rec_id}/status"
    skip = client.patch(url, json={"status": "completed"}, headers=STUDENT)  # pending -> completed
    assert skip.status_code == 409 and skip.get_json()["error"]["code"] == "INVALID_STATUS_TRANSITION"
    assert client.patch(url, json={"status": "inventado"}, headers=STUDENT).status_code == 422
    client.patch(url, json={"status": "in_progress"}, headers=STUDENT)
    client.patch(url, json={"status": "completed"}, headers=STUDENT)
    back = client.patch(url, json={"status": "pending"}, headers=STUDENT)  # completed -> pending
    assert back.status_code == 409
    assert client.patch("/api/v1/recommendations/no-existe/status", json={"status": "in_progress"}, headers=STUDENT).status_code == 404

def test_manual_recommendation_rejects_invalid_requests(client, graded_group, db):
    cid = graded_group
    url = f"/api/v1/courses/{cid}/recommendations"
    good = {
        "student_uid": "mock-student-uid",
        "topic": "Árboles Binarios",
        "activity_title": "Refuerzo manual",
        "activity_description": "Descripción suficiente para la actividad.",
    }
    assert client.post(url, json=good, headers=STUDENT).status_code == 403
    assert client.post(url, json={**good, "student_uid": "desconocido"}, headers=TEACHER).get_json()["error"]["code"] == "STUDENT_NOT_ENROLLED"
    assert client.post(url, json={**good, "topic": "Otro tema"}, headers=TEACHER).get_json()["error"]["code"] == "INVALID_TOPIC"
    assert client.post(url, json={**good, "recommended_level": 7}, headers=TEACHER).status_code == 422
    assert client.post(url, json={**good, "extra": 1}, headers=TEACHER).status_code == 422
    db.collection("courses").document(cid).update({"status": "archived"})
    assert client.post(url, json=good, headers=TEACHER).status_code == 409

def test_duplicate_enrollment_is_rejected_and_not_stored_twice(client, course, db):
    cid = course["id"]
    first = client.post("/api/v1/enrollments", json={"course_id": cid}, headers=STUDENT)
    second = client.post("/api/v1/enrollments", json={"course_id": cid}, headers=STUDENT)
    assert first.status_code == 201
    assert second.status_code == 409 and second.get_json()["error"]["code"] == "ALREADY_ENROLLED"
    assert list(db.dump("enrollments")) == [f"{cid}_mock-student-uid"]

@pytest.mark.parametrize(
    "method,path,headers,expected",
    [
        ("post", "/api/v1/courses", STUDENT, 403),
        ("patch", "/api/v1/courses/x", STUDENT, 403),
        ("delete", "/api/v1/courses/x", STUDENT, 403),
        ("post", "/api/v1/courses/x/questions", STUDENT, 403),
        ("get", "/api/v1/courses/x/enrollments", STUDENT, 403),
        ("get", "/api/v1/courses/x/analytics", STUDENT, 403),
        ("post", "/api/v1/courses/x/recommendations", STUDENT, 403),
        ("post", "/api/v1/enrollments", TEACHER, 403),
        ("get", "/api/v1/enrollments/my", TEACHER, 403),
        ("post", "/api/v1/attempts", TEACHER, 403),
        ("get", "/api/v1/courses", None, 401),
        ("get", "/api/v1/attempts", None, 401),
    ],
)
def test_protected_routes_by_role(client, method, path, headers, expected):
    response = getattr(client, method)(path, json={}, headers=headers or {})
    assert response.status_code == expected

def test_firestore_rules_deny_client_writes_and_hide_questions():
    rules = (Path(__file__).resolve().parent.parent / "firebase" / "firestore.rules").read_text(encoding="utf-8")
    for collection in ("users", "courses", "questions", "enrollments", "attempts", "masteryProfiles", "recommendations"):
        block = rules.split(f"match /{collection}/")[1].split("match /")[0]
        assert "allow write: if false;" in block, collection
    questions_block = rules.split("match /questions/")[1].split("match /")[0]
    assert "student" not in questions_block
    assert "match /{document=**}" in rules and "allow read, write: if false;" in rules.split("match /{document=**}")[1]
