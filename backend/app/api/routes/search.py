from decimal import Decimal

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Date, Numeric, case, cast, or_
from sqlalchemy.orm import Session

from app.core.security import get_current_visitor
from app.database.session import get_db
from app.models.document import Document
from app.schemas.search import SearchResponse
from app.services.semantic_search import semantic_search

router = APIRouter(
    prefix="/api/v1/search",
    tags=["Document Search"]
)


@router.get("/", response_model=SearchResponse)
def search_documents(
    q: str = Query(..., min_length=2, max_length=200),
    supplier_name: str | None = Query(None, max_length=200),
    invoice_number: str | None = Query(None, max_length=100),
    min_amount: Decimal | None = Query(None, ge=0),
    max_amount: Decimal | None = Query(None, ge=0),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    visitor_id: str = Depends(get_current_visitor)
):
    q = q.strip()

    # Validate the request before touching the database.
    if not q:
        raise HTTPException(
            status_code=422,
            detail="Search query cannot be empty or whitespace."
        )

    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail="start_date cannot be later than end_date."
        )

    if (
        min_amount is not None
        and max_amount is not None
        and min_amount > max_amount
    ):
        raise HTTPException(
            status_code=422,
            detail="min_amount cannot be greater than max_amount."
        )

    pattern = f"%{q}%"

    query = db.query(Document).filter(
        Document.owner_id == visitor_id,
        or_(
            Document.original_filename.ilike(pattern),
            Document.extracted_text.ilike(pattern)
        )
    )

    supplier_name = supplier_name.strip() if supplier_name else None
    invoice_number = invoice_number.strip() if invoice_number else None

    if supplier_name:
        query = query.filter(
            Document.extracted_data["supplier_name"].as_string().ilike(
                f"%{supplier_name}%"
            )
        )

    if invoice_number:
        query = query.filter(
            Document.extracted_data["invoice_number"].as_string().ilike(
                f"%{invoice_number}%"
            )
        )

    total_text = Document.extracted_data["total"].as_string()

    valid_total = total_text.op("~")(
        r"^[+-]?\d+(\.\d+)?$"
    )

    total_amount = case(
        (
            valid_total,
            cast(total_text, Numeric)
        )
    )

    if min_amount is not None:
        query = query.filter(total_amount >= min_amount)

    if max_amount is not None:
        query = query.filter(total_amount <= max_amount)

    # Only YYYY-MM-DD values are cast; other formats become NULL.
    date_text = Document.extracted_data["invoice_date"].as_string()
    invoice_date = case(
        (
            date_text.op("~")(r"^\d{4}-\d{2}-\d{2}$"),
            cast(date_text, Date)
        )
    )

    if start_date:
        query = query.filter(invoice_date >= start_date)

    if end_date:
        query = query.filter(invoice_date <= end_date)

    total = query.count()

    results = (
        query
        .order_by(Document.created_at.desc(), Document.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return {
        "query": q,
        "total": total,
        "page": page,
        "page_size": page_size,
        "results": results
    }


@router.get("/semantic")
def search_documents_semantically(
    q: str = Query(..., min_length=2, max_length=200),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    visitor_id: str = Depends(get_current_visitor)
):
    q = q.strip()

    if not q:
        raise HTTPException(
            status_code=422,
            detail="Search query cannot be empty or whitespace."
        )

    try:
        results = semantic_search(
            db=db,
            query=q,
            limit=limit,
            owner_id=visitor_id
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    return {
        "query": q,
        "total": len(results),
        "results": results
    }