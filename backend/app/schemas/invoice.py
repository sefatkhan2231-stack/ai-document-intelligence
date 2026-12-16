
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class LineItem(BaseModel):
    description: Optional[str] = None
    quantity: Optional[Decimal] = None
    unit_price: Optional[Decimal] = None
    amount: Optional[Decimal] = None


class FieldEvidence(BaseModel):
    value: Optional[str] = None
    confidence: float = Field(default=0.0, ge=0, le=1)
    page_number: Optional[int] = None
    source_text: Optional[str] = None


class InvoiceExtraction(BaseModel):
    model_config = ConfigDict(
        extra="forbid"
    )

    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None

    supplier_name: Optional[str] = None
    customer_name: Optional[str] = None

    subtotal: Optional[Decimal] = None
    tax: Optional[Decimal] = None
    total: Optional[Decimal] = None

    currency: Optional[str] = None

    line_items: list[LineItem] = Field(
        default_factory=list
    )

    field_evidence: dict[str, FieldEvidence] = Field(
        default_factory=dict
    )

    extraction_method: str = "rules"
    requires_review: bool = False
    review_reasons: list[str] = Field(
        default_factory=list
    )


class InvoiceCorrection(BaseModel):
    """Fields that a user is allowed to correct manually."""

    model_config = ConfigDict(extra="forbid")

    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    supplier_name: Optional[str] = None
    customer_name: Optional[str] = None

    subtotal: Optional[Decimal] = None
    tax: Optional[Decimal] = None
    total: Optional[Decimal] = None

    currency: Optional[str] = None

    line_items: Optional[list[LineItem]] = None
