import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.db.database import engine
from app.db.models import AlertRow, DeviceRow
from app.device_ids import format_device_id, parse_device_id

DEMO_PREFIX = "DEMO | Iteration 7 |"
DEMO_ALERTS = (
    ("RTR-202", f"{DEMO_PREFIX} Branch-Router-02 repeated alert 1"),
    ("RTR-202", f"{DEMO_PREFIX} Branch-Router-02 repeated alert 2"),
    ("RTR-205", f"{DEMO_PREFIX} Lab-Router-05 simulated alert"),
    ("RTR-208", f"{DEMO_PREFIX} Branch-Switch-03 simulated alert"),
)


def seed_demo_alerts() -> tuple[list[tuple[int, str]], int]:
    seeded: list[tuple[int, str]] = []
    skipped = 0
    with Session(engine) as session:
        devices = set(session.scalars(select(DeviceRow.device_id)))
        targets = {parse_device_id(device_id) for device_id, _ in DEMO_ALERTS}
        missing = targets - devices
        if missing:
            missing_ids = ", ".join(sorted(format_device_id(device_id) for device_id in missing))
            raise RuntimeError(f"Cannot seed demo alerts; missing devices: {missing_ids}")

        existing_messages = set(
            session.scalars(
                select(AlertRow.message).where(AlertRow.message.like(f"{DEMO_PREFIX}%"))
            )
        )
        now = datetime.now(timezone.utc)
        for index, (device_id, message) in enumerate(DEMO_ALERTS):
            if message in existing_messages:
                skipped += 1
                continue
            alert = AlertRow(
                device_id=parse_device_id(device_id),
                message=message,
                timestamp=now - timedelta(minutes=len(DEMO_ALERTS) - index),
            )
            session.add(alert)
            session.flush()
            seeded.append((alert.id, device_id))
            existing_messages.add(message)
        session.commit()
    return seeded, skipped


def clean_demo_alerts() -> int:
    with Session(engine) as session:
        deleted = session.execute(
            delete(AlertRow).where(AlertRow.message.like(f"{DEMO_PREFIX}%"))
        ).rowcount
        session.commit()
    return deleted or 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed or remove only the marked Iteration 7 demo alerts."
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Delete only alerts whose messages start with the Iteration 7 demo marker.",
    )
    args = parser.parse_args()

    if args.cleanup:
        print(f"Removed {clean_demo_alerts()} Iteration 7 demo alerts.")
        return

    seeded, skipped = seed_demo_alerts()
    for alert_id, device_id in seeded:
        print(f"Inserted alert {alert_id} for {device_id}.")
    print(f"Seeded {len(seeded)} alerts; skipped {skipped} existing demo alerts.")


if __name__ == "__main__":
    main()
