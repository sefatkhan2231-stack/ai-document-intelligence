
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings

from sqlalchemy.orm import Session
from app.models.document import Document


ALGORITHM = "HS256"
TOKEN_EXPIRE_DAYS = 7

bearer_scheme = HTTPBearer(auto_error=False)


def create_visitor_token() -> dict:
    """Create a temporary identity for a public demo visitor."""

    secret = settings.JWT_SECRET_KEY

    if not secret:
        raise RuntimeError("JWT_SECRET_KEY is not configured.")

    visitor_id = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=TOKEN_EXPIRE_DAYS
    )

    token = jwt.encode(
        {
            "sub": visitor_id,
            "exp": expires_at,
            "iat": datetime.now(timezone.utc),
        },
        secret,
        algorithm=ALGORITHM,
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    }


def get_current_visitor(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
) -> str:
    """Validate the visitor token and return its visitor ID."""

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Visitor session required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat"]},
        )

        visitor_id = payload.get("sub")

        # Only UUID-shaped visitor IDs are accepted.
        visitor_id = str(uuid.UUID(visitor_id))

        return visitor_id

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired visitor session.",
            headers={"WWW-Authenticate": "Bearer"},
        )

def get_owned_document(
    db: Session,
    document_id: str,
    visitor_id: str,
) -> Document:
    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.owner_id == visitor_id,
        )
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    return document
