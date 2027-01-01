from collections.abc import AsyncGenerator
from datetime import datetime
import os
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
import uuid

from dotenv import load_dotenv
from fastapi import Depends
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Uuid
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from fastapi_users.db import SQLAlchemyUserDatabase, SQLAlchemyBaseUserTableUUID

load_dotenv()


def _build_engine_config(raw_url: str) -> tuple[str, dict]:
    """Normalize DATABASE_URL for async SQLAlchemy (SQLite or PostgreSQL/asyncpg)."""
    url = raw_url.strip()
    connect_args: dict = {}

    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    if url.startswith("postgresql+asyncpg://"):
        parsed = urlparse(url)
        query_params = dict(parse_qsl(parsed.query, keep_blank_values=True))

        # asyncpg does not accept libpq query params like sslmode or channel_binding
        sslmode = query_params.pop("sslmode", None)
        query_params.pop("channel_binding", None)
        if sslmode and sslmode != "disable":
            connect_args["ssl"] = "require" if sslmode in {"require", "verify-ca", "verify-full"} else True

        url = urlunparse(parsed._replace(query=urlencode(query_params)))

    return url, connect_args


DATABASE_URL, _connect_args = _build_engine_config(
    os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./test.db")
)


class Base(DeclarativeBase):
    pass


class User(Base, SQLAlchemyBaseUserTableUUID):
    # Override GUID (CHAR(36) with hyphens) so User.id matches Post.user_id (Uuid -> CHAR(32)) on SQLite
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    posts = relationship("Post", back_populates="user")


class Post(Base):
    __tablename__ = "posts"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid(as_uuid=True), ForeignKey("user.id"), nullable=False)
    caption = Column(Text)
    url = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    file_name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="posts")


engine = create_async_engine(DATABASE_URL, connect_args=_connect_args)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def create_db_and_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session


async def get_user_db(session: AsyncSession = Depends(get_async_session)):
    yield SQLAlchemyUserDatabase(session, User)
