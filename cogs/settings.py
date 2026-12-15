import discord
from discord import app_commands
from discord.ext import commands
from sqlmodel import select

from db import AsyncSessionLocal
from models.channels import Channels
from models.mention_roles import MentionRoles


class SettingsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="help", description="Botの使い方を表示します。")
    @app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
    async def help_command(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        container = discord.ui.Container(accent_color=discord.Color.green())

        container.add_item(discord.ui.TextDisplay("## 🤖Botの使い方"))
        container.add_item(discord.ui.Separator())

        container.add_item(
            discord.ui.TextDisplay(
                """### 📢通知を設定
- `/enable` 通知するチャンネルを設定できます。
- `/disable` 無効化できます。
- `/role` 通知時にメンションするロールを指定できます。
"""
            )
        )

        container.add_item(discord.ui.Separator())

        mention = interaction.guild.me.mention if interaction.guild and interaction.guild.me else "@Bot"
        container.add_item(
            discord.ui.TextDisplay(
                f"""### 🛠️便利なコマンド
- `/help` Botの使い方を表示します。
- `/test` 通知をテストします。
- `@Bot status` Botのステータスを表示します。
> `@Bot`は`{mention}`が入ります。
"""
            )
        )

        container.add_item(discord.ui.Separator())

        container.add_item(
            discord.ui.ActionRow(
                discord.ui.Button(
                    label="ドキュメント",
                    url="https://wiki.nuko-server.xyz/services/discordbot/%E3%81%82%E3%81%91%E3%81%8A%E3%82%81bot",
                ),
                discord.ui.Button(
                    label="招待する",
                    url="https://canary.discord.com/oauth2/authorize?client_id=1579750626919841794",
                ),
            )
        )

        view = discord.ui.LayoutView()
        view.add_item(container)

        await interaction.followup.send(view=view)

    @app_commands.command(name="enable", description="このチャンネルに通知するようにします。")
    @app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
    @app_commands.describe(channel="通知するチャンネルを指定することもできます。")
    async def enable_channel(
        self, interaction: discord.Interaction, channel: discord.TextChannel | None = None
    ):
        await interaction.response.defer()

        if channel is None:
            channel = interaction.channel  # type: ignore[assignment]
        if not isinstance(channel, discord.TextChannel):
            await interaction.followup.send("テキストチャンネルを指定してください。")
            return

        async with AsyncSessionLocal() as session:
            result = await session.exec(
                select(Channels).where(Channels.guild_id == str(interaction.guild_id))
            )
            existing = result.first()
            if existing:
                await interaction.followup.send(content="このサーバーではすでに通知が有効です。")
                return

            webhook = await channel.create_webhook(
                name="あけおめ通知",
                avatar=await self.bot.user.display_avatar.read(),  # type: ignore[union-attr]
            )

            session.add(
                Channels(
                    guild_id=str(interaction.guild_id),
                    channel_id=str(channel.id),
                    webhook_url=webhook.url,
                )
            )
            await session.commit()

        await interaction.followup.send(
            content=f"✅ {channel.mention} に通知するようにしました。\n一日一回午前0時に通知されます。"
        )

    @app_commands.command(name="disable", description="通知を無効にします。")
    @app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
    async def disable_channel(self, interaction: discord.Interaction):
        await interaction.response.defer()

        async with AsyncSessionLocal() as session:
            result = await session.exec(
                select(Channels).where(Channels.guild_id == str(interaction.guild_id))
            )
            data = result.first()
            if not data:
                await interaction.followup.send("このサーバーでは通知が有効ではありません。")
                return

            await session.delete(data)
            await session.commit()

        await interaction.followup.send("✅ 通知を無効にしました。")

    @app_commands.command(name="role", description="通知する際にメンションするロールを設定します")
    @app_commands.default_permissions(manage_roles=True, mention_everyone=True)
    @app_commands.describe(role="ロールを指定しない場合、メンションしなくなります。")
    async def role_mention(
        self, interaction: discord.Interaction, role: discord.Role | None = None
    ):
        await interaction.response.defer()

        async with AsyncSessionLocal() as session:
            result = await session.exec(
                select(MentionRoles).where(MentionRoles.guild_id == str(interaction.guild_id))
            )
            existing = result.first()

            if role:
                if existing:
                    await interaction.followup.send(content="すでに通知ロールが指定されています。")
                    return

                session.add(
                    MentionRoles(guild_id=str(interaction.guild_id), role_id=str(role.id))
                )
                await session.commit()
                await interaction.followup.send(
                    content=f"✅ {role.mention} にメンションするようにしました。",
                    allowed_mentions=discord.AllowedMentions.none(),
                )
                return

            if not existing:
                await interaction.followup.send(content="通知ロールは設定されていません。")
                return

            await session.delete(existing)
            await session.commit()
            await interaction.followup.send(content="✅️ ロールをメンションしないようにしました。")

    @app_commands.command(name="test", description="通知をテストします。")
    @app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
    async def test_channel(self, interaction: discord.Interaction):
        await interaction.response.defer()

        notify_cog = self.bot.get_cog("NotifyCog")
        if not notify_cog:
            await interaction.followup.send("通知機能が読み込まれていません。")
            return

        try:
            ok, error = await notify_cog.run_test_for_guild(interaction.guild_id)  # type: ignore[arg-type]
            if not ok:
                await interaction.followup.send(content=error or "テストに失敗しました。")
                return
            await interaction.followup.send("✅ テストに成功しました！")
        except Exception as e:
            await interaction.followup.send(
                embed=discord.Embed(
                    title="通知に失敗しました。",
                    description=f"エラーコード↓\n```{e}```",
                    color=discord.Color.red(),
                )
            )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(SettingsCog(bot))
