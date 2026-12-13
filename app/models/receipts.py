from datetime import date, time
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

from app.models.common import Vendor, LineItem, ExtractionMetadata


class Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor: Vendor

    receipt_number: Optional[str] = None

    transaction_date: Optional[date] = None
    transaction_time: Optional[time] = None

    currency: str = Field(
        min_length=2,
        max_length=6
    )

    subtotal: Optional[Decimal] = None

    total: Decimal

    payment_method: Optional[str] = None
    amount_paid: Optional[Decimal] = None
    change: Optional[Decimal] = None
    tax : Optional[Decimal] = None

    line_items: list[LineItem] = Field(
        default_factory=list
    )

    extraction_metadata: ExtractionMetadata = Field(
        default_factory=lambda: ExtractionMetadata()
    )