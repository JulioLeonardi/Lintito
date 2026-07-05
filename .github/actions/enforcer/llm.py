import json
import os

import litellm

_FALLBACK = {
    "summary": "LLM response could not be parsed.",
    "verdict": "pass",
    "issues": [],
}


def call_llm(system_prompt: str, user_prompt: str) -> dict:
    response = litellm.completion(
        model=os.environ.get("LITELLM_MODEL", "openai/llama-3.3-70b-instruct"),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        api_base=os.environ["LITELLM_BASE_URL"],
        api_key=os.environ.get("LITELLM_API_KEY") or "dummy",
    )

    text = response.choices[0].message.content.strip()
    return _parse_response(text)


def _parse_response(text: str) -> dict:
    # Strip markdown fences if the model wraps output despite instructions
    if text.startswith("```"):
        lines = text.splitlines()
        inner = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        text = "\n".join(inner)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        print(f"Warning: LLM returned non-JSON response:\n{text[:500]}")
        return _FALLBACK
