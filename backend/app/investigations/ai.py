"""Sends one request to the AI. This is the only file that knows about Gemini.

The AI gets no tools, so it can only write text. It cannot open a page, read more
data or change anything.
"""

from typing import Any

import httpx
from langsmith import traceable
from pydantic import BaseModel

from app.config import Settings
from app.connectors.http import ApiClient, SourceError

API = "https://generativelanguage.googleapis.com/v1beta/"
# Thinking counts as output too. This also limits what one call can cost.
MAX_OUTPUT_TOKENS = 16_000


class AiReply(BaseModel):
    text: str
    tokens_in: int
    tokens_out: int


class GeminiClient(ApiClient):
    request_seconds = 60
    total_seconds = 120
    max_tries = 5
    first_wait = 4  # a busy AI needs more time than Jira or GitHub
    # Not 429: asking again at once would only use up more of the free limit.
    temporary_errors = {500, 502, 503, 504}

    def _explain(self, response: httpx.Response) -> str | None:
        code = response.status_code
        if code == 429:
            return (
                "The AI limit is used up. Wait a minute, then try again. If it still "
                "fails, the limit for today is used up."
            )
        if code == 404:
            return "The AI model was not found. Check GEMINI_MODEL in the .env file."
        if code in (400, 401, 403):
            return "Gemini refused the request. Check GEMINI_API_KEY in the .env file."
        return super()._explain(response)


def hide_settings(inputs: dict[str, Any]) -> dict[str, Any]:
    """The settings hold keys and the database password. Never send them to a trace."""
    return {name: value for name, value in inputs.items() if name != "settings"}


# If tracing is on in the .env file, LangSmith gets a recording of each call.
@traceable(run_type="llm", name="Gemini", process_inputs=hide_settings)
def ask_ai(
    instructions: str,
    data: str,
    schema: dict[str, Any],
    settings: Settings,
    max_seconds: float = GeminiClient.total_seconds,
    thinking: str = "MEDIUM",
) -> AiReply:
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        raise SourceError("The Gemini key is missing in the .env file.")
    body = {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": data}]}],
        "generationConfig": {
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
            "thinkingConfig": {"thinkingLevel": thinking},
            # The answer must be JSON in this shape.
            "responseFormat": {
                "text": {"mimeType": "APPLICATION_JSON", "schema": schema}
            },
        },
        "store": False,  # do not keep a copy in the logs of the Google account
    }
    headers = {"x-goog-api-key": key}
    with GeminiClient("Gemini", max_seconds, base_url=API, headers=headers) as api:
        answer = api.post_json(f"models/{settings.gemini_model}:generateContent", body)
    return read_reply(answer)


def read_reply(answer: dict[str, Any]) -> AiReply:
    usage = answer.get("usageMetadata") or {}
    # No candidate means that Gemini blocked the request. The empty text then
    # counts as a wrong answer.
    candidate = (answer.get("candidates") or [{}])[0]
    parts = (candidate.get("content") or {}).get("parts") or []
    return AiReply(
        text="".join(part.get("text", "") for part in parts if not part.get("thought")),
        tokens_in=usage.get("promptTokenCount", 0),
        tokens_out=usage.get("candidatesTokenCount", 0)
        + usage.get("thoughtsTokenCount", 0),
    )
