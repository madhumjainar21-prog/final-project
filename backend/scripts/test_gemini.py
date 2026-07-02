"""Live Gemini connectivity + API-key validity check.

Run from backend/:  python -m scripts.test_gemini
Imports `app` first so truststore is injected (corporate TLS). Makes one tiny
call to Gemini via langchain-google-genai.
"""
from __future__ import annotations

import app  # noqa: F401  (triggers truststore.inject_into_ssl)
from app.config import settings


def main() -> None:
    if not settings.gemini_api_key:
        print("[FAIL] GEMINI_API_KEY is empty")
        raise SystemExit(1)
    print(f"Model: {settings.gemini_model}  Key prefix: {settings.gemini_api_key[:6]}...")
    from langchain_google_genai import ChatGoogleGenerativeAI

    llm = ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=0,
    )
    resp = llm.invoke("Reply with exactly the two characters: OK")
    print(f"[PASS] Gemini responded: {resp.content!r}")
    print("GEMINI_OK")


if __name__ == "__main__":
    main()
