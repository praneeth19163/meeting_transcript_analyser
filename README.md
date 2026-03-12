# Meeting Intelligence Tool

This project provides:

- `api.py`: a FastAPI backend for transcript extraction and analysis
- `app.py`: a Streamlit UI for text input, file upload, preview, and result display
- `services.py`: shared business logic for file parsing, limits, prompting, and validation
- `prompts.py`: prompt templates for grounded generation and validation

## Features

- Accepts transcript input as pasted text or uploaded `.pdf`, `.docx`, or `.txt`
- Extracts uploaded document text and loads it into the UI text area
- Enforces:
  - max file upload size: `5 MB`
  - max transcript length: `10,000 words`
- Uses a grounded prompt with strict output constraints
- Uses a second validation prompt to check structure and grounding
- Returns JSON in the required shape
- Shows summary, action items, risks, and key decisions only when the transcript is classified as a meeting
- Shows clear UI errors for empty input, unsupported files, unreadable files, over-limit files, and over-limit transcript text

## Required JSON output

If the input is a meeting transcript:

```json
{
  "meeting_transcript": "yes",
  "summary": "string",
  "action_items": ["item 1", "item 2"],
  "risks": ["risk 1"],
  "key_decision": ["decision 1"]
}
```

If the input is not a meeting transcript:

```json
{
  "meeting_transcript": "no",
  "summary": "NONE",
  "action_items": "NONE",
  "risks": "NONE",
  "key_decision": "NONE"
}
```

If a meeting transcript is missing a section, the tool returns:

```json
["None identified in the provided meeting transcript context."]
```

for that section.

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Update `.env`:

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-4o-mini
API_BASE_URL=http://127.0.0.1:8000
MAX_FILE_SIZE_MB=5
MAX_TRANSCRIPT_WORDS=10000
```

## Run the backend

```bash
uvicorn api:app --reload
```

API endpoints:

- `GET /health`
- `POST /extract-text`
- `POST /analyze`
- `POST /analyze-upload`

## Project structure

```text
meeting_transcript_analyser/
├── api.py
├── app.py
├── prompts.py
├── services.py
├── requirements.txt
├── .env
└── README.md
```

## Run the Streamlit UI

```bash
streamlit run app.py
```

## Notes

- The requested model name in your prompt appears to be `gpt-40-mini`. This project uses `gpt-4o-mini`, which is the valid OpenAI model name expected here.
- The analysis uses no chunking.
- The prompts implement:
  - prompt constraints
  - grounding from the provided transcript only
  - validation prompt as a second model call
