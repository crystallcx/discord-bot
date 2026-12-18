import json
import logging
import os
import tempfile
from pathlib import Path

import hikari
import lightbulb

logger = logging.getLogger(__name__)

loader = lightbulb.Loader()
data_file = Path(__file__).resolve().parent.parent / "data" / "reaction_roles.json"
reaction_roles: dict[str, dict[str, int]] = {}
NUMBER_EMOJIS = (
    "1️⃣",
    "2️⃣",
    "3️⃣",
    "4️⃣",
    "5️⃣",
    "6️⃣",
    "7️⃣",
    "8️⃣",
    "9️⃣",
    "🔟",
)


def emoji_key(event: hikari.GuildReactionAddEvent | hikari.GuildReactionDeleteEvent) -> str:
    if event.emoji_id is not None:
        return f"custom:{event.emoji_id}"
    if event.emoji_name is not None:
        return f"unicode:{event.emoji_name}"
    return ""


def load_reaction_roles() -> None:
    if not data_file.exists():
        return

    try:
        data = json.loads(data_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Failed to load reaction roles from %s: %s", data_file, exc)
        return

    if not isinstance(data, dict):
        logger.warning("Invalid reaction roles JSON root in %s", data_file)
        return

    loaded: dict[str, dict[str, int]] = {}
    for message_id, mappings in data.items():
        if not isinstance(mappings, dict):
            continue
        parsed: dict[str, int] = {}
        for emoji, role_id in mappings.items():
            if isinstance(role_id, bool):
                continue
            try:
                parsed[str(emoji)] = int(role_id)
            except (TypeError, ValueError):
                logger.warning(
                    "Skipping invalid role_id %r for message %s, emoji %s",
                    role_id,
                    message_id,
                    emoji,
                )
        if parsed:
            loaded[str(message_id)] = parsed

    reaction_roles.clear()
    reaction_roles.update(loaded)


def save_reaction_roles() -> None:
    data_file.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(reaction_roles, indent=2)

    fd, tmp_path = tempfile.mkstemp(
        prefix=".reaction_roles_",
        suffix=".tmp",
        dir=data_file.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, data_file)
    except OSError:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


load_reaction_roles()


@loader.command
class CreateReactionRoles(
    lightbulb.SlashCommand,
    name="reactionroles",
    description="Create a reaction-role message.",
    contexts=[hikari.ApplicationContextType.GUILD],
    default_member_permissions=hikari.Permissions.MANAGE_ROLES,
):
    channel = lightbulb.channel(
        "channel",
        "Channel to post the reaction-role message in.",
        channel_types=[
            hikari.ChannelType.GUILD_TEXT,
            hikari.ChannelType.GUILD_NEWS,
            hikari.ChannelType.GUILD_PUBLIC_THREAD,
            hikari.ChannelType.GUILD_PRIVATE_THREAD,
        ],
    )
    roles = lightbulb.string(
        "roles",
        "Comma-separated role IDs; numbers are assigned automatically.",
    )
    title = lightbulb.string("title", "Embed title.", default=None)
    description = lightbulb.string(
        "description",
        "Message text displayed below the title.",
        default=None,
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        await ctx.defer(ephemeral=True)

        if ctx.guild_id is None:
            await ctx.respond(
                "Reaction roles can only be created in a server.",
                ephemeral=True,
            )
            return

        # Defense-in-depth permission check in addition to default_member_permissions.
        member = ctx.member
        if member is None:
            await ctx.respond("Unable to verify your permissions.", ephemeral=True)
            return

        guild_roles_list = await ctx.client.rest.fetch_roles(ctx.guild_id)
        guild_roles = {int(role.id): role for role in guild_roles_list}
        permissions = lightbulb.utils.permissions_for(
            member,
            guild_roles_list,
        )
        if not (permissions & hikari.Permissions.MANAGE_ROLES):
            await ctx.respond(
                "You need the **Manage Roles** permission to use this command.",
                ephemeral=True,
            )
            return

        role_ids = [
            role_id.strip()
            for role_id in self.roles.replace("\n", ",").split(",")
            if role_id.strip()
        ]
        if not role_ids:
            await ctx.respond("Provide at least one role ID.", ephemeral=True)
            return
        if len(role_ids) > len(NUMBER_EMOJIS):
            await ctx.respond(
                f"Provide no more than {len(NUMBER_EMOJIS)} roles; number reactions "
                "are available from 1️⃣ to 🔟.",
                ephemeral=True,
            )
            return

        role_mappings: list[tuple[str, hikari.Role, hikari.Emoji]] = []
        seen_role_ids: set[int] = set()

        for index, role_id_text in enumerate(role_ids):
            if role_id_text.startswith("<@&") and role_id_text.endswith(">"):
                role_id_text = role_id_text[3:-1]
            if not role_id_text.isdecimal():
                await ctx.respond(
                    f"Role ID `{role_id_text}` is invalid.",
                    ephemeral=True,
                )
                return

            role_id_int = int(role_id_text)
            if role_id_int in seen_role_ids:
                await ctx.respond(
                    f"Duplicate role ID `{role_id_int}` is not allowed.",
                    ephemeral=True,
                )
                return
            seen_role_ids.add(role_id_int)

            role = guild_roles.get(role_id_int)
            if role is None:
                await ctx.respond(
                    f"Role `{role_id_int}` was not found in this server.",
                    ephemeral=True,
                )
                return
            if role.is_managed or role.id == ctx.guild_id:
                await ctx.respond(
                    f"Role {role.mention} cannot be assigned as a reaction role.",
                    ephemeral=True,
                )
                return

            emoji_str = NUMBER_EMOJIS[index]
            emoji = hikari.Emoji.parse(emoji_str)
            key = f"unicode:{emoji_str}"
            role_mappings.append((key, role, emoji))

        role_lines = [
            f"{emoji.mention} - {role.mention}"
            for _, role, emoji in role_mappings
        ]
        embed_description = "\n".join(
            part
            for part in (
                self.description or "React to receive the corresponding roles.",
                "\n".join(role_lines),
            )
            if part
        )
        if len(embed_description) > 4096:
            await ctx.respond(
                "The mappings are too long for a single Discord embed.",
                ephemeral=True,
            )
            return

        embed = hikari.Embed(
            title=self.title or "Reaction Roles",
            description=embed_description,
            colour=0x5865F2,
        )

        try:
            message = await ctx.client.rest.create_message(
                channel=self.channel.id,
                embed=embed,
            )
        except hikari.ForbiddenError:
            await ctx.respond(
                f"I don't have permission to post in <#{self.channel.id}>.",
                ephemeral=True,
            )
            return
        except hikari.HTTPError as exc:
            logger.exception("Failed to create reaction-role message")
            await ctx.respond(
                f"Discord API error while posting the message: {exc}",
                ephemeral=True,
            )
            return

        msg_key = str(message.id)
        reaction_roles[msg_key] = {
            key: int(role.id) for key, role, _ in role_mappings
        }
        try:
            save_reaction_roles()
        except OSError as exc:
            logger.exception("Failed to persist reaction roles")
            await ctx.respond(
                f"Message posted, but saving mappings to disk failed: {exc}",
                ephemeral=True,
            )
            return

        failed_emojis: list[str] = []
        for _, _, emoji in role_mappings:
            try:
                await ctx.client.rest.add_reaction(self.channel.id, message.id, emoji)
            except hikari.HTTPError as exc:
                logger.warning(
                    "Failed to add reaction %s to message %s: %s",
                    emoji,
                    message.id,
                    exc,
                )
                failed_emojis.append(str(emoji))

        status = f"Reaction roles posted to <#{self.channel.id}>."
        if failed_emojis:
            status += (
                " Could not add reactions: "
                + ", ".join(failed_emojis)
                + " (check **Add Reactions** / **Read Message History** permissions)."
            )
        await ctx.respond(status, ephemeral=True)


@loader.listener(hikari.GuildReactionAddEvent)
async def add_reaction_role(event: hikari.GuildReactionAddEvent) -> None:
    if event.member is None or event.member.is_bot:
        return

    role_id = reaction_roles.get(str(event.message_id), {}).get(emoji_key(event))
    if role_id is None:
        return

    try:
        await event.app.rest.add_role_to_member(
            event.guild_id,
            event.user_id,
            role_id,
            reason="Reaction role added",
        )
    except hikari.ForbiddenError:
        logger.warning(
            "Missing permissions or hierarchy to add role %s to user %s in guild %s",
            role_id,
            event.user_id,
            event.guild_id,
        )
    except hikari.NotFoundError:
        logger.debug(
            "Role %s or member %s not found in guild %s",
            role_id,
            event.user_id,
            event.guild_id,
        )
    except hikari.HTTPError as exc:
        logger.warning("Failed to add reaction role %s: %s", role_id, exc)


@loader.listener(hikari.GuildReactionDeleteEvent)
async def remove_reaction_role(event: hikari.GuildReactionDeleteEvent) -> None:
    bot_user = event.app.get_me()
    if bot_user is not None and event.user_id == bot_user.id:
        return

    role_id = reaction_roles.get(str(event.message_id), {}).get(emoji_key(event))
    if role_id is None:
        return

    try:
        await event.app.rest.remove_role_from_member(
            event.guild_id,
            event.user_id,
            role_id,
            reason="Reaction role removed",
        )
    except hikari.ForbiddenError:
        logger.warning(
            "Missing permissions or hierarchy to remove role %s from user %s in guild %s",
            role_id,
            event.user_id,
            event.guild_id,
        )
    except hikari.NotFoundError:
        logger.debug(
            "Role %s or member %s not found in guild %s",
            role_id,
            event.user_id,
            event.guild_id,
        )
    except hikari.HTTPError as exc:
        logger.warning("Failed to remove reaction role %s: %s", role_id, exc)