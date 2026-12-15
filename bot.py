import os

import discord
import dotenv
from discord.ext import commands

from db import init_db

# モデルをimportしてSQLModel metadataに登録する
from models import channels as _channels  # noqa: F401
from models import mention_roles as _mention_roles  # noqa: F401

dotenv.load_dotenv()

READY_CHANNEL_ID = 1575470427034357811

intents = discord.Intents.none()
intents.guilds = True
intents.guild_messages = True


class NewYearCountBot(commands.Bot):
    def __init__(self) -> None:
        super().__init__(
            command_prefix=commands.when_mentioned_or("!"),
            intents=intents,
            help_command=None,
        )
        self.ready_channel_id = READY_CHANNEL_ID

    async def setup_hook(self) -> None:
        await init_db()

        await self.load_extension("jishaku")

        for ext in ("cogs.notify", "cogs.settings", "cogs.admin"):
            await self.load_extension(ext)

        await self.tree.sync()

    async def on_ready(self) -> None:
        print(f"Ready: {self.user}")

        ready_channel = self.get_channel(self.ready_channel_id)
        if isinstance(ready_channel, discord.abc.Messageable):
            await ready_channel.send(
                embed=discord.Embed(
                    title="あけおめBotが起動しました！",
                    description=f"サーバー数: {len(self.guilds)}鯖",
                    color=discord.Color.blue(),
                )
            )


def main() -> None:
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN が設定されていません。")

    bot = NewYearCountBot()
    bot.run(token)


if __name__ == "__main__":
    main()
