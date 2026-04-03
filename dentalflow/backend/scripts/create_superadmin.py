#!/usr/bin/env python3
"""
Create or reset the platform superadmin user (tenant_id=NULL).
Run from backend dir:  uv run python scripts/create_superadmin.py

Env:
  SUPERADMIN_EMAIL   default admin@admin.com
  SUPERADMIN_PASSWORD default admin  (change in production!)
"""
from __future__ import annotations

import asyncio
import os
import sys

# Allow imports from backend package
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def main() -> None:
    from sqlalchemy import select

    from app.core.database import async_session_factory
    from app.core.security import get_password_hash
    from app.models.enums import UserRole
    from app.models.user import User

    email = (os.environ.get("SUPERADMIN_EMAIL") or "admin@admin.com").lower().strip()
    password = os.environ.get("SUPERADMIN_PASSWORD") or "admin"
    if len(password) < 4:
        print("SUPERADMIN_PASSWORD must be at least 4 characters.", file=sys.stderr)
        sys.exit(1)
    if len(password) < 12:
        print(
            "Warning: use a strong password (12+ chars) for production superadmin.",
            file=sys.stderr,
        )

    async with async_session_factory() as db:
        r = await db.execute(select(User).where(User.email == email))
        user = r.scalar_one_or_none()
        ph = get_password_hash(password)
        if user:
            user.password_hash = ph
            user.role = UserRole.SUPERADMIN
            user.tenant_id = None
            user.branch_id = None
            user.is_active = True
            user.ban_reason = None
            user.ban_until = None
            print(f"Updated existing user: {email} (role=superadmin, tenant_id=NULL)")
        else:
            user = User(
                tenant_id=None,
                email=email,
                password_hash=ph,
                role=UserRole.SUPERADMIN,
                branch_id=None,
                is_active=True,
            )
            db.add(user)
            print(f"Created superadmin: {email}")
        await db.commit()


if __name__ == "__main__":
    asyncio.run(main())
