import asyncio
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone

import hikari
import lightbulb
import storage


loader = lightbulb.Loader()
logger = logging.getLogger(__name__)

BUNDLE_WINDOW_SECONDS = 10
GHOST_PING_WINDOW_SECONDS = 10
MESSAGE_CACHE_TTL_SECONDS = 600
MAX_CACHED_MESSAGES = 2000
MAX_EMBED_PREVIEW_LENGTH = 3500
mod_log_channels = storage.get_mod_log_channels()


@dataclass(frozen=True)
class CachedMessage:
    guild_id: int
    channel_id: int
    message_id: int
    author_id: int
    author_name: str
    content: str
    timestamp: datetime
    user_mention_ids: tuple[int, ...]
    role_mention_ids: tuple[int, ...]
    mentions_everyone: bool

    @property
    def is_ghost_ping(self) -> bool:
        return bool(
            self.user_mention_ids or self.role_mention_ids or self.mentions_everyone
        )


@dataclass
class DeletionBundle:
    messages: list[CachedMessage]
    task: asyncio.Task[None]


message_cache: OrderedDict[int, tuple[float, CachedMessage]] = OrderedDict()
pending_deletions: dict[tuple[int, int], DeletionBundle] = {}


def _snapshot_message(
    message: hikari.Message,
    *,
    guild_id: int | None = None,
) -> CachedMessage | None:
    author = getattr(message, "author", None)
    if author is None or author is hikari.UNDEFINED or author.is_bot:
        return None

    user_mentions = getattr(message, "user_mentions", {})
    role_mentions = getattr(message, "role_mention_ids", ())
    mentions_everyone = getattr(message, "mentions_everyone", False)
    content = getattr(message, "content", None)
    timestamp = getattr(message, "timestamp", None)
    message_guild_id = guild_id or getattr(message, "guild_id", None)
    if (
        message_guild_id is None
        or message_guild_id is hikari.UNDEFINED
        or content is hikari.UNDEFINED
        or timestamp is hikari.UNDEFINED
    ):
        return None

    if user_mentions is hikari.UNDEFINED or user_mentions is None:
        user_mentions = {}
    if role_mentions is hikari.UNDEFINED or role_mentions is None:
        role_mentions = ()

    return CachedMessage(
        guild_id=int(message_guild_id),
        channel_id=int(message.channel_id),
        message_id=int(message.id),
        author_id=int(author.id),
        author_name=getattr(author, "username", str(author)),
        content=content or "",
        timestamp=timestamp,
        user_mention_ids=tuple(int(user_id) for user_id in user_mentions),
        role_mention_ids=tuple(int(role_id) for role_id in role_mentions),
        mentions_everyone=bool(
            False if mentions_everyone is hikari.UNDEFINED else mentions_everyone
        ),
    )


def _cache_message(message: CachedMessage) -> None:
    message_cache[message.message_id] = (time.monotonic(), message)
    message_cache.move_to_end(message.message_id)
    cutoff = time.monotonic() - MESSAGE_CACHE_TTL_SECONDS
    while message_cache:
        oldest_message_id, (cached_at, _) = next(iter(message_cache.items()))
        if cached_at >= cutoff and len(message_cache) <= MAX_CACHED_MESSAGES:
            break
        message_cache.pop(oldest_message_id)


def _pop_cached_message(message_id: int) -> CachedMessage | None:
    cached = message_cache.pop(message_id, None)
    if cached is None or time.monotonic() - cached[0] > MESSAGE_CACHE_TTL_SECONDS:
        return None
    return cached[1]


def _clear_guild_message_state(guild_id: int) -> None:
    for message_id, (_, message) in tuple(message_cache.items()):
        if message.guild_id == guild_id:
            message_cache.pop(message_id)

    for key, bundle in tuple(pending_deletions.items()):
        if key[0] == guild_id:
            pending_deletions.pop(key)
            bundle.task.cancel()


async def _send_ghost_ping_alert(
    app: hikari.RESTAware,
    message: CachedMessage,
) -> None:
    channel_id = mod_log_channels.get(message.guild_id)
    if channel_id is None:
        return

    embed = hikari.Embed(
        title="Deleted ping",
        description=(
            f"**{message.author_name}** (<@{message.author_id}>) deleted a message "
            f"that mentioned "
            f"{len(message.user_mention_ids)} user(s), "
            f"{len(message.role_mention_ids)} role(s)"
            f"{' and @everyone/@here' if message.mentions_everyone else ''}."
        ),
        color=0xE74C3C,
        timestamp=message.timestamp,
    )
    embed.add_field(
        name=f"Original message in <#{message.channel_id}>",
        value=message.content[:1000] or "*No text content*",
        inline=False,
    )
    await app.rest.create_message(
        channel=channel_id,
        embed=embed,
        mentions_everyone=False,
        user_mentions=False,
        role_mentions=False,
    )


def _format_deletion(message: CachedMessage) -> str:
    timestamp = message.timestamp.astimezone(timezone.utc).isoformat(timespec="seconds")
    content = message.content or "[no text content]"
    return (
        f"[{timestamp}] #{message.channel_id} | {message.author_name} "
        f"({message.author_id}) | message {message.message_id}\n{content}"
    )


