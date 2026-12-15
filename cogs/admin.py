import asyncio

import discord
from discord.ext import commands


class AdminCog(commands.Cog):
    """管理者（Botオーナー）向けコマンド。"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="echo")
    @commands.is_owner()
    async def owner_echo(self, ctx: commands.Context, *, content: str):
        await ctx.send(content)
        await ctx.message.add_reaction("✅️")

    @commands.command(name="test")
    @commands.is_owner()
    async def owner_test(self, ctx: commands.Context):
        notify_cog = self.bot.get_cog("NotifyCog")
        if not notify_cog:
            await ctx.reply("NotifyCog が読み込まれていません。")
            return

        asyncio.create_task(notify_cog.notify_loop())  # type: ignore[attr-defined]
        await ctx.reply("テストを開始しました。")

    @commands.command(name="status")
    async def status(self, ctx: commands.Context):
        ready_channel_id = getattr(self.bot, "ready_channel_id", None)
        await ctx.reply(
            embed=discord.Embed(
                title=f"{self.bot.user.name}のステータス",  # type: ignore[union-attr]
                description=(
                    f"サーバー数: {len(self.bot.guilds)}鯖\n"
                    f"起動時の通知チャンネルID: {ready_channel_id}"
                ),
                color=discord.Color.blue(),
            )
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AdminCog(bot))
