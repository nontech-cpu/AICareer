import argparse
import asyncio

from sqlalchemy import select

from app.db.models import Base, StudentProfile, User
from app.db.session import AsyncSessionLocal, engine


async def bootstrap_admin(email: str, full_name: str) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        email_norm = email.strip().lower()
        user = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
        if user:
            user.role = "ADMIN"
            if full_name:
                user.full_name = full_name
        else:
            user = User(email=email_norm, full_name=full_name, role="ADMIN", preferred_language="en")
            db.add(user)
            await db.flush()
            db.add(StudentProfile(user_id=user.id))
        await db.commit()
        print(f"Admin account ready: {email_norm}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create or promote an Admin user cleanly via CLI.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Platform Admin")
    args = parser.parse_args()
    asyncio.run(bootstrap_admin(args.email, args.name))
