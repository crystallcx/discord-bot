import json
from pathlib import Path

import hikari
import lightbulb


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


@loader.command
class CreateReactionRoles(
    lightbulb.SlashCommand,
    name="reactionroles",
    description="Create a reaction-role message.",
    contexts=[hikari.ApplicationContextType.GUILD],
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
        role_mappings: list[tuple[str, hikari.Role, hikari.Emoji]] = []

        if ctx.guild_id is None:
            await ctx.respond(
                "Reaction roles can only be created in a server.",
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

        guild_roles = {
            int(role.id): role for role in await ctx.client.rest.fetch_roles(ctx.guild_id)
        }

        for index, role_id_text in enumerate(role_ids):
            if role_id_text.startswith("<@&") and role_id_text.endswith(">"):
                role_id_text = role_id_text[3:-1]
            if not role_id_text.isdecimal():
                await ctx.respond(
                    f"Role ID `{role_id_text}` is invalid.",
                    ephemeral=True,
                )
                return

            role = guild_roles.get(int(role_id_text))
            if role is None:
                await ctx.respond(
                    f"Role `{role_id_text}` was not found in this server.",
                    ephemeral=True,
                )
                return

            emoji = hikari.Emoji.parse(NUMBER_EMOJIS[index])
            key = f"unicode:{emoji}"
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
        message = await ctx.client.rest.create_message(
            channel=self.channel.id,
            embed=embed,
        )
        reaction_roles[str(message.id)] = {
            key: role.id for key, role, _ in role_mappings
        }
        save_reaction_roles()

        for _, _, emoji in role_mappings:
            await ctx.client.rest.add_reaction(self.channel.id, message.id, emoji)

        await ctx.respond(
            f"Reaction roles posted to <#{self.channel.id}>.",
            ephemeral=True,
        )


@loader.listener(hikari.GuildReactionAddEvent)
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


@loader.listener(hikari.GuildReactionDeleteEvent)
async def remove_reaction_role(event: hikari.GuildReactionDeleteEvent) -> None:
    role_id = reaction_roles.get(str(event.message_id), {}).get(emoji_key(event))
    if role_id is not None:
        await event.app.rest.remove_role_from_member(
            event.guild_id,
            event.user_id,
            role_id,
        )
