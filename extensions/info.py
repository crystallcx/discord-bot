from datetime import datetime

import hikari
import lightbulb

info_loader = lightbulb.Loader()


@info_loader.command
class ListRoles(
    lightbulb.SlashCommand,
    name="listroles",
    description="List this server's roles and IDs.",
    contexts=[hikari.ApplicationContextType.GUILD],
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        if ctx.guild_id is None:
            await ctx.respond("This command can only be used in a server.", ephemeral=True)
            return

        await ctx.defer(ephemeral=True)
        roles = await ctx.client.rest.fetch_roles(ctx.guild_id)
        if not roles:
            await ctx.respond("This server has no roles.", ephemeral=True)
            return

        role_lines = [f"{role.name} — {role.id}" for role in roles]
        chunks: list[list[str]] = []
        current_chunk: list[str] = []
        current_length = 0
        for line in role_lines:
            if current_chunk and current_length + len(line) + 1 > 1800:
                chunks.append(current_chunk)
                current_chunk = []
                current_length = 0
            current_chunk.append(line)
            current_length += len(line) + 1
        if current_chunk:
            chunks.append(current_chunk)

        for index, chunk in enumerate(chunks, start=1):
            await ctx.respond(
                f"Roles in this server ({len(roles)} total, part {index}/{len(chunks)}):\n"
                + "\n".join(chunk),
                ephemeral=True,
                mentions_everyone=False,
                user_mentions=False,
                role_mentions=False,
            )


@info_loader.command
class UserInfo(
    lightbulb.SlashCommand,
    name="userinfo",
    description="Get info on a server member.",
    contexts=[hikari.ApplicationContextType.GUILD],
):
    user = lightbulb.user("user", "The user to get information about.", default=None)

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        guild_id = ctx.guild_id
        if guild_id is None:
            await ctx.respond("This command can only be used in a server.", ephemeral=True)
            return

        target = self.user or ctx.user
        member = ctx.client.app.cache.get_member(guild_id, target.id)
        if member is None:
            await ctx.respond("That user is not in this server.", ephemeral=True)
            return

        created_at = int(member.created_at.timestamp())
        joined_at = (
            f"<t:{int(member.joined_at.timestamp())}:d>\n"
            f"(<t:{int(member.joined_at.timestamp())}:R>)"
            if member.joined_at is not None
            else "Unknown"
        )
        roles = [f"<@&{role}>" for role in member.role_ids if role != guild_id]
        embed = hikari.Embed(
            title=f"User Info - {member.display_name}",
            description=f"ID: `{member.id}`",
            colour=0x3B9DFF,
            timestamp=datetime.now().astimezone(),
        ).set_footer(
            text=f"Requested by {ctx.user}",
            icon=ctx.user.display_avatar_url,
        )
        if member.avatar_url:
            embed.set_thumbnail(member.avatar_url)

        embed.add_field("Bot?", "Yes" if member.is_bot else "No", inline=True)
        embed.add_field(
            "Created account on",
            f"<t:{created_at}:d>\n(<t:{created_at}:R>)",
            inline=True,
        )
        embed.add_field("Joined server on", joined_at, inline=True)
        embed.add_field("Roles", ", ".join(roles) if roles else "No roles", inline=False)

        await ctx.respond(embed=embed)