import json
from typing import Any, Dict, List, Literal


def build_generation_messages(
    transcript: str, source_type: Literal["text", "document"]
) -> List[Dict[str, str]]:
    source_label = "uploaded document text" if source_type == "document" else "provided text"
    system_prompt = f"""
You are a meeting intelligence assistant.

You must follow these rules strictly:
1. Use only the {source_label} as grounding context.
2. Do not use external knowledge, assumptions, or speculation.
3. First determine whether the context is actually a meeting transcript or meeting notes.
4. Return valid JSON only. No markdown, no commentary.
5. Use exactly these keys:
   meeting_transcript, summary, action_items, risks, key_decision
6. meeting_transcript must be either "yes" or "no".
7. If meeting_transcript is "yes":
   - summary must be a concise grounded summary.
   - action_items, risks, and key_decision must each be arrays of strings.
   - If any section is not present in the context, return ["None identified in the provided meeting transcript context."] for that section.
8. If meeting_transcript is "no":
   - summary must be "NONE"
   - action_items must be "NONE"
   - risks must be "NONE"
   - key_decision must be "NONE"
9. Do not invent owners, deadlines, risks, or decisions.
10. Keep the summary under 180 words.
""".strip()

    user_prompt = f"""
Analyze the following grounded context and return JSON only.

Grounded context:
\"\"\"
{transcript}
\"\"\"
""".strip()

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_validation_messages(
    transcript: str,
    source_type: Literal["text", "document"],
    candidate_output: Dict[str, Any],
) -> List[Dict[str, str]]:
    source_label = "uploaded document text" if source_type == "document" else "provided text"
    system_prompt = f"""
You are a validation assistant for meeting transcript analysis.

Validate the candidate JSON against the grounded {source_label}.

Rules:
1. Check that the output is fully supported by the grounded context.
2. Check that the output uses exactly these keys:
   meeting_transcript, summary, action_items, risks, key_decision
3. meeting_transcript must be "yes" or "no".
4. If meeting_transcript is "yes", action_items, risks, and key_decision must be arrays.
5. If meeting_transcript is "no", summary, action_items, risks, and key_decision must all be "NONE".
6. Do not accept hallucinated details.
7. Return valid JSON only with keys:
   valid, reason, corrected_output
8. If the candidate is already valid, corrected_output should repeat the valid structured output.
9. If the candidate is invalid but fixable from context, corrected_output must contain the corrected structured output.
10. If the candidate is invalid and not fixable, set corrected_output to null.
""".strip()

    user_prompt = f"""
Grounded context:
\"\"\"
{transcript}
\"\"\"

Candidate output:
{json.dumps(candidate_output, ensure_ascii=True)}
""".strip()

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