async def _send_deletion_bundle(
    app: hikari.RESTAware,
    messages: list[CachedMessage],
) -> None:
    if not messages:
        return

    channel_id = mod_log_channels.get(messages[0].guild_id)
    if channel_id is None:
        return

    messages.sort(key=lambda message: message.timestamp)
    transcript = "\n\n".join(_format_deletion(message) for message in messages)
    include_transcript = len(transcript) > MAX_EMBED_PREVIEW_LENGTH
    preview_lines = [_format_deletion(message) for message in messages]
    if include_transcript:
        preview_lines = preview_lines[:8]
    description = "\n\n".join(preview_lines)
    if len(description) > MAX_EMBED_PREVIEW_LENGTH:
        description = description[: MAX_EMBED_PREVIEW_LENGTH - 3] + "..."

    embed = hikari.Embed(
        title=f"Deleted messages ({len(messages)})",
        description=description,
        color=0xF39C12,
        timestamp=datetime.now(timezone.utc),
    )
    attachment = (
        hikari.Bytes(transcript.encode("utf-8"), "deleted-messages.txt")
        if include_transcript
        else hikari.UNDEFINED
    )
    await app.rest.create_message(
        channel=channel_id,
        embed=embed,
        attachment=attachment,
        mentions_everyone=False,
        user_mentions=False,
        role_mentions=False,
    )


async def _flush_bundle_after_window(
    key: tuple[int, int],
    app: hikari.RESTAware,
) -> None:
    await asyncio.sleep(BUNDLE_WINDOW_SECONDS)
    bundle = pending_deletions.pop(key, None)
    if bundle is not None:
        await _send_deletion_bundle(app, bundle.messages)


def _record_deleted_message(
    app: hikari.RESTAware,
    message: CachedMessage | None,
) -> None:
    if message is None or message.guild_id not in mod_log_channels:
        return

    age_seconds = (datetime.now(timezone.utc) - message.timestamp).total_seconds()
    if message.is_ghost_ping and 0 <= age_seconds <= GHOST_PING_WINDOW_SECONDS:
        asyncio.create_task(_send_ghost_ping_alert(app, message))

    key = (message.guild_id, message.author_id)
    bundle = pending_deletions.get(key)
    if bundle is not None:
        bundle.messages.append(message)
        return

    task = asyncio.create_task(_flush_bundle_after_window(key, app))
    pending_deletions[key] = DeletionBundle(messages=[message], task=task)


@loader.listener(hikari.GuildMessageCreateEvent)
async def cache_opted_in_messages(event: hikari.GuildMessageCreateEvent) -> None:
    if int(event.guild_id) not in mod_log_channels:
        return
    message = _snapshot_message(event.message, guild_id=int(event.guild_id))
    if message is not None:
        _cache_message(message)


@loader.listener(hikari.GuildMessageDeleteEvent)
async def log_deleted_message(event: hikari.GuildMessageDeleteEvent) -> None:
    if int(event.guild_id) not in mod_log_channels:
        return
    message = _pop_cached_message(int(event.message_id))
    if message is None and event.old_message is not None:
        message = _snapshot_message(event.old_message, guild_id=int(event.guild_id))
    _record_deleted_message(event.app, message)


@loader.listener(hikari.GuildBulkMessageDeleteEvent)
async def log_bulk_deleted_messages(event: hikari.GuildBulkMessageDeleteEvent) -> None:
    if int(event.guild_id) not in mod_log_channels:
        return
    for message_id in event.message_ids:
        message = _pop_cached_message(int(message_id))
        if message is None:
            old_message = event.old_messages.get(message_id)
            if old_message is not None:
                message = _snapshot_message(old_message, guild_id=int(event.guild_id))
        _record_deleted_message(event.app, message)


@loader.command
class SetModLog(
    lightbulb.SlashCommand,
    name="setmodlog",
    description="Enable ghost-ping alerts and bundled deletion logs.",
    default_member_permissions=hikari.Permissions.MANAGE_GUILD,
):
    channel = lightbulb.channel(
        "channel",
        "Text channel for ghost-ping alerts and deletion bundles.",
        channel_types=[hikari.ChannelType.GUILD_TEXT, hikari.ChannelType.GUILD_NEWS],
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        if ctx.guild_id is None:
            await ctx.respond("This command can only be used in a server.", ephemeral=True)
            return
        channel_id = int(self.channel.id)
        storage.set_mod_log_channel(int(ctx.guild_id), channel_id)
        mod_log_channels[int(ctx.guild_id)] = channel_id
        await ctx.respond(
            f"Ghost-ping alerts and bundled deletion logs will be sent to <#{channel_id}>.",
            ephemeral=True,
        )


@loader.command
class DisableModLog(
    lightbulb.SlashCommand,
    name="disablemodlog",
    description="Disable ghost-ping alerts and bundled deletion logs.",
    default_member_permissions=hikari.Permissions.MANAGE_GUILD,
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        if ctx.guild_id is None:
            await ctx.respond("This command can only be used in a server.", ephemeral=True)
            return
        guild_id = int(ctx.guild_id)
        storage.clear_mod_log_channel(guild_id)
        mod_log_channels.pop(guild_id, None)
        _clear_guild_message_state(guild_id)
        await ctx.respond("Ghost-ping alerts and bundled deletion logs are disabled.", ephemeral=True)
