import os
import subprocess
import time
from pathlib import Path

import hikari
import lightbulb

loader = lightbulb.Loader()
START_TIME = time.monotonic()
REPO_DIR = Path(__file__).resolve().parent.parent


def _format_uptime(seconds: float) -> str:
    total = max(0, int(seconds))
    days, rem = divmod(total, 86_400)
    hours, rem = divmod(rem, 3_600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


def _git_info() -> str:
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_DIR,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).strip()
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=REPO_DIR,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).strip()
        return f"`{branch}` @ `{sha}`"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


@loader.command
class StatusCommand(
    lightbulb.SlashCommand,
    name="status",
    description="Show bot runtime, latency, and build info (admins only).",
    contexts=[hikari.ApplicationContextType.GUILD],
    default_member_permissions=hikari.Permissions.ADMINISTRATOR,
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        if ctx.guild_id is None or ctx.member is None:
            await ctx.respond("This command can only be used in a server.", ephemeral=True)
            return

        guild_roles = await ctx.client.rest.fetch_roles(ctx.guild_id)
        permissions = lightbulb.utils.permissions_for(ctx.member, guild_roles)
        if not (permissions & hikari.Permissions.ADMINISTRATOR):
            await ctx.respond(
                "You need the **Administrator** permission to use this command.",
                ephemeral=True,
            )
            return

        heartbeat_ms = ctx.client.app.heartbeat_latency * 1000
        uptime = _format_uptime(time.monotonic() - START_TIME)
        guild_count = len(ctx.client.app.cache.get_guilds_view())
        version = os.getenv("BOT_VERSION", "dev")

        embed = (
            hikari.Embed(title="Bot Status", colour=0x57F287)
            .add_field(name="Uptime", value=f"`{uptime}`", inline=True)
            .add_field(name="Gateway Ping", value=f"`{heartbeat_ms:.0f} ms`", inline=True)
            .add_field(name="Cached Guilds", value=f"`{guild_count}`", inline=True)
            .add_field(name="Version", value=f"`{version}`", inline=True)
            .add_field(name="Git", value=_git_info(), inline=True)
        )
        await ctx.respond(embed=embed, ephemeral=True)