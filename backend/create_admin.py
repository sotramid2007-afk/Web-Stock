"""
Production Initial Admin Bootstrap Script (No Sample Inventory Data)

Creates an initial Admin account ONLY if no Admin user currently exists in the database.
Safe to run automatically on container startup when INITIAL_ADMIN_EMAIL and
INITIAL_ADMIN_PASSWORD are provided via environment variables, or manually via CLI.

Usage:
    python create_admin.py --username admin --email owner@yourdomain.com --password StrongPassword123!
"""

import argparse
import os

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.security import hash_password


def ensure_initial_admin(
    username: str | None = None,
    email: str | None = None,
    password: str | None = None,
) -> bool:
    username = (username or os.getenv("INITIAL_ADMIN_USERNAME") or "admin").strip()
    email = (email or os.getenv("INITIAL_ADMIN_EMAIL") or "").strip().lower()
    password = (password or os.getenv("INITIAL_ADMIN_PASSWORD") or "").strip()

    if not email or not password:
        return False

    if len(password) < 8:
        raise ValueError("Initial admin password must be at least 8 characters long.")

    db = SessionLocal()
    try:
        existing_admin = db.execute(
            select(User).where(User.role == "admin").limit(1)
        ).scalar_one_or_none()
        if existing_admin:
            print(f"[VoltStock] Admin account already exists ({existing_admin.email}); skipping bootstrap.")
            return False

        admin = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="admin",
        )
        db.add(admin)
        db.commit()
        print(f"[VoltStock] Created initial Admin account: {email}")
        return True
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create initial VoltStock production Admin user.")
    parser.add_argument("--username", default=None)
    parser.add_argument("--email", default=None)
    parser.add_argument("--password", default=None)
    args = parser.parse_args()
    ensure_initial_admin(args.username, args.email, args.password)
