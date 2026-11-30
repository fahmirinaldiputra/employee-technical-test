"""Entry point backend.

Jalankan: uvicorn main:app --reload --port 8000
"""

from fastapi import FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from llm import (
    LLMConfigurationError,
    LLMResponseFormatError,
    LLMTimeoutOrConnectionError,
    LLMUpstreamError,
    call_llm,
)
from pdf_utils import PDFExtractionError, extract_text_from_pdf
from schemas import AnalyzeRequest, AnalyzeResponse

app = FastAPI(title="AI-Powered Work Report Analyzer", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return HTTP 400 for invalid request payloads per API contract."""
    errors = exc.errors()
    message = errors[0].get("msg", "Invalid request payload.") if errors else "Invalid request payload."
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": message},
    )


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Simple health check endpoint."""
    return {"status": "ok"}


async def _run_analysis(report_text: str) -> AnalyzeResponse:
    """Execute LLM analysis and map domain errors to HTTP status codes."""
    try:
        return await call_llm(report_text)
    except (LLMConfigurationError, LLMTimeoutOrConnectionError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (LLMUpstreamError, LLMResponseFormatError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_report(payload: AnalyzeRequest) -> AnalyzeResponse:
    """Analyze a free-text technician work report into structured categories."""
    return await _run_analysis(payload.report_text)


@app.post("/api/analyze-pdf", response_model=AnalyzeResponse)
async def analyze_pdf_report(file: UploadFile = File(...)) -> AnalyzeResponse:
    """Extract text from an uploaded PDF work report and analyze it."""
    filename = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()
    if not filename.endswith(".pdf") and content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files (.pdf) are supported.",
        )

    file_bytes = await file.read()
    try:
        extracted_text = extract_text_from_pdf(file_bytes)
    except PDFExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return await _run_analysis(extracted_text)
