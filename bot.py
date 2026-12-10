import asyncio

import aiohttp
from discord.ext import commands, tasks
import discord

import os
import dotenv
import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import Field, SQLModel, select
from sqlmodel.ext.asyncio.session import AsyncSession

from models.channels import Channels
from models.mention_roles import MentionRoles

dotenv.load_dotenv()

DATABASE_URL = "sqlite+aiosqlite:///./database.db"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

intents = discord.Intents.none()
intents.guilds = True
intents.guild_messages = True

JST = ZoneInfo("Asia/Tokyo")
MIDNIGHT_JST = datetime.time(hour=0, minute=0, tzinfo=JST)

READY_CHANNEL_ID = 1575470427034357811

bot = commands.Bot(
    command_prefix=commands.when_mentioned_or("!"), intents=intents, help_command=None
)

@tasks.loop(minutes=5)
async def change_status_loop():
    await bot.change_presence(activity=discord.CustomActivity(name="/enable"))

@change_status_loop.before_loop
async def before_change_status_task():
    await bot.wait_until_ready()

@tasks.loop(time=MIDNIGHT_JST)
async def notify_loop():
    now = datetime.datetime.now(JST)

    next_year = now.year + 1
    new_year = datetime.datetime(next_year, 1, 1, 0, 0, 0, tzinfo=JST)

    remaining_days = (new_year.date() - now.date()).days

    async with AsyncSessionLocal() as session:
        stmt_all = select(Channels)
        result_all = await session.exec(stmt_all)
        channels = result_all.all()

        async with aiohttp.ClientSession() as client_session:
            for channel in channels:
                mention_role_result_one = await session.exec(select(MentionRoles).where(MentionRoles.guild_id == str(channel.guild_id)))
                mention_role = mention_role_result_one.first()
                
                try:
                    webhook = discord.Webhook.from_url(channel.webhook_url, session=client_session)
                    if now.month == 1 and now.day == 1:
                        embed = discord.Embed(
                            title="🎉 あけましておめでとうございます！",
                            description=f"{now.year}年になりました！",
                            color=discord.Color.pink()
                        )
                        if not mention_role:
                            await webhook.send(
                                embed=embed
                            )
                        else:
                            await webhook.send(
                                embed=embed,
                                content=f"<@&{mention_role.role_id}>"
                            )
                    else:
                        embed = discord.Embed(
                            title="📅 日付が変わりました！",
                            description=f"{next_year}年まであと **{remaining_days}日** です。",
                            color=discord.Color.blue()
                        )
                        if not mention_role:
                            await webhook.send(
                                embed=embed
                            )
                        else:
                            await webhook.send(
                                embed=embed,
                                content=f"<@&{mention_role.role_id}>"
                            )
                except Exception as e:
                    print(f"通知に失敗しました: {e}")
                    continue

    print("通知が完了しました。")

@notify_loop.before_loop
async def before_notify_task():
    await bot.wait_until_ready()

@bot.command(name="echo")
@commands.is_owner()
async def owner_echo(ctx: commands.Context, *, content: str):
    await ctx.send(content)
    await ctx.message.add_reaction("✅️")

@bot.command(name="test")
@commands.is_owner()
async def owner_test(ctx: commands.Context):
    asyncio.create_task(notify_loop())
    await ctx.reply("テストを開始しました。")

@bot.command(name="status")
async def status(ctx: commands.Context):
    await ctx.reply(embed=discord.Embed(
        title=f"{bot.user.name}のステータス",
        description=f"""サーバー数: {len(bot.guilds)}鯖
起動時の通知チャンネルID: {READY_CHANNEL_ID}""", color=discord.Color.blue()
    ))

@bot.tree.command(name="help", description="Botの使い方を表示します。")
@discord.app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
async def help_command(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)

    container = discord.ui.Container(accent_color=discord.Color.green())

    container.add_item(discord.ui.TextDisplay("## 🤖Botの使い方"))
    container.add_item(discord.ui.Separator())
    
    container.add_item(discord.ui.TextDisplay("""### 📢通知を設定
- `/enable` 通知するチャンネルを設定できます。
- `/disable` 無効化できます。
- `/role` 通知時にメンションするロールを指定できます。
"""))

    container.add_item(discord.ui.Separator())

    container.add_item(discord.ui.TextDisplay(f"""### 🛠️便利なコマンド
- `/help` Botの使い方を表示します。
- `/test` 通知をテストします。
- `@Bot status` Botのステータスを表示します。
> `@Bot`は`{interaction.guild.me.mention}`が入ります。
"""))

    container.add_item(discord.ui.Separator())

    container.add_item(
        discord.ui.ActionRow(
            discord.ui.Button(label="ドキュメント", url="https://wiki.nuko-server.xyz/services/discordbot/%E3%81%82%E3%81%91%E3%81%8A%E3%82%81bot"),
            discord.ui.Button(label="招待する", url="https://canary.discord.com/oauth2/authorize?client_id=1579750626919841794")
        )
    )

    view = discord.ui.LayoutView()
    view.add_item(container)

    await interaction.followup.send(view=view)

