"""Resume-to-Job Matching Engine — FastAPI backend package."""

# Corporate networks often intercept TLS with a private root CA that Python's
# bundled certifi store doesn't trust, which breaks the embedding-model download
# from huggingface.co and any outbound HTTPS. `truststore` makes Python use the
# OS certificate store (where the corporate CA already lives). This runs on any
# `import app...` (API + scripts). It's a no-op if truststore isn't installed.
try:  # pragma: no cover - environment dependent
    import truststore

    truststore.inject_into_ssl()
except Exception:  # noqa: BLE001
    pass
