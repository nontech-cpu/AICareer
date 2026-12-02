from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.llm import LLMGateway
from app.adapters.otp import OTPDispatcher
from app.adapters.storage import StorageAdapter
from app.adapters.youtube import YouTubeAdapter
from app.core.security import decode_token
from app.db.models import User
from app.db.session import get_db
from app.engines.calibration_engine import CalibrationEngine
from app.engines.discovery_engine import DiscoveryEngine
from app.engines.document_engine import DocumentEngine
from app.engines.judge_engine import JudgeEngine
from app.engines.planning_engine import PlanningEngine
from app.engines.resource_curation_engine import ResourceCurationEngine
from app.engines.sandbox import CodeSandbox
from app.engines.scoring_engine import ScoringEngine

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class EngineContainer:
    llm: LLMGateway
    otp: OTPDispatcher
    storage: StorageAdapter
    document: DocumentEngine
    discovery: DiscoveryEngine
    calibration: CalibrationEngine
    sandbox: CodeSandbox
    judge: JudgeEngine
    scoring: ScoringEngine
    planning: PlanningEngine
    resources: ResourceCurationEngine


def get_engines() -> EngineContainer:
    llm = LLMGateway()
    calibration = CalibrationEngine(llm)
    sandbox = CodeSandbox()
    youtube = YouTubeAdapter()
    return EngineContainer(
        llm=llm,
        otp=OTPDispatcher(),
        storage=StorageAdapter(),
        document=DocumentEngine(llm),
        discovery=DiscoveryEngine(llm),
        calibration=calibration,
        sandbox=sandbox,
        judge=JudgeEngine(llm, sandbox),
        scoring=ScoringEngine(calibration),
        planning=PlanningEngine(calibration, llm),
        resources=ResourceCurationEngine(llm, youtube),
    )


async def get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if not creds or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token")
    try:
        payload = decode_token(creds.credentials, expected_type="access")
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    user = (await db.execute(select(User).where(User.id == user_id, User.is_active == True))).scalar_one_or_none()  # noqa: E712
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


async def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return user


async def require_institution_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role not in {"INSTITUTION_ADMIN", "ADMIN"} or not user.institution_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="College or School Admin access required")
    return user


async def require_recruiter(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role not in {"RECRUITER", "ADMIN"} or not user.company_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Company Recruiter access required")
    return user
