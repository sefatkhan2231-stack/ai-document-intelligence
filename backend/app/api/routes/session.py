
from fastapi import APIRouter

from app.core.security import create_visitor_token

router = APIRouter(
    prefix="/api/v1/session",
    tags=["Visitor Session"],
)


@router.post("/")
def create_session():
    return create_visitor_token()
