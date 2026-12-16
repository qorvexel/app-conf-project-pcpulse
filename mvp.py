"""Authenticated PCPulse report API; production storage is PostgreSQL via SQLAlchemy."""

import hashlib
import hmac
import secrets
import time
from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    func,
    select,
)
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from settings import settings


class Base(DeclarativeBase):
    pass


class LegacyReport(Base):
    """Keep the original table in metadata so autogenerate never proposes dropping it."""

    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))


class LoginSession(Base):
    __tablename__ = "auth_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[int] = mapped_column(Integer)


class Report(Base):
    __tablename__ = "measurement_reports"
    __table_args__ = (
        UniqueConstraint("user_id", "title", name="uq_measurement_report_owner_title"),
        Index("ix_measurement_reports_owner_id", "user_id", "id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200))
    cpu_percent: Mapped[int] = mapped_column(Integer)
    gpu_percent: Mapped[int] = mapped_column(Integer)
    ram_percent: Mapped[int] = mapped_column(Integer)
    fps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer)


@lru_cache(maxsize=4)
def database_engine(url: str) -> Engine:
    parsed = make_url(url)
    if parsed.get_backend_name() == "postgresql":
        parsed = parsed.set(drivername="postgresql+psycopg")
        return create_engine(
            parsed,
            pool_pre_ping=True,
            connect_args={"connect_timeout": settings.db_connect_timeout},
        )
    return create_engine(parsed)


def get_db() -> Iterator[Session]:
    with Session(database_engine(settings.database_url)) as db:
        yield db


Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
router = APIRouter()


class CredentialsBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    username: str = Field(pattern=r"^[a-zA-Z0-9_]{3,32}$")
    password: str = Field(min_length=10, max_length=128)


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str


class TokenView(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 86400


class ReportBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    cpu_percent: int = Field(ge=0, le=100, strict=True)
    gpu_percent: int = Field(ge=0, le=100, strict=True)
    ram_percent: int = Field(ge=0, le=100, strict=True)
    fps: int | None = Field(default=None, ge=0, le=10000, strict=True)
    duration_seconds: int = Field(default=0, ge=0, le=604800, strict=True)


class ReportView(ReportBody):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int


class ReportPage(BaseModel):
    items: list[ReportView]
    total: int
    limit: int
    offset: int


def password_digest(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 600000
    ).hex()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    return salt + ":" + password_digest(password, salt)


def valid_password(password: str, stored: str) -> bool:
    salt, digest = stored.split(":", 1)
    return hmac.compare_digest(password_digest(password, salt), digest)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(request: Request, db: Db, credentials: Credentials) -> User:
    if credentials is not None and len(credentials.credentials) <= 128:
        session = db.get(LoginSession, token_digest(credentials.credentials))
        if session is not None and session.expires_at > int(time.time()):
            user = db.get(User, session.user_id)
            if user is not None:
                request.state.user_id = user.id
                # Release the authentication read transaction before the endpoint
                # enters the worker pool. Keep only the loaded user attributes.
                db.expunge(user)
                db.rollback()
                return user
    raise HTTPException(
        401, "Authentication required", headers={"WWW-Authenticate": "Bearer"}
    )


Authenticated = Annotated[User, Depends(current_user)]


def save(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username or report title already exists") from None


@router.post(
    "/auth/register",
    response_model=UserView,
    status_code=201,
    tags=["auth"],
    responses={409: {"description": "Username already exists"}},
)
def register(body: CredentialsBody, db: Db) -> User:
    """Register a case-insensitive username; password and hash are never returned."""
    user = User(
        username=body.username.lower(), password_hash=hash_password(body.password)
    )
    db.add(user)
    save(db)
    db.refresh(user)
    return user


@router.post(
    "/auth/login",
    response_model=TokenView,
    tags=["auth"],
    responses={401: {"description": "Invalid username or password"}},
)
def login(body: CredentialsBody, request: Request, db: Db) -> TokenView:
    """Issue a 24-hour opaque bearer session. Send it in Authorization: Bearer TOKEN."""
    user = db.scalar(select(User).where(User.username == body.username.lower()))
    # Spend the same password derivation effort for unknown users as for existing ones.
    stored = user.password_hash if user else "00" * 16 + ":" + "00" * 32
    if not valid_password(body.password, stored) or user is None:
        raise HTTPException(
            401, "Invalid username or password", headers={"WWW-Authenticate": "Bearer"}
        )
    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            token_hash=token_digest(token),
            user_id=user.id,
            expires_at=int(time.time()) + 86400,
        )
    )
    save(db)
    request.state.user_id = user.id
    return TokenView(access_token=token)


@router.get(
    "/auth/me",
    response_model=UserView,
    tags=["auth"],
    responses={401: {"description": "Invalid or expired session"}},
)
def me(user: Authenticated) -> User:
    """Return the authenticated user without credentials."""
    return user


@router.post(
    "/auth/logout",
    status_code=204,
    tags=["auth"],
    responses={401: {"description": "Invalid or expired session"}},
)
def logout(user: Authenticated, db: Db, credentials: Credentials) -> Response:
    """Revoke only the current bearer session."""
    assert credentials is not None  # current_user has already validated this token.
    session = db.get(LoginSession, token_digest(credentials.credentials))
    if session is not None:
        db.delete(session)
        save(db)
    return Response(status_code=204)


def owned_report(db: Session, user: User, report_id: int) -> Report:
    report = db.scalar(
        select(Report).where(Report.id == report_id, Report.user_id == user.id)
    )
    if report is None:
        raise HTTPException(404, "Report not found")
    return report


@router.post(
    "/api/v1/reports",
    response_model=ReportView,
    status_code=201,
    tags=["reports"],
    responses={
        401: {"description": "Authentication required"},
        409: {"description": "Duplicate title for this owner"},
    },
)
def create_report(body: ReportBody, user: Authenticated, db: Db) -> Report:
    """Save a report of PC metrics for the authenticated owner."""
    report = Report(user_id=user.id, **body.model_dump())
    db.add(report)
    save(db)
    db.refresh(report)
    return report


@router.get(
    "/api/v1/reports",
    response_model=ReportPage,
    tags=["reports"],
    responses={401: {"description": "Authentication required"}},
)
def list_reports(
    user: Authenticated,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ReportPage:
    """List only own reports, ordered by id; limit 1-100, offset >= 0."""
    try:
        query = select(Report).where(Report.user_id == user.id)
        reports = db.scalars(query.order_by(Report.id).offset(offset).limit(limit)).all()
        total = (
            db.scalar(
                select(func.count()).select_from(Report).where(Report.user_id == user.id)
            )
            or 0
        )
        return ReportPage(
            items=[ReportView.model_validate(report) for report in reports],
            total=total,
            limit=limit,
            offset=offset,
        )
    finally:
        # Release the read connection before FastAPI serializes the response.
        db.rollback()


@router.get(
    "/api/v1/reports/{report_id}",
    response_model=ReportView,
    tags=["reports"],
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Report not found for this owner"},
    },
)
def get_report(report_id: int, user: Authenticated, db: Db) -> Report:
    """Read an own report; missing and foreign ids both return 404."""
    return owned_report(db, user, report_id)


@router.put(
    "/api/v1/reports/{report_id}",
    response_model=ReportView,
    tags=["reports"],
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Report not found for this owner"},
        409: {"description": "Duplicate title for this owner"},
    },
)
def update_report(
    report_id: int, body: ReportBody, user: Authenticated, db: Db
) -> Report:
    """Replace all fields of an own report, preserving its id and owner."""
    report = owned_report(db, user, report_id)
    for key, value in body.model_dump().items():
        setattr(report, key, value)
    save(db)
    db.refresh(report)
    return report


@router.delete(
    "/api/v1/reports/{report_id}",
    status_code=204,
    tags=["reports"],
    responses={
        401: {"description": "Authentication required"},
        404: {"description": "Report not found for this owner"},
    },
)
def delete_report(report_id: int, user: Authenticated, db: Db) -> Response:
    """Delete an own report, returning no body."""
    db.delete(owned_report(db, user, report_id))
    save(db)
    return Response(status_code=204)
