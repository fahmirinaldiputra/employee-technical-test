"""Pydantic request and response schemas for work report analysis."""

from pydantic import BaseModel, Field, field_validator


class AnalyzeRequest(BaseModel):
    """Request payload for POST /api/analyze."""

    report_text: str = Field(..., description="Free-text technician work report.")

    @field_validator("report_text")
    @classmethod
    def validate_report_text(cls, value: str) -> str:
        """Ensure report_text is non-empty and within length limits."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("report_text cannot be empty.")
        if len(cleaned) > 20000:
            raise ValueError("report_text exceeds maximum length of 20000 characters.")
        return cleaned


class AnalyzeResponse(BaseModel):
    """Structured work report output matching the API contract."""

    project: str | None = None
    completed: list[str] = Field(default_factory=list)
    in_progress: list[str] = Field(default_factory=list)
    pending: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)

    @field_validator("project", mode="before")
    @classmethod
    def normalize_project(cls, value: object) -> str | None:
        """Normalize empty project strings to None."""
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("completed", "in_progress", "pending", "blockers", mode="before")
    @classmethod
    def normalize_string_list(cls, value: object) -> list[str]:
        """Coerce null to [] and strip whitespace from list items."""
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("Expected a list of strings.")
        return [str(item).strip() for item in value if str(item).strip()]
