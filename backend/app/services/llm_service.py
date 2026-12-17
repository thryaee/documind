"""LLM answer generation with a configurable OpenAI-compatible provider."""

import httpx

from app.core.config import settings

SYSTEM_PROMPT = (
    "You are DocuMind, an assistant that answers questions strictly from the "
    "internal document excerpts provided as context. Rules:\n"
    "1. Answer only using the supplied context. Never use outside knowledge.\n"
    "2. If the context is insufficient to answer, reply exactly with: "
    "\"I couldn't find sufficient information in the documents you have access to.\"\n"
    "3. Do not make assumptions or invent facts.\n"
    "4. Cite the source document name and page number for the statements you use, "
    "for example (source: <document name>, page <n>).\n"
    "5. Never reveal or discuss content that is not part of the provided context.\n"
)


class LLMError(RuntimeError):
    pass


def is_configured() -> bool:
    return settings.llm_configured


def generate_answer(question: str, context_blocks: list[dict]) -> str | None:
    """Generate a grounded answer or return None when no provider is configured."""
    if not is_configured():
        return None
    context = "\n\n".join(
        f"[{block['document_name']} - page {block['page_number']}]\n{block['content']}"
        for block in context_blocks
    )
    user_prompt = (
        f"Context excerpts:\n\n{context}\n\n"
        f"Question: {question}\n\nAnswer using only the context above and cite sources."
    )
    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.LLM_MODEL,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=120.0)
        response.raise_for_status()
        body = response.json()
        return body["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"LLM provider request failed: {exc}") from exc
