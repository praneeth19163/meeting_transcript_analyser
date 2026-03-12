import os

import requests
import streamlit as st
from dotenv import load_dotenv

from services import (
    DEFAULT_MODEL,
    MAX_FILE_SIZE_MB,
    MAX_TRANSCRIPT_WORDS,
    TranscriptFormatError,
    TranscriptLimitError,
    extract_text_from_upload,
    validate_transcript_text,
    word_count,
)

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Meeting Intelligence Tool", page_icon="M", layout="wide")


def render_list(title: str, values: list[str] | str) -> None:
    st.subheader(title)
    if isinstance(values, list):
        for item in values:
            st.markdown(f"- {item}")
    else:
        st.write(values)


def main() -> None:
    st.title("Meeting Intelligence Tool")
    st.caption(
        f"Max file upload: {MAX_FILE_SIZE_MB} MB | Max transcript length: {MAX_TRANSCRIPT_WORDS} words"
    )

    if "transcript_text" not in st.session_state:
        st.session_state.transcript_text = ""
    if "source_type" not in st.session_state:
        st.session_state.source_type = "text"
    if "document_loaded" not in st.session_state:
        st.session_state.document_loaded = False

    uploaded_file = st.file_uploader(
        "Upload a transcript file",
        type=["pdf", "docx", "txt"],
        help="Uploading a file extracts its text into the transcript box.",
    )

    if uploaded_file is not None:
        try:
            file_bytes = uploaded_file.getvalue()
            extraction = extract_text_from_upload(uploaded_file.name, file_bytes)
            validate_transcript_text(extraction.text, "document")
            st.session_state.transcript_text = extraction.text
            st.session_state.source_type = "document"
            st.session_state.document_loaded = True
            st.success("Uploaded document text extracted successfully.")
        except (TranscriptLimitError, TranscriptFormatError) as exc:
            st.session_state.source_type = "document"
            st.session_state.document_loaded = False
            st.session_state.transcript_text = ""
            st.error(str(exc))

    transcript_text = st.text_area(
        "Meeting transcript",
        key="transcript_text",
        height=320,
        placeholder="Paste meeting transcript text here or upload a .pdf, .docx, or .txt file.",
    )

    current_words = word_count(transcript_text)
    st.write(f"Word count: {current_words}")

    if st.button("Analyze Transcript", type="primary", use_container_width=True):
        source_type = st.session_state.get("source_type", "text")
        if not st.session_state.get("document_loaded", False):
            source_type = "text"

        try:
            validate_transcript_text(transcript_text, source_type)
        except (TranscriptLimitError, TranscriptFormatError) as exc:
            st.error(str(exc))
            return

        with st.spinner("Analyzing transcript..."):
            try:
                response = requests.post(
                    f"{API_BASE_URL}/analyze",
                    json={
                        "transcript": transcript_text,
                        "source_type": source_type,
                        "model": DEFAULT_MODEL,
                    },
                    timeout=120,
                )
                payload = response.json()
            except requests.RequestException as exc:
                st.error(f"Unable to reach the API: {exc}")
                return
            except ValueError:
                st.error("The API returned a non-JSON response.")
                return

        if response.status_code != 200:
            st.error(payload.get("detail", "Analysis failed."))
            return

        st.subheader("Structured Output")
        st.json(payload)

        if payload.get("meeting_transcript") == "yes":
            st.success("Meeting transcript detected.")
            st.subheader("Summary")
            st.write(payload.get("summary", "None"))
            render_list("Action Items", payload.get("action_items", ["None identified in the provided meeting transcript context."]))
            render_list("Risks", payload.get("risks", ["None identified in the provided meeting transcript context."]))
            render_list("Key Decision", payload.get("key_decision", ["None identified in the provided meeting transcript context."]))
        else:
            if source_type == "document":
                st.warning("The uploaded document is not related to a meeting transcript.")
            else:
                st.warning("The provided text is not a meeting transcript.")


if __name__ == "__main__":
    main()
