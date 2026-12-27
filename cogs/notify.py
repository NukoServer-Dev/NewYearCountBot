import datetime
from zoneinfo import ZoneInfo

import aiohttp
import discord
from discord.ext import commands, tasks
from sqlmodel import select

from db import AsyncSessionLocal
from models.channels import Channels
from models.mention_roles import MentionRoles

JST = ZoneInfo("Asia/Tokyo")
MIDNIGHT_JST = datetime.time(hour=0, minute=0, tzinfo=JST)


def build_countdown_message(now: datetime.datetime) -> tuple[discord.Embed, str | None]:
    next_year = now.year + 1
    new_year = datetime.datetime(next_year, 1, 1, 0, 0, 0, tzinfo=JST)
    remaining_days = (new_year.date() - now.date()).days

    year_start = datetime.datetime(now.year, 1, 1, 0, 0, 0, tzinfo=JST)
    year_end = new_year
    total_seconds = (year_end - year_start).total_seconds()
    remaining_seconds = max(0.0, (year_end - now).total_seconds())
    remaining_pct = (remaining_seconds / total_seconds) * 100

    if now.month == 1 and now.day == 1:
        embed = discord.Embed(
            title="🎉 あけましておめでとうございます！",
            description=f"{now.year}年になりました！",
            color=discord.Color.pink(),
        )
    else:
        embed = discord.Embed(
            title="📅 日付が変わりました！",
            description=(
                f"{next_year}年まであと **{remaining_days}日** です。\n"
                f"（今年の残り: **{remaining_pct:.1f}%**）"
            ),
            color=discord.Color.blue(),
        )
    return embed, None


async def get_mention_content(session, guild_id: str) -> str | None:
    result = await session.exec(
        select(MentionRoles).where(MentionRoles.guild_id == str(guild_id))
    )
    mention_role = result.first()
    if not mention_role:
        return None
    return f"<@&{mention_role.role_id}>"


async def send_countdown_to_webhook(
    webhook_url: str,
    *,
    session: aiohttp.ClientSession,
    now: datetime.datetime,
    mention_content: str | None,
) -> None:
    embed, _ = build_countdown_message(now)
    webhook = discord.Webhook.from_url(webhook_url, session=session)
    if mention_content:
        await webhook.send(embed=embed, content=mention_content)
    else:
        await webhook.send(embed=embed)


class NotifyCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.notify_loop.start()
        self.change_status_loop.start()

    def cog_unload(self) -> None:
        self.notify_loop.cancel()
        self.change_status_loop.cancel()

    @tasks.loop(minutes=5)
    async def change_status_loop(self):
        await self.bot.change_presence(activity=discord.CustomActivity(name=f"/enable | {len(self.bot.guilds)}鯖"))

    @change_status_loop.before_loop
    async def before_change_status_task(self):
        await self.bot.wait_until_ready()

    @tasks.loop(time=MIDNIGHT_JST)
    async def notify_loop(self):
        now = datetime.datetime.now(JST)

        async with AsyncSessionLocal() as session:
            result = await session.exec(select(Channels))
            channels = result.all()

            async with aiohttp.ClientSession() as client_session:
                for channel in channels:
                    try:
                        mention_content = await get_mention_content(session, channel.guild_id)
                        await send_countdown_to_webhook(
                            channel.webhook_url,
                            session=client_session,
                            now=now,
                            mention_content=mention_content,
                        )
                    except Exception as e:
                        print(f"通知に失敗しました: {e}")
                        continue

        print("通知が完了しました。")

    @notify_loop.before_loop
    async def before_notify_task(self):
        await self.bot.wait_until_ready()

    async def run_test_for_guild(self, guild_id: int) -> tuple[bool, str | None]:
        now = datetime.datetime.now(JST)
        async with AsyncSessionLocal() as session:
            result = await session.exec(
                select(Channels).where(Channels.guild_id == str(guild_id))
            )
            channel = result.first()
            if not channel:
                return False, "このサーバーでは通知が無効です。"

            mention_content = await get_mention_content(session, str(guild_id))
            async with aiohttp.ClientSession() as client_session:
                await send_countdown_to_webhook(
                    channel.webhook_url,
                    session=client_session,
                    now=now,
                    mention_content=mention_content,
                )
        return True, None


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(NotifyCog(bot))