@bot.tree.command(name="enable", description="このチャンネルに通知するようにします。")
@discord.app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
@discord.app_commands.describe(channel="通知するチャンネルを指定することもできます。")
async def enable_channel(interaction: discord.Interaction, channel: discord.TextChannel = None):
    await interaction.response.defer()

    if not channel:
        channel = interaction.channel

    async with AsyncSession(engine) as session:
        stmt_one = select(Channels).where(Channels.guild_id == str(interaction.guild_id))
        result_one = await session.exec(stmt_one)
        check = result_one.first()

        if check:
            await interaction.followup.send(content="このサーバーではすでに通知が有効です。")
            return

        webhook = await channel.create_webhook(name="あけおめ通知", avatar=await interaction.client.user.display_avatar.read())

        data = Channels(
            guild_id=str(interaction.guild_id),
            channel_id=str(channel.id),
            webhook_url=webhook.url
        )

        session.add(data)
        await session.commit()

        await interaction.followup.send(content=f"✅ {channel.mention} に通知するようにしました。\n一日一回午前0時に通知されます。")

@bot.tree.command(name="disable", description="通知を無効にします。")
@discord.app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
async def disable_channel(interaction: discord.Interaction):
    await interaction.response.defer()

    async with AsyncSession(engine) as session:

        result = await session.exec(select(Channels).where(Channels.guild_id == str(interaction.guild_id)))
        data = result.first()
        if not data:
            return False

        await session.delete(data)
        await session.commit()

        await interaction.followup.send("✅ 通知を無効にしました。")

@bot.tree.command(name="role", description="通知する際にメンションするロールを設定します")
@discord.app_commands.default_permissions(manage_roles=True, mention_everyone=True)
@discord.app_commands.describe(role="ロールを指定しない場合、メンションしなくなります。")
async def role_mention(interaction: discord.Interaction, role: discord.Role = None):
    await interaction.response.defer()

    async with AsyncSession(engine) as session:
        stmt_one = select(MentionRoles).where(MentionRoles.guild_id == str(interaction.guild_id))
        result_one = await session.exec(stmt_one)
        check = result_one.first()

        if role:
            if check:
                await interaction.followup.send(content="すでに通知ロールが指定されています。")
                return

            data = MentionRoles(
                guild_id=str(interaction.guild_id),
                role_id=str(role.id)
            )

            session.add(data)
            await session.commit()

            await interaction.followup.send(content=f"✅ {role.mention} にメンションするようにしました。", allowed_mentions=discord.AllowedMentions.none())
        else:
            await session.delete(check)
            await session.commit()

            await interaction.followup.send(content="✅️ ロールをメンションしないようにしました。")

@bot.tree.command(name="test", description="通知をテストします。")
@discord.app_commands.default_permissions(manage_channels=True, manage_webhooks=True)
async def test_channel(interaction: discord.Interaction):
    await interaction.response.defer()

    now = datetime.datetime.now(JST)

    next_year = now.year + 1
    new_year = datetime.datetime(next_year, 1, 1, 0, 0, 0, tzinfo=JST)

    remaining_days = (new_year.date() - now.date()).days

    async with AsyncSession(engine) as session:
        stmt_one = select(Channels).where(Channels.guild_id == str(interaction.guild_id))
        result_one = await session.exec(stmt_one)
        check = result_one.first()

        if not check:
            await interaction.followup.send(content="このサーバーでは通知が無効です。")
            return

        async with aiohttp.ClientSession() as client_session:
            try:
                mention_role_result_one = await session.exec(select(MentionRoles).where(MentionRoles.guild_id == str(interaction.guild_id)))
                mention_role = mention_role_result_one.first()

                webhook = discord.Webhook.from_url(check.webhook_url, session=client_session)
                if now.month == 1 and now.day == 1:
                    embed = discord.Embed(
                        title="🎉 あけましておめでとうございます！",
                        description=f"{now.year}年になりました！",
                        color=discord.Color.pink()
                    )
                    if not mention_role:
                        await webhook.send(
                            embed=embed
                        )
                    else:
                        await webhook.send(
                            embed=embed,
                            content=f"<@&{mention_role.role_id}>"
                        )
                else:
                    embed = discord.Embed(
                        title="📅 日付が変わりました！",
                        description=f"{next_year}年まであと **{remaining_days}日** です。",
                        color=discord.Color.blue()
                    )
                    if not mention_role:
                        await webhook.send(
                            embed=embed
                        )
                    else:
                        await webhook.send(
                            embed=embed,
                            content=f"<@&{mention_role.role_id}>"
                        )

                await interaction.followup.send(
                    "✅ テストに成功しました！"
                )
            except Exception as e:
                await interaction.followup.send(embed=discord.Embed(title="通知に失敗しました。", description=f"エラーコード↓\n```{e}```", color=discord.Color.red()))

@bot.event
async def setup_hook():
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

    notify_loop.start()
    change_status_loop.start()

    await bot.tree.sync()

@bot.event
async def on_ready():
    print(f"Ready: {bot.user.name}")

    ready_channel = bot.get_channel(READY_CHANNEL_ID)
    if ready_channel:
        await ready_channel.send(
            embed=discord.Embed(title="あけおめBotが起動しました！", description=f"サーバー数: {len(bot.guilds)}鯖", color=discord.Color.blue())
        )

bot.run(os.environ.get("DISCORD_TOKEN"))
