import asyncio
from typing import Optional
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import Field, SQLModel, select
from sqlmodel.ext.asyncio.session import AsyncSession

class MentionRoles(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    guild_id: str
    role_id: str