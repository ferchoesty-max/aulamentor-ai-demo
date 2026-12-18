from tests.mentor_support import STUDENT, TEACHER


def _user_doc(db, uid, role):
    db.collection("users").document(uid).set({"uid": uid, "role": role, "email": f"{uid}@x.test"})

def test_student_cannot_promote_self_to_admin(client, db):
    _user_doc(db, "mock-student-uid", "student")
    res = client.put("/api/v1/auth/role", json={"role": "admin"}, headers=STUDENT)
    assert res.status_code == 403
    assert db.dump("users")["mock-student-uid"]["role"] == "student"

def test_student_can_choose_teacher_and_cannot_change_others(client, db):
    _user_doc(db, "mock-student-uid", "student")
    _user_doc(db, "otro", "student")
    assert client.put("/api/v1/auth/role", json={"role": "teacher"}, headers=STUDENT).status_code == 200
    assert client.put("/api/v1/auth/role", json={"role": "admin", "uid": "otro"}, headers=TEACHER).status_code == 403

def test_admin_can_assign_roles(client, db):
    _user_doc(db, "otro", "student")
    res = client.put("/api/v1/auth/role", json={"role": "admin", "uid": "otro"}, headers={"Authorization": "Bearer mock-admin"})
    assert res.status_code == 200 and db.dump("users")["otro"]["role"] == "admin"

def test_mock_tokens_rejected_outside_tests(app, monkeypatch):
    monkeypatch.delenv("ALLOW_MOCK_AUTH", raising=False)
    app.config["TESTING"] = False
    monkeypatch.setattr("src.auth.security.ensure_firebase", lambda: None)

    def boom(*a, **k):
        raise ValueError("token inválido")

    monkeypatch.setattr("src.auth.security.auth.verify_id_token", boom)
    res = app.test_client().get("/api/v1/auth/me", headers=STUDENT)
    assert res.status_code == 401
    monkeypatch.setenv("ALLOW_MOCK_AUTH", "true")
    assert app.test_client().get("/api/v1/auth/me", headers=STUDENT).status_code == 200
