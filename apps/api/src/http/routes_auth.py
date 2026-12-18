import hmac
import os

from firebase_admin import auth as fb_auth
from flask import Blueprint, g, jsonify, request

from src.auth.security import demo_mode_enabled
from src.core.errors import ApiError
from src.firebase.client import ensure_firebase
from src.repositories.base import FirestoreRepository

auth_bp = Blueprint('auth', __name__)
users_repo = FirestoreRepository('users')

DEMO_ACCOUNTS = {
    'student': {
        'uid': 'demo-student-aulamentor',
        'email': 'estudiante.demo@aulamentor.demo',
        'display_name': 'Estudiante Demo',
    },
    'teacher': {
        'uid': 'demo-teacher-aulamentor',
        'email': 'docente.demo@aulamentor.demo',
        'display_name': 'Docente Demo',
    },
}


@auth_bp.route('/api/v1/auth/me', methods=['GET'])
def get_current_user():
    user = getattr(g, 'current_user', None)
    if not user:
        raise ApiError('No autenticado', 401, 'UNAUTHENTICATED')
    return jsonify({
        'success': True,
        'data': user
    }), 200


@auth_bp.route('/api/v1/auth/demo', methods=['POST'])
def issue_demo_token():
    if not demo_mode_enabled():
        raise ApiError('Modo demo deshabilitado en este entorno', 403, 'DEMO_DISABLED')

    payload = request.get_json(silent=True) or {}
    role = str(payload.get('role', 'student')).strip().lower()
    if role not in DEMO_ACCOUNTS:
        raise ApiError('Rol demo no valido. Permitidos: student, teacher', 422, 'VALIDATION_ERROR')

    account = DEMO_ACCOUNTS[role]
    uid = account['uid']
    profile = users_repo.find_by_id(uid)
    if profile is None:
        users_repo.create({
            'uid': uid,
            'email': account['email'],
            'display_name': account['display_name'],
            'role': role,
        }, doc_id=uid)
    elif profile.get('role') != role:
        users_repo.update(uid, {'role': role})

    ensure_firebase()
    raw_token = fb_auth.create_custom_token(uid, {'role': role})
    custom_token = raw_token.decode('utf-8') if isinstance(raw_token, (bytes, bytearray)) else str(raw_token)

    return jsonify({
        'success': True,
        'data': {
            'custom_token': custom_token,
            'uid': uid,
            'role': role,
            'display_name': account['display_name'],
        }
    }), 200


@auth_bp.route('/api/v1/auth/role', methods=['PUT'])
def update_user_role():
    user = getattr(g, 'current_user', None)
    if not user:
        raise ApiError('No autenticado', 401, 'UNAUTHENTICATED')

    payload = request.get_json(silent=True) or {}
    new_role = str(payload.get('role', '')).strip().lower()
    if new_role not in {'teacher', 'student', 'admin'}:
        raise ApiError('Rol no valido. Permitidos: teacher, student, admin', 422, 'VALIDATION_ERROR')

    target_uid = payload.get('uid', user['uid'])
    is_admin = user.get('role') == 'admin'

    if target_uid != user['uid'] and not is_admin:
        raise ApiError('Solo administradores pueden cambiar roles de otros usuarios', 403, 'FORBIDDEN')
    if new_role == 'admin' and not is_admin:
        raise ApiError('Solo un administrador puede asignar el rol admin', 403, 'FORBIDDEN')
    if is_admin and target_uid == user['uid'] and new_role != 'admin':
        raise ApiError('Un administrador no puede quitarse su propio rol', 403, 'FORBIDDEN')

    if new_role == 'teacher' and not is_admin:
        expected_code = os.getenv('TEACHER_INVITE_CODE', '').strip()
        provided_code = str(payload.get('invite_code', '')).strip()
        if not expected_code or not provided_code or not hmac.compare_digest(provided_code, expected_code):
            raise ApiError('Se requiere un codigo de invitacion valido para obtener rol docente', 403, 'FORBIDDEN')

    updated = users_repo.update(target_uid, {'role': new_role})
    return jsonify({
        'success': True,
        'data': updated
    }), 200
