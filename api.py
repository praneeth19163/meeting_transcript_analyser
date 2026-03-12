from typing import Literal, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from services import (
    DEFAULT_MODEL,
    TranscriptFormatError,
    TranscriptLimitError,
    analyze_transcript,
    extract_text_from_upload,
    validate_transcript_text,
)

load_dotenv()

app = FastAPI(
    title="Meeting Intelligence Tool API",
    version="1.0.0",
    description="Analyze meeting transcripts from text or uploaded documents.",
)


class AnalyzeRequest(BaseModel):
    transcript: str
    source_type: Literal["text", "document"] = "text"
    model: str = DEFAULT_MODEL


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.post("/extract-text")
async def extract_text(file: UploadFile = File(...)) -> dict:
    try:
        content = await file.read()
        result = extract_text_from_upload(file.filename or "", content)
        validate_transcript_text(result.text, "document")
        return {
            "filename": result.filename,
            "text": result.text,
        }
    except (TranscriptLimitError, TranscriptFormatError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unable to extract text: {exc}") from exc


@app.post("/analyze")
async def analyze(request: AnalyzeRequest) -> dict:
    try:
        return analyze_transcript(
            transcript=request.transcript,
            source_type=request.source_type,
            model=request.model,
        )
    except (TranscriptLimitError, TranscriptFormatError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc


@app.post("/analyze-upload")
async def analyze_upload(
    file: UploadFile = File(...),
    model: Optional[str] = Form(default=DEFAULT_MODEL),
) -> dict:
    try:
        content = await file.read()
        result = extract_text_from_upload(file.filename or "", content)
        return analyze_transcript(result.text, "document", model or DEFAULT_MODEL)
    except (TranscriptLimitError, TranscriptFormatError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc
