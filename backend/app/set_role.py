"""Change a user's role. Registration only makes customers, so the owner runs this by hand:

python -m app.set_role ravi@example.com agent
"""

import argparse

from sqlalchemy import select

from app.db import SessionLocal
from app.models import User


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("role", choices=["customer", "agent", "admin"])
    args = parser.parse_args()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
        if user is None:
            raise SystemExit("No user with that email")
        user.role = args.role
        db.commit()
    print("Role changed")


if __name__ == "__main__":
    main()
