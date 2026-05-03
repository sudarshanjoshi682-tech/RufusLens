"""
Unified LLM interface — powered by Groq (free tier, no regional restrictions).
Model: llama-3.3-70b-versatile  |  Free: 14,400 requests/day
"""
import os
from groq import Groq

MODEL = "llama-3.3-70b-versatile"
_client: Groq | None = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY is not set. Add it to your .env file.")
        _client = Groq(api_key=api_key)
    return _client


def generate(prompt: str = "", system: str = "", max_tokens: int = 1200,
             messages: list[dict] | None = None) -> str:
    """
    Single entry point for all LLM calls.

    Simple mode:  generate(prompt, system=..., max_tokens=...)
    History mode: generate(messages=[{role, content}, ...], max_tokens=...)
                  — system prompt must be first message in the list if needed.
    """
    client = _get_client()

    if messages is not None:
        msgs = messages
    else:
        msgs = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": prompt})

    response = client.chat.completions.create(
        model=MODEL,
        messages=msgs,
        max_tokens=max_tokens,
        temperature=0.7,
    )
    return response.choices[0].message.content
