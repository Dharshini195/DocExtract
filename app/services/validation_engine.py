from decimal import Decimal
from typing import Union

import pycountry

from app.models.invoice import Invoice
from app.models.receipts import Receipt
from app.models.common import LineItem
from app.models.validation import (
    ValidationIssue,
    ValidationResult,
    ValidationSeverity,
)


Document = Union[Invoice, Receipt]

TOLERANCE = Decimal("0.02")


def validate_document(document: Document) -> ValidationResult:
    """
    Perform deterministic business-rule validation
    on an extracted invoice or receipt.
    """

    issues: list[ValidationIssue] = []

    def add_issue(
        field: str,
        code: str,
        message: str,
        severity: ValidationSeverity,
        expected=None,
        actual=None,
    ):
        issues.append(
            ValidationIssue(
                field=field,
                code=code,
                message=message,
                severity=severity,
                expected_value=str(expected) if expected is not None else None,
                actual_value=str(actual) if actual is not None else None,
            )
        )

    # --------------------------------------------------
    # 1. Vendor validation
    # --------------------------------------------------

    if not document.vendor.name.strip():
        add_issue(
            field="vendor.name",
            code="MISSING_VENDOR_NAME",
            message="Vendor name is missing.",
            severity=ValidationSeverity.WARNING,
        )

    # --------------------------------------------------
    # 2. Document-specific missing field checks
    # --------------------------------------------------

    if isinstance(document, Invoice):

        if not document.invoice_number:
            add_issue(
                field="invoice_number",
                code="MISSING_INVOICE_NUMBER",
                message="Invoice number is missing.",
                severity=ValidationSeverity.WARNING,
            )

        if not document.invoice_date:
            add_issue(
                field="invoice_date",
                code="MISSING_INVOICE_DATE",
                message="Invoice date is missing.",
                severity=ValidationSeverity.WARNING,
            )

        if (
            document.invoice_date
            and document.due_date
            and document.due_date < document.invoice_date
        ):
            add_issue(
                field="due_date",
                code="INVALID_DUE_DATE",
                message="Due date cannot be earlier than invoice date.",
                severity=ValidationSeverity.ERROR,
                expected=document.invoice_date,
                actual=document.due_date,
            )

    elif isinstance(document, Receipt):

        if not document.receipt_number:
            add_issue(
                field="receipt_number",
                code="MISSING_RECEIPT_NUMBER",
                message="Receipt number is missing.",
                severity=ValidationSeverity.WARNING,
            )

        if not document.transaction_date:
            add_issue(
                field="transaction_date",
                code="MISSING_TRANSACTION_DATE",
                message="Transaction date is missing.",
                severity=ValidationSeverity.WARNING,
            )

        if (
            document.amount_paid is not None
            and document.amount_paid < document.total
        ):
            add_issue(
                field="amount_paid",
                code="INSUFFICIENT_PAYMENT",
                message="Amount paid is less than the receipt total.",
                severity=ValidationSeverity.ERROR,
                expected=document.total,
                actual=document.amount_paid,
            )

        if (
            document.amount_paid is not None
            and document.change is not None
            and abs(
                document.amount_paid - document.total - document.change
            ) > TOLERANCE
        ):
            add_issue(
                field="change",
                code="CHANGE_MISMATCH",
                message="Amount paid minus total does not match change.",
                severity=ValidationSeverity.ERROR,
                expected=document.amount_paid - document.total,
                actual=document.change,
            )

    # --------------------------------------------------
    # 3. Currency validation
    # --------------------------------------------------

    currency = document.currency.upper()

    if not pycountry.currencies.get(alpha_3=currency):
        add_issue(
            field="currency",
            code="INVALID_CURRENCY",
            message=f"'{currency}' is not a recognized ISO 4217 currency code.",
            severity=ValidationSeverity.ERROR,
            actual=currency,
        )

    # --------------------------------------------------
    # 4. Negative financial values
    # --------------------------------------------------

    financial_fields = [
        "subtotal",
        "tax",
        "total",
    ]

    if isinstance(document, Invoice):
        financial_fields.append("discount")

    for field in financial_fields:

        value = getattr(document, field)

        if value is not None and value < 0:
            add_issue(
                field=field,
                code="NEGATIVE_AMOUNT",
                message=f"{field} cannot be negative.",
                severity=ValidationSeverity.ERROR,
                expected=">= 0",
                actual=value,
            )

    # --------------------------------------------------
    # 5. Total calculation
    # --------------------------------------------------

    if document.subtotal is not None and document.tax is not None:

        discount = (
            document.discount
            if isinstance(document, Invoice) and document.discount is not None
            else Decimal("0")
        )

        calculated_total = (
            document.subtotal + document.tax - discount
        )

        if abs(calculated_total - document.total) > TOLERANCE:
            add_issue(
                field="total",
                code="TOTAL_MISMATCH",
                message="Total does not match subtotal + tax - discount.",
                severity=ValidationSeverity.ERROR,
                expected=calculated_total,
                actual=document.total,
            )

    # --------------------------------------------------
    # 6. Line item validation
    # --------------------------------------------------

    for index, item in enumerate(document.line_items):

        if item.amount < 0:
            add_issue(
                field=f"line_items[{index}].amount",
                code="NEGATIVE_LINE_ITEM",
                message="Line item amount cannot be negative.",
                severity=ValidationSeverity.ERROR,
                expected=">= 0",
                actual=item.amount,
            )

        if item.quantity is not None and item.quantity < 0:
            add_issue(
                field=f"line_items[{index}].quantity",
                code="NEGATIVE_QUANTITY",
                message="Line item quantity cannot be negative.",
                severity=ValidationSeverity.ERROR,
                expected=">= 0",
                actual=item.quantity,
            )

        if item.unit_price is not None and item.unit_price < 0:
            add_issue(
                field=f"line_items[{index}].unit_price",
                code="NEGATIVE_UNIT_PRICE",
                message="Unit price cannot be negative.",
                severity=ValidationSeverity.ERROR,
                expected=">= 0",
                actual=item.unit_price,
            )

        if (
            item.quantity is not None
            and item.unit_price is not None
        ):

            calculated_amount = item.quantity * item.unit_price

            if abs(calculated_amount - item.amount) > TOLERANCE:
                add_issue(
                    field=f"line_items[{index}].amount",
                    code="LINE_ITEM_MISMATCH",
                    message="Quantity multiplied by unit price does not match line item amount.",
                    severity=ValidationSeverity.ERROR,
                    expected=calculated_amount,
                    actual=item.amount,
                )

    # --------------------------------------------------
    # 7. Line item subtotal consistency
    # --------------------------------------------------

    if document.line_items and document.subtotal is not None:

        calculated_subtotal = sum(
            (item.amount for item in document.line_items),
            Decimal("0"),
        )

        if abs(calculated_subtotal - document.subtotal) > TOLERANCE:
            add_issue(
                field="subtotal",
                code="SUBTOTAL_MISMATCH",
                message="Sum of line item amounts does not match subtotal.",
                severity=ValidationSeverity.ERROR,
                expected=calculated_subtotal,
                actual=document.subtotal,
            )

    # --------------------------------------------------
    # 8. Generate validation result
    # --------------------------------------------------

    return ValidationResult.from_issues(issues)