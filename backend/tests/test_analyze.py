"""Unit tests for the Work Report Analyzer API and LLM client."""

from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import Settings
from llm import (
    LLMResponseFormatError,
    LLMTimeoutOrConnectionError,
    LLMUpstreamError,
    call_llm,
)
from main import app
from schemas import AnalyzeResponse

client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_success() -> None:
    expected = AnalyzeResponse(
        project="CIT-30",
        completed=["Instalasi access point"],
        in_progress=["Konfigurasi VLAN"],
        pending=["Pengujian koneksi jaringan", "Dokumentasi pekerjaan"],
        blockers=["Akses ke switch utama belum diberikan"],
    )

    with patch("main.call_llm", new=AsyncMock(return_value=expected)):
        response = client.post(
            "/api/analyze",
            json={"report_text": "Project: CIT-30. Instalasi access point selesai."},
        )

    assert response.status_code == 200
    assert response.json() == expected.model_dump()


def test_analyze_empty_or_invalid_input_returns_400() -> None:
    resp_empty = client.post("/api/analyze", json={"report_text": "   "})
    assert resp_empty.status_code == 400

    resp_missing = client.post("/api/analyze", json={})
    assert resp_missing.status_code == 400


def test_analyze_llm_timeout_returns_503() -> None:
    with patch(
        "main.call_llm",
        new=AsyncMock(side_effect=LLMTimeoutOrConnectionError("Timed out")),
    ):
        response = client.post("/api/analyze", json={"report_text": "Laporan valid"})

    assert response.status_code == 503
    assert "Timed out" in response.json()["detail"]


def test_analyze_llm_bad_json_returns_502() -> None:
    with patch(
        "main.call_llm",
        new=AsyncMock(side_effect=LLMResponseFormatError("Invalid JSON")),
    ):
        response = client.post("/api/analyze", json={"report_text": "Laporan valid"})

    assert response.status_code == 502
    assert "Invalid JSON" in response.json()["detail"]


def test_analyze_llm_upstream_error_returns_502() -> None:
    with patch(
        "main.call_llm",
        new=AsyncMock(side_effect=LLMUpstreamError("Upstream 500")),
    ):
        response = client.post("/api/analyze", json={"report_text": "Laporan valid"})

    assert response.status_code == 502
    assert "Upstream 500" in response.json()["detail"]


def test_call_llm_parses_markdown_fenced_json() -> None:
    import asyncio

    mock_response = httpx.Response(
        status_code=200,
        json={
            "choices": [
                {
                    "message": {
                        "content": '```json\n{"project": "CIT-30", "completed": ["Task A"], "in_progress": [], "pending": [], "blockers": []}\n```'
                    }
                }
            ]
        },
    )
    settings = Settings(llm_api_key="test-key", llm_mock_mode=False)

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_response)):
        result = asyncio.run(call_llm("Laporan", settings=settings))

    assert result.project == "CIT-30"
    assert result.completed == ["Task A"]


def test_call_llm_mock_mode() -> None:
    import asyncio

    settings = Settings(llm_api_key="", llm_mock_mode=True)
    report = (
        "Project: CIT-30\n"
        "Teknisi telah menyelesaikan instalasi access point.\n"
        "Konfigurasi VLAN masih dalam proses.\n"
        "Pengujian koneksi belum dilakukan karena menunggu akses switch."
    )
    result = asyncio.run(call_llm(report, settings=settings))

    assert result.project == "CIT-30"
    assert len(result.completed) == 1
    assert len(result.in_progress) == 1
    assert len(result.pending) == 1
    assert len(result.blockers) == 1


def test_analyze_pdf_rejects_non_pdf_file() -> None:
    response = client.post(
        "/api/analyze-pdf",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 400
    assert "Only PDF files" in response.json()["detail"]


def test_analyze_pdf_rejects_corrupt_pdf() -> None:
    response = client.post(
        "/api/analyze-pdf",
        files={"file": ("broken.pdf", b"not-a-valid-pdf", "application/pdf")},
    )
    assert response.status_code == 400


def test_analyze_pdf_success() -> None:
    expected = AnalyzeResponse(
        project="CIT-30",
        completed=["Instalasi access point"],
        in_progress=[],
        pending=[],
        blockers=[],
    )

    with (
        patch("main.extract_text_from_pdf", return_value="Project: CIT-30. Instalasi access point selesai."),
        patch("main.call_llm", new=AsyncMock(return_value=expected)),
    ):
        response = client.post(
            "/api/analyze-pdf",
            files={"file": ("report.pdf", b"%PDF-1.4 mock", "application/pdf")},
        )

    assert response.status_code == 200
    assert response.json() == expected.model_dump()
