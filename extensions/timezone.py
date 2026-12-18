import re
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import hikari
import lightbulb
import storage


loader = lightbulb.Loader()

TIME_PATTERN = re.compile(
    r"(?<!\w)(?P<hour>1[0-2]|0?[1-9])"
    r"(?::(?P<minute>[0-5]\d))?\s*(?P<period>am|pm)\b",
    re.IGNORECASE,
)
ZONE_PATTERN = re.compile(r"\s+(?P<zone>(?:[A-Za-z_]+/)+[A-Za-z_]+|[A-Za-z]{2,5})")
ZONE_ABBREVIATIONS = {
    "UTC": timezone.utc,
    "GMT": timezone.utc,
    "EST": timezone(timedelta(hours=-5)),
    "EDT": timezone(timedelta(hours=-4)),
    "CST": timezone(timedelta(hours=-6)),
    "CDT": timezone(timedelta(hours=-5)),
    "MST": timezone(timedelta(hours=-7)),
    "MDT": timezone(timedelta(hours=-6)),
    "PST": timezone(timedelta(hours=-8)),
    "PDT": timezone(timedelta(hours=-7)),
}


def time_mention_timestamp(
    content: str,
    user_timezone: str | None,
    *,
    now: datetime | None = None,
) -> int | None:
    match = TIME_PATTERN.search(content)
    if match is None:
        return None

    zone_match = ZONE_PATTERN.match(content, match.end())
    source_timezone: tzinfo | None = None
    if zone_match is not None:
        zone_name = zone_match.group("zone")
        source_timezone = ZONE_ABBREVIATIONS.get(zone_name.upper())
        if source_timezone is None and "/" in zone_name:
            try:
                source_timezone = ZoneInfo(zone_name)
            except ZoneInfoNotFoundError:
                return None
        elif source_timezone is None and zone_name.isupper():
            return None

    if source_timezone is None:
        if user_timezone is None:
            return None
        try:
            source_timezone = ZoneInfo(user_timezone)
        except (ValueError, ZoneInfoNotFoundError):
            return None

    hour = int(match.group("hour"))
    minute = int(match.group("minute") or 0)
    if match.group("period").lower() == "pm" and hour != 12:
        hour += 12
    elif match.group("period").lower() == "am" and hour == 12:
        hour = 0

    local_now = now.astimezone(source_timezone) if now else datetime.now(source_timezone)
    target_date: date = local_now.date()
    if re.search(r"\btomorrow\b", content, re.IGNORECASE):
        target_date += timedelta(days=1)
    target = datetime.combine(target_date, time(hour, minute), tzinfo=source_timezone)
    if target <= local_now:
        return None

    utc_target = target.astimezone(timezone.utc)
    if utc_target.astimezone(source_timezone).replace(tzinfo=None) != target.replace(
        tzinfo=None
    ):
        return None
    return int(target.timestamp())


@loader.command
class SetTimezone(
    lightbulb.SlashCommand,
    name="settimezone",
    description="Set your timezone for automatic time conversions.",
):
    timezone_name = lightbulb.string(
        "timezone",
        "IANA timezone, e.g. America/New_York.",
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        timezone_name = self.timezone_name.strip()
        try:
            ZoneInfo(timezone_name)
        except (ValueError, ZoneInfoNotFoundError):
            await ctx.respond(
                "Use a valid IANA timezone, such as `America/New_York` or `Europe/London`.",
                ephemeral=True,
            )
            return

        storage.set_user_timezone(ctx.user.id, timezone_name)
        await ctx.respond(
            f"Your timezone is set to `{timezone_name}`.",
            ephemeral=True,
        )


@loader.command
class ClearTimezone(
    lightbulb.SlashCommand,
    name="cleartimezone",
    description="Disable automatic conversion for time-only mentions.",
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        storage.clear_user_timezone(ctx.user.id)
        await ctx.respond(
            "Your saved timezone was cleared. Explicit timezone mentions will still be converted.",
            ephemeral=True,
        )


@loader.listener(hikari.GuildMessageCreateEvent)
async def convert_time_mentions(event: hikari.GuildMessageCreateEvent) -> None:
    message = event.message
    if message.author.is_bot or not message.content:
        return

    if TIME_PATTERN.search(message.content) is None:
        return

    timestamp = time_mention_timestamp(
        message.content,
        storage.get_user_timezone(message.author.id),
    )
    if timestamp is None:
        return

    await event.app.rest.create_message(
        channel=event.channel_id,
        content=f"🕒 <t:{timestamp}:t>",
        reply=event.message_id,
        mentions_everyone=False,
        user_mentions=False,
        role_mentions=False,
    )
