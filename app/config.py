import secrets
from pathlib import Path

from dotenv import load_dotenv
import os


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if secret:
        return secret

    secret = secrets.token_urlsafe(48)
    env_path = PROJECT_ROOT / ".env"
    existing = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    lines = [line for line in existing.splitlines() if not line.startswith("JWT_SECRET_KEY=")]
    lines.append(f"JWT_SECRET_KEY={secret}")
    env_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    os.environ["JWT_SECRET_KEY"] = secret
    return secret


JWT_SECRET_KEY = _jwt_secret()
JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_MINUTES = 30
ALLOWED_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
