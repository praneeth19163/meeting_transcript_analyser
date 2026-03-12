import json
import os
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Dict, List, Literal, Optional

from docx import Document
from openai import OpenAI
from pydantic import BaseModel, ValidationError
from PyPDF2 import PdfReader
from prompts import build_generation_messages, build_validation_messages


DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "5"))
MAX_TRANSCRIPT_WORDS = int(os.getenv("MAX_TRANSCRIPT_WORDS", "10000"))
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class MeetingAnalysisResponse(BaseModel):
    meeting_transcript: Literal["yes", "no"]
    summary: str
    action_items: List[str] | str
    risks: List[str] | str
    key_decision: List[str] | str


class ValidationResponse(BaseModel):
    valid: bool
    reason: str = ""
    corrected_output: Optional[MeetingAnalysisResponse] = None


@dataclass
class FileExtractionResult:
    text: str
    filename: str
    size_bytes: int


class TranscriptLimitError(ValueError):
    pass


class TranscriptFormatError(ValueError):
    pass


def _get_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not configured.")
    return OpenAI(api_key=api_key)


def get_extension(filename: str) -> str:
    return os.path.splitext(filename or "")[1].lower()


def validate_file(filename: str, size_bytes: int) -> None:
    extension = get_extension(filename)
    if extension not in ALLOWED_EXTENSIONS:
        raise TranscriptFormatError(
            "Unsupported file type. Please upload a .pdf, .docx, or .txt file."
        )
    if size_bytes > MAX_FILE_SIZE_BYTES:
        raise TranscriptLimitError(
            f"The uploaded document exceeded the limit. Max file upload is {MAX_FILE_SIZE_MB} MB."
        )


def extract_text_from_upload(filename: str, content: bytes) -> FileExtractionResult:
    validate_file(filename, len(content))
    extension = get_extension(filename)

    if extension == ".txt":
        text = content.decode("utf-8", errors="ignore")
    elif extension == ".docx":
        document = Document(BytesIO(content))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    elif extension == ".pdf":
        reader = PdfReader(BytesIO(content))
        pages = [(page.extract_text() or "") for page in reader.pages]
        text = "\n".join(pages)
    else:
        raise TranscriptFormatError(
            "Unsupported file type. Please upload a .pdf, .docx, or .txt file."
        )

    cleaned_text = normalize_text(text)
    if not cleaned_text:
        raise TranscriptFormatError(
            "The uploaded document could not be read or does not contain usable text."
        )

    return FileExtractionResult(
        text=cleaned_text,
        filename=filename,
        size_bytes=len(content),
    )


def normalize_text(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").splitlines()).strip()


def word_count(text: str) -> int:
    return len(text.split())


def validate_transcript_text(text: str, source_type: Literal["text", "document"]) -> str:
    cleaned_text = normalize_text(text)
    if not cleaned_text:
        if source_type == "document":
            raise TranscriptFormatError("The uploaded document does not contain any text.")
        raise TranscriptFormatError("Please provide meeting transcript text.")

    if word_count(cleaned_text) > MAX_TRANSCRIPT_WORDS:
        prefix = "The uploaded document" if source_type == "document" else "The provided text"
        raise TranscriptLimitError(
            f"{prefix} exceeded the limit. Max transcript length is {MAX_TRANSCRIPT_WORDS} words."
        )
    return cleaned_text


def _call_llm(messages: List[Dict[str, str]], model: str) -> Dict[str, Any]:
    client = _get_client()
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0,
    )
    content = response.choices[0].message.content or "{}"
    return json.loads(content)


def _coerce_analysis_payload(payload: Dict[str, Any]) -> MeetingAnalysisResponse:
    normalized = dict(payload)
    if "meeting_transcipt" in normalized and "meeting_transcript" not in normalized:
        normalized["meeting_transcript"] = normalized.pop("meeting_transcipt")
    if "key_descision" in normalized and "key_decision" not in normalized:
        normalized["key_decision"] = normalized.pop("key_descision")
    return MeetingAnalysisResponse.model_validate(normalized)


def analyze_transcript(
    transcript: str,
    source_type: Literal["text", "document"],
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    cleaned_text = validate_transcript_text(transcript, source_type)
    generated_payload = _call_llm(build_generation_messages(cleaned_text, source_type), model)

    try:
        candidate = _coerce_analysis_payload(generated_payload)
    except ValidationError as exc:
        raise ValueError(f"Model returned an invalid analysis shape: {exc}") from exc

    validation_payload = _call_llm(
        build_validation_messages(cleaned_text, source_type, candidate.model_dump()),
        model,
    )

    try:
        validation = ValidationResponse.model_validate(validation_payload)
    except ValidationError as exc:
        raise ValueError(f"Model returned an invalid validation shape: {exc}") from exc

    final_response = validation.corrected_output or candidate
    if not validation.valid and validation.corrected_output is None:
        raise ValueError(
            f"Analysis failed validation and could not be corrected. Reason: {validation.reason}"
        )

    return final_response.model_dump()
