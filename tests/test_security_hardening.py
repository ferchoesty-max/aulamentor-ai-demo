from tests.mentor_support import STUDENT, TEACHER, db  # noqa: F401


def _user_doc(db, uid, role):
    db.collection("users").document(uid).set({"uid": uid, "role": role, "email": f"{uid}@x.test"})


def test_student_cannot_promote_self_to_admin(client, db):
    _user_doc(db, "mock-student-uid", "student")
    res = client.put("/api/v1/auth/role", json={"role": "admin"}, headers=STUDENT)
    assert res.status_code == 403
    assert db.dump("users")["mock-student-uid"]["role"] == "student"


def test_student_cannot_self_escalate_to_teacher_without_invite_code(client, db, monkeypatch):
    monkeypatch.setenv("TEACHER_INVITE_CODE", "SECRETO-2026")
    _user_doc(db, "mock-student-uid", "student")
    _user_doc(db, "otro", "student")
    assert client.put("/api/v1/auth/role", json={"role": "teacher"}, headers=STUDENT).status_code == 403
    assert client.put("/api/v1/auth/role", json={"role": "teacher", "invite_code": "incorrecto"}, headers=STUDENT).status_code == 403
    assert db.dump("users")["mock-student-uid"]["role"] == "student"
    assert client.put("/api/v1/auth/role", json={"role": "admin", "uid": "otro"}, headers=TEACHER).status_code == 403


def test_student_can_claim_teacher_with_valid_invite_code(client, db, monkeypatch):
    monkeypatch.setenv("TEACHER_INVITE_CODE", "SECRETO-2026")
    _user_doc(db, "mock-student-uid", "student")
    res = client.put("/api/v1/auth/role", json={"role": "teacher", "invite_code": "SECRETO-2026"}, headers=STUDENT)
    assert res.status_code == 200
    assert db.dump("users")["mock-student-uid"]["role"] == "teacher"


def test_admin_can_assign_roles(client, db):
    _user_doc(db, "otro", "student")
    res = client.put("/api/v1/auth/role", json={"role": "admin", "uid": "otro"}, headers={"Authorization": "Bearer mock-admin"})
    assert res.status_code == 200 and db.dump("users")["otro"]["role"] == "admin"


def test_mock_tokens_rejected_outside_tests_and_401_hides_error_detail(app, monkeypatch):
    monkeypatch.delenv("ALLOW_MOCK_AUTH", raising=False)
    app.config["TESTING"] = False
    monkeypatch.setattr("src.auth.security.ensure_firebase", lambda: None)

    def boom(*a, **k):
        raise ValueError("detalle interno secreto firebase")

    monkeypatch.setattr("src.auth.security.auth.verify_id_token", boom)
    res = app.test_client().get("/api/v1/auth/me", headers=STUDENT)
    assert res.status_code == 401
    assert "detalle interno secreto" not in res.get_data(as_text=True)
    monkeypatch.setenv("ALLOW_MOCK_AUTH", "true")
    assert app.test_client().get("/api/v1/auth/me", headers=STUDENT).status_code == 200


def test_demo_endpoint_gated_by_demo_mode(client, db, monkeypatch):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    res_off = client.post("/api/v1/auth/demo", json={"role": "student"})
    assert res_off.status_code == 403

    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setattr("src.http.routes_auth.ensure_firebase", lambda: None)
    monkeypatch.setattr("src.http.routes_auth.fb_auth.create_custom_token", lambda uid, claims=None: b"demo-custom-token")
    res_on = client.post("/api/v1/auth/demo", json={"role": "teacher"})
    assert res_on.status_code == 200
    body = res_on.get_json()
    assert body["data"]["custom_token"] == "demo-custom-token"
    assert body["data"]["role"] == "teacher"
    assert db.dump("users")["demo-teacher-aulamentor"]["role"] == "teacher"


def test_security_headers_present(client):
    res = client.get("/api/v1/health")
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("X-Frame-Options") == "DENY"
