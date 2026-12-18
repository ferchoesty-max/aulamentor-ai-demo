from flask import Blueprint, g, request

from src.http.envelope import ok
from src.http.validation import parse_body
from src.schemas.ai import PracticeSetCreate, PracticeSetSubmit
from src.services import ai_service

ai_bp = Blueprint("ai", __name__)


@ai_bp.route("/api/v1/ai/status", methods=["GET"])
def ai_status():
    return ok(ai_service.get_ai_status(g.current_user))


@ai_bp.route("/api/v1/recommendations/<recommendation_id>/feedback", methods=["POST"])
def recommendation_feedback(recommendation_id: str):
    return ok(ai_service.generate_recommendation_feedback(g.current_user, recommendation_id))


@ai_bp.route("/api/v1/practice-sets", methods=["POST"])
def create_practice_set():
    payload = parse_body(PracticeSetCreate)
    return ok(ai_service.create_practice_set(g.current_user, payload.course_id, payload.topic), 201)


@ai_bp.route("/api/v1/practice-sets/<set_id>/answers", methods=["POST"])
def submit_practice_answers(set_id: str):
    payload = parse_body(PracticeSetSubmit)
    answers = [item.model_dump() for item in payload.answers]
    return ok(ai_service.submit_practice_set(g.current_user, set_id, answers))


@ai_bp.route("/api/v1/courses/<course_id>/ai-summary", methods=["GET"])
def course_ai_summary(course_id: str):
    refresh = request.args.get("refresh", "").strip().lower() in {"1", "true", "yes"}
    return ok(ai_service.get_course_ai_summary(g.current_user, course_id, force_refresh=refresh))
