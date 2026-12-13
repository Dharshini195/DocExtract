from pydantic import BaseModel, Field
from decimal import Decimal
from typing import Optional


class Address(BaseModel):
    street : str
    city : str
    country : str
    zip : str

class Vendor(BaseModel):
    name : str
    email : Optional[str] = None
    phone : Optional[str] = None
    address : Optional[Address] = None

class LineItem(BaseModel):

    description: str
    quantity: Optional[Decimal] = None
    unit_price: Optional[Decimal] = None
    amount: Decimal

class ExtractionMetadata(BaseModel):

    confidence: Optional[float] = Field(
        default=None,
        ge=0,
        le=1
    )

    validation_status: str = "pending"
    model_used: Optional[str] = None
