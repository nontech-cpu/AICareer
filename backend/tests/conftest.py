import os
from pathlib import Path

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Configure isolated test environment before importing app modules
TEST_DIR = Path(__file__).resolve().parent / ".tmp_test_data"
TEST_DIR.mkdir(parents=True, exist_ok=True)
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{(TEST_DIR / 'test.db').as_posix()}"
os.environ["OTP_PROVIDER"] = "dev_console"
os.environ["LOCAL_UPLOAD_DIR"] = str(TEST_DIR / "uploads")
os.environ["SANDBOX_WORK_DIR"] = str(TEST_DIR / "sandbox")
os.environ["ALLOW_STRUCTURED_LOCAL_FALLBACK"] = "true"
os.environ["LLM_API_KEY"] = ""

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.db.models import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest_asyncio.fixture
async def client():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    app = create_app()
    async with LifespanManager(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac
