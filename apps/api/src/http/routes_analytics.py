from flask import Blueprint, g

from src.auth.security import require_roles
from src.http.envelope import ok
from src.http.validation import parse_body
from src.schemas.recommendations import ManualRecommendationCreate
from src.services import analytics_service
from src.services.access import STAFF_ROLES

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/v1")

@analytics_bp.get("/courses/<course_id>/analytics")
@require_roles(*STAFF_ROLES)
def course_analytics(course_id: str):
    return ok(analytics_service.get_course_analytics(g.current_user, course_id))

@analytics_bp.post("/courses/<course_id>/recommendations")
@require_roles(*STAFF_ROLES)
def assign_recommendation(course_id: str):
    payload = parse_body(ManualRecommendationCreate)
    return ok(analytics_service.assign_manual_recommendation(g.current_user, course_id, payload), 201)
