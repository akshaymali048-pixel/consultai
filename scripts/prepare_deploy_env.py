"""One-time prep: production flags in root .env for Docker deploy."""
from __future__ import annotations

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"

text = ENV.read_text(encoding="utf-8")
jwt = secrets.token_hex(32)
updates = [
    ("ENVIRONMENT=local", "ENVIRONMENT=production"),
    (
        "JWT_SECRET_KEY=change-me-in-production-use-openssl-rand-hex-32",
        f"JWT_SECRET_KEY={jwt}",
    ),
    (
        'CORS_ORIGINS=["http://localhost:3000","http://localhost:3002"]',
        'CORS_ORIGINS=["http://localhost:3002"]',
    ),
    ("GRAPH_VERSION=v2-phase2-discovery", "GRAPH_VERSION=v2-phase2-implementation"),
]
for old, new in updates:
    if old in text:
        text = text.replace(old, new, 1)
ENV.write_text(text, encoding="utf-8")
print("Prepared .env for production Docker deploy (JWT rotated).")
