from pydantic import BaseModel, Field
from typing import Optional
from decimal import Decimal
from datetime import date
from app.models.common import Vendor, LineItem, ExtractionMetadata

class Invoice(BaseModel):

    vendor : Vendor
    invoice_number : Optional[str] 
    invoice_date : Optional[date]
    currency : str = Field(
        min_length=2,
        max_length=6
    )
    due_date : Optional[date]
    subtotal: Optional[Decimal] = None
    total : Decimal
    discount : Optional[Decimal] = None
    tax : Optional[Decimal] = None
    line_items: list[LineItem] = Field(
        default_factory=list
    )

    extraction_metadata: ExtractionMetadata = Field(
        default_factory=lambda: ExtractionMetadata()
    )
