"""Operator-only CLI utility to promote an existing registered user to admin.

Usage (from backend/):
    python -m app.db.promote_admin --email user@example.com
"""

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import dispose_engine, get_engine
from app.models.system import AuditLog
from app.models.user import User


def promote_user_to_admin(db: Session, *, email: str, confirmed: bool) -> User:
    """Promote an existing active user to admin after explicit operator confirmation."""
    if not confirmed:
        raise RuntimeError("Explicit operator confirmation is required to promote an admin.")

    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        raise LookupError(f"No registered user found with email '{normalized_email}'.")
    if not user.is_active:
        raise RuntimeError("Cannot promote an inactive user account.")

    prev_role = user.role
    if prev_role == "admin":
        return user

    user.role = "admin"
    db.add(
        AuditLog(
            actor_id=user.id,
            action="operator.user.promoted_admin",
            resource_type="user",
            resource_id=str(user.id),
            details={"previous_role": prev_role, "new_role": "admin"},
        )
    )
    db.commit()
    db.refresh(user)
    return user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Promote an existing registered TrustLoop user to administrator."
    )
    parser.add_argument("--email", required=True, help="Registered email address to promote")
    args = parser.parse_args(argv)

    normalized = args.email.strip().lower()
    print(f"Target account: {normalized}")
    confirmation = input("Type 'PROMOTE' to confirm granting admin privileges: ").strip()
    if confirmation != "PROMOTE":
        print("Aborted. No changes were made.")
        return 1

    engine = get_engine()
    if engine is None:
        print("Error: DATABASE_URL is not configured in backend/.env.")
        return 1

    try:
        with Session(engine) as db:
            user = promote_user_to_admin(db, email=normalized, confirmed=True)
            print(f"Success: '{user.email}' (id={user.id}) now has role='{user.role}'.")
            return 0
    except (LookupError, RuntimeError) as exc:
        print(f"Error: {exc}")
        return 1
    finally:
        dispose_engine()


if __name__ == "__main__":
    sys.exit(main())
