import os

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

from src.auth.security import authenticate_request
from src.core.errors import register_error_handlers
from src.firebase.client import ensure_firebase, sanitize_emulator_env
from src.http.mentor_routes import register_mentor_routes
from src.http.routes_adaptive import adaptive_bp
from src.http.routes_ai import ai_bp
from src.http.routes_auth import auth_bp
from src.http.routes_health import health_bp


def create_app(testing: bool = False) -> Flask:
    if not testing:
        load_dotenv()
        sanitize_emulator_env()

    app = Flask(__name__)
    app.config.update(
        TESTING=testing,
        MAX_CONTENT_LENGTH=256 * 1024
    )
    register_error_handlers(app)

    allowed = [o.strip() for o in os.getenv('CORS_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(',') if o.strip()]
    CORS(app, origins=allowed, allow_headers=['Authorization', 'Content-Type'], methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'])

    if not testing:
        ensure_firebase()

    app.before_request(authenticate_request)

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        return response

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(adaptive_bp)
    app.register_blueprint(ai_bp)
    register_mentor_routes(app)

    return app
