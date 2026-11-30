"""LLM HTTP client, prompt engineering, and defensive response parsing."""

import json
import re
from typing import Any

import httpx
from pydantic import ValidationError

from config import Settings, get_settings
from schemas import AnalyzeResponse

SYSTEM_PROMPT = """You are an operations assistant that extracts structured work status from technician field reports.

Rules:
1. Use ONLY facts explicitly stated in the report. NEVER invent, assume, or extrapolate information.
2. Distinguish partial completion carefully (for example, if 5 units were installed and 4 were configured, list 5 installed and 4 configured as completed, and list the remaining 1 unit under in_progress or pending according to the report).
3. If the project name/code is not mentioned, set "project" to null.
4. If a category has no items in the report, return an empty array [].
5. Return ONLY a single valid JSON object with no markdown fences or extra text, matching this exact schema:
{
  "project": "string or null",
  "completed": ["string"],
  "in_progress": ["string"],
  "pending": ["string"],
  "blockers": ["string"]
}"""

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_PROJECT_LINE_RE = re.compile(r"^\s*project\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)


class LLMConfigurationError(Exception):
    """Raised when LLM credentials are missing or misconfigured."""


class LLMTimeoutOrConnectionError(Exception):
    """Raised when the LLM endpoint times out or cannot be reached."""


class LLMUpstreamError(Exception):
    """Raised when the LLM endpoint returns an unexpected HTTP error."""


class LLMResponseFormatError(Exception):
    """Raised when the LLM output cannot be parsed into the expected schema."""


def _extract_json_object(raw_content: str) -> dict[str, Any]:
    """Strip optional markdown fences and parse a JSON object."""
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMResponseFormatError("LLM returned invalid JSON.") from exc

    if not isinstance(parsed, dict):
        raise LLMResponseFormatError("LLM JSON output must be an object.")
    return parsed


def _mock_analyze(report_text: str) -> AnalyzeResponse:
    """Deterministic local fallback for mock mode without external API calls."""
    project_match = _PROJECT_LINE_RE.search(report_text)
    project = project_match.group(1).strip() if project_match else None

    completed: list[str] = []
    in_progress: list[str] = []
    pending: list[str] = []
    blockers: list[str] = []

    body = _PROJECT_LINE_RE.sub("", report_text)
    sentences = [s.strip() for s in re.split(r"[.\n]+", body) if s.strip()]

    for sentence in sentences:
        lower = sentence.lower()
        if lower.startswith("sow:"):
            continue
        if any(kw in lower for kw in ("karena", "menunggu", "belum diberikan", "kendala", "terhambat")):
            blockers.append(sentence)
        if any(kw in lower for kw in ("sedang", "masih", "dalam proses", "berjalan")):
            in_progress.append(sentence)
        elif "belum" in lower:
            pending.append(sentence)
        elif any(kw in lower for kw in ("selesai", "berhasil", "telah", "sudah")):
            completed.append(sentence)

    return AnalyzeResponse(
        project=project,
        completed=completed,
        in_progress=in_progress,
        pending=pending,
        blockers=blockers,
    )


async def call_llm(report_text: str, settings: Settings | None = None) -> AnalyzeResponse:
    """Send report_text to an OpenAI-compatible LLM and return validated output."""
    cfg = settings or get_settings()

    if cfg.llm_mock_mode:
        return _mock_analyze(report_text)

    if not cfg.llm_api_key.strip():
        raise LLMConfigurationError(
            "LLM_API_KEY is not configured. Set it in backend/.env or enable LLM_MOCK_MODE=true."
        )

    url = f"{cfg.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg.llm_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": cfg.llm_model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": report_text},
        ],
    }

    last_error: Exception | None = None
    max_attempts = 2

    async with httpx.AsyncClient(timeout=cfg.llm_timeout_seconds) as client:
        for attempt in range(max_attempts):
            try:
                response = await client.post(url, headers=headers, json=payload)
            except (httpx.TimeoutException, httpx.RequestError) as exc:
                last_error = exc
                if attempt < max_attempts - 1:
                    continue
                raise LLMTimeoutOrConnectionError(
                    "Failed to reach LLM service or request timed out."
                ) from exc

            if response.status_code in (429, 500, 502, 503, 504):
                last_error = LLMUpstreamError(
                    f"LLM service returned transient status {response.status_code}."
                )
                if attempt < max_attempts - 1:
                    continue
                raise last_error

            if response.status_code >= 400:
                raise LLMUpstreamError(
                    f"LLM service rejected request with status {response.status_code}."
                )

            try:
                body = response.json()
                raw_content = body["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise LLMResponseFormatError(
                    "Unexpected response structure from LLM provider."
                ) from exc

            parsed = _extract_json_object(raw_content)
            try:
                return AnalyzeResponse.model_validate(parsed)
            except ValidationError as exc:
                raise LLMResponseFormatError(
                    "LLM JSON output did not match the expected schema."
                ) from exc

    raise LLMTimeoutOrConnectionError("LLM request failed.") from last_error
