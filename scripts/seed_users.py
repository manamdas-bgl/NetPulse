from datetime import datetime, timezone
from pathlib import Path
import os

from dotenv import load_dotenv
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, engine
from app.db.models import Base, UserRow
from app.security import hash_password


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")
    passwords = {
        "admin": os.getenv("DEMO_ADMIN_PASSWORD", "").strip(),
        "viewer": os.getenv("DEMO_VIEWER_PASSWORD", "").strip(),
    }

    missing = [role for role, password in passwords.items() if not password]
    if missing:
        raise SystemExit(
            "Set DEMO_ADMIN_PASSWORD and DEMO_VIEWER_PASSWORD in the ignored .env file "
            "with locally chosen passwords."
        )
    if any(len(password) < 12 for password in passwords.values()):
        raise SystemExit("Demo passwords must be at least 12 characters long.")

    Base.metadata.create_all(bind=engine)
    inserted = 0
    skipped = 0
    with Session(engine) as session:
        for role in ("admin", "viewer"):
            username = f"netpulse-{role}"
            existing = session.query(UserRow).filter(UserRow.username == username).first()
            if existing is not None:
                skipped += 1
                continue
            session.add(
                UserRow(
                    username=username,
                    hashed_password=hash_password(passwords[role]),
                    role=role,
                    is_active=True,
                    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                )
            )
            inserted += 1
        session.commit()

        active_users = session.query(UserRow).filter(UserRow.is_active.is_(True)).count()
        roles = {
            row.username: row.role
            for row in session.query(UserRow).order_by(UserRow.username).all()
        }

    print(f"Users inserted: {inserted}; skipped existing: {skipped}")
    print(f"Active users: {active_users}")
    print("Roles: " + ", ".join(f"{username}={role}" for username, role in roles.items()))


if __name__ == "__main__":
    main()
