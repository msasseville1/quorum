#!/usr/bin/env python3
"""Create an admin user for ScholarFeed."""
import asyncio
import sys
import os

# Add parent dir to path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from getpass import getpass
from sqlalchemy import select
from app.db import async_session
from app.models.user import User
from app.services.auth import hash_password


async def create_admin():
    email = input("Email: ").strip()
    display_name = input("Display name: ").strip()
    password = getpass("Password: ")
    password_confirm = getpass("Confirm password: ")

    if password != password_confirm:
        print("Passwords do not match!")
        sys.exit(1)

    if len(password) < 8:
        print("Password must be at least 8 characters!")
        sys.exit(1)

    async with async_session() as db:
        # Check if user exists
        result = await db.execute(select(User).where(User.email == email))
        existing = result.scalar_one_or_none()

        if existing:
            # Promote existing user to admin
            existing.is_admin = True
            if not existing.password_hash:
                existing.password_hash = hash_password(password)
            await db.commit()
            print(f"User {email} promoted to admin!")
        else:
            # Create new admin user
            user = User(
                email=email,
                display_name=display_name,
                password_hash=hash_password(password),
                is_admin=True,
            )
            db.add(user)
            await db.commit()
            print(f"Admin user {email} created!")


if __name__ == "__main__":
    asyncio.run(create_admin())
