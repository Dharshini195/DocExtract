from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


class ValidationIssue(BaseModel):
    """Represents an individual validation issue."""

    model_config = ConfigDict(extra="forbid")

    field: str
    code: str
    message: str
    severity: ValidationSeverity

    expected_value: Optional[str] = None
    actual_value: Optional[str] = None


class ValidationResult(BaseModel):
    """Represents the overall document validation result."""

    model_config = ConfigDict(extra="forbid")

    is_valid: bool

    status: str = Field(
        description="valid, invalid, or needs_review"
    )

    issues: list[ValidationIssue] = Field(
        default_factory=list
    )

    errors_count: int = 0
    warnings_count: int = 0

    @classmethod
    def from_issues(
        cls,
        issues: list[ValidationIssue]
    ) -> "ValidationResult":

        errors = sum(
            issue.severity == ValidationSeverity.ERROR
            for issue in issues
        )

        warnings = sum(
            issue.severity == ValidationSeverity.WARNING
            for issue in issues
        )

        if errors:
            status = "invalid"
        elif warnings:
            status = "needs_review"
        else:
            status = "valid"

        return cls(
            is_valid=errors == 0,
            status=status,
            issues=issues,
            errors_count=errors,
            warnings_count=warnings
        )