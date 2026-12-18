import json
from pathlib import Path
from typing import Optional

import hikari
import lightbulb


plugin = lightbulb.Plugin("ReactionRoles")
data_file = Path(__file__).resolve().parent.parent / "data" / "reaction_roles.json"
reaction_roles: dict[str, dict[str, int]] = {}


def load(bot: lightbulb.BotApp) -> None:
    bot.add_plugin(plugin)


def emoji_key(event: hikari.GuildReactionAddEvent) -> str:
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
    except (json.JSONDecodeError, OSError):
        return

    if isinstance(data, dict):
        reaction_roles.clear()
        reaction_roles.update(
            {
                str(message_id): {str(emoji): int(role_id)}
                for message_id, mappings in data.items()
                if isinstance(mappings, dict)
                for emoji, role_id in mappings.items()
            }
        )


def save_reaction_roles() -> None:
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text(json.dumps(reaction_roles, indent=2), encoding="utf-8")


load_reaction_roles()


@plugin.command
@lightbulb.option("emoji5", "Fifth reaction emoji.", required=False)
@lightbulb.option("role5", "Role for the fifth emoji.", type=hikari.Role, required=False)
@lightbulb.option("emoji4", "Fourth reaction emoji.", required=False)
@lightbulb.option("role4", "Role for the fourth emoji.", type=hikari.Role, required=False)
@lightbulb.option("emoji3", "Third reaction emoji.", required=False)
@lightbulb.option("role3", "Role for the third emoji.", type=hikari.Role, required=False)
@lightbulb.option("emoji2", "Second reaction emoji.", required=False)
@lightbulb.option("role2", "Role for the second emoji.", type=hikari.Role, required=False)
@lightbulb.option("emoji1", "First reaction emoji.", required=True)
@lightbulb.option("role1", "Role for the first emoji.", type=hikari.Role, required=True)
@lightbulb.option("description", "Message text displayed below the title.", required=False)
@lightbulb.option("title", "Embed title.", required=False)
@lightbulb.option("channel", "Channel to post the reaction-role message in.", type=hikari.GuildTextChannel)
@lightbulb.command("reactionroles", "Create a reaction-role message.", pass_options=True)
@lightbulb.implements(lightbulb.SlashCommand)
async def reactionroles(
    ctx: lightbulb.SlashContext,
    channel: hikari.GuildTextChannel,
    title: Optional[str],
    description: Optional[str],
    emoji1: str,
    role1: hikari.Role,
    emoji2: Optional[str],
    role2: Optional[hikari.Role],
    emoji3: Optional[str],
    role3: Optional[hikari.Role],
    emoji4: Optional[str],
    role4: Optional[hikari.Role],
    emoji5: Optional[str],
    role5: Optional[hikari.Role],
) -> None:
    mappings: list[tuple[str, hikari.Role, hikari.Emoji]] = []
    seen_emojis: set[str] = set()

    for emoji_text, role in (
        (emoji1, role1),
        (emoji2, role2),
        (emoji3, role3),
        (emoji4, role4),
        (emoji5, role5),
    ):
        if emoji_text is None:
            continue
        if role is None:
            await ctx.respond(
                "Provide a role for every emoji you use.", flags=hikari.MessageFlag.EPHEMERAL
            )
            return

        try:
            emoji = hikari.Emoji.parse(emoji_text.strip())
        except ValueError:
            await ctx.respond(
                "One of the emojis is invalid.", flags=hikari.MessageFlag.EPHEMERAL
            )
            return

        key = (
            f"custom:{emoji.id}"
            if isinstance(emoji, hikari.CustomEmoji)
            else f"unicode:{emoji}"
        )
        if key in seen_emojis:
            await ctx.respond(
                "Use each emoji only once.", flags=hikari.MessageFlag.EPHEMERAL
            )
            return

        seen_emojis.add(key)
        mappings.append((key, role, emoji))

    embed = hikari.Embed(
        title=title or "Reaction Roles",
        description=description or "React to receive the corresponding roles.",
        colour=0x5865F2,
    )
    for _, role, emoji in mappings:
        embed.add_field(name=f"{emoji.mention} - {role.mention}", value="\u200b", inline=False)

    message = await ctx.app.rest.create_message(
        channel=channel,
        embed=embed,
    )

    message_mappings: dict[str, int] = {
        key: role.id for key, role, _ in mappings
    }
    reaction_roles[str(message.id)] = message_mappings
    save_reaction_roles()

    for _, _, emoji in mappings:
        await ctx.app.rest.add_reaction(channel, message, emoji)

    await ctx.respond(
        f"Reaction roles posted to <#{channel.id}>.",
        flags=hikari.MessageFlag.EPHEMERAL,
    )


@plugin.listener(hikari.GuildReactionAddEvent)
async def add_reaction_role(event: hikari.GuildReactionAddEvent) -> None:
    if event.member.is_bot:
        return

    role_id = reaction_roles.get(str(event.message_id), {}).get(emoji_key(event))
    if role_id is not None:
        await event.app.rest.add_role_to_member(
            event.guild_id,
            event.user_id,
            role_id,
        )


@plugin.listener(hikari.GuildReactionDeleteEvent)
async def remove_reaction_role(event: hikari.GuildReactionDeleteEvent) -> None:
    role_id = reaction_roles.get(str(event.message_id), {}).get(emoji_key(event))
    if role_id is not None:
        await event.app.rest.remove_role_from_member(
            event.guild_id,
            event.user_id,
            role_id,
        )
