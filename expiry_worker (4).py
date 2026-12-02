"""Background worker: run alongside the Flask web process."""
import os
import time
from sqlalchemy import select, update
from app import create_app, db, Hold, Event, utcnow

app = create_app()
INTERVAL = int(os.getenv("EXPIRY_INTERVAL_SECONDS", "5"))

def expire_batch():
    with app.app_context():
        with db.session.begin():
            now = utcnow()
            holds = db.session.execute(select(Hold).where(
                Hold.status == "HELD", Hold.expires_at <= now
            ).limit(500)).scalars().all()
            released = 0
            for hold in holds:
                changed = db.session.execute(update(Hold).where(
                    Hold.id == hold.id, Hold.status == "HELD", Hold.expires_at <= now
                ).values(status="EXPIRED")).rowcount
                if changed == 1:
                    db.session.execute(update(Event).where(Event.id == hold.event_id)
                        .values(available_seats=Event.available_seats + hold.quantity))
                    released += 1
            return released

if __name__ == "__main__":
    print("Expiry worker running.")
    while True:
        try:
            n = expire_batch()
            if n:
                print(f"Released {n} expired hold(s).")
        except Exception as exc:
            print(f"Worker error: {exc}")
        time.sleep(INTERVAL)
