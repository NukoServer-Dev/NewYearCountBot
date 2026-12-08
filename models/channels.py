import asyncio
from typing import Optional
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import Field, SQLModel, select
from sqlmodel.ext.asyncio.session import AsyncSession

class Channels(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    channel_id: str
    guild_id: str
    webhook_url: str
