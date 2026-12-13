from typing import Literal, Union

from pydantic import BaseModel

from app.models.invoice import Invoice
from app.models.receipts import Receipt


class ExtractionResponse(BaseModel):
    document_id: str

    document_type: Literal["invoice", "receipt"]

    extracted_data: Union[Invoice, Receipt]