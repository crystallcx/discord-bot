import string

import hikari
import lightbulb
import storage


loader = lightbulb.Loader()


@loader.command
class ColorRole(
    lightbulb.SlashCommand,
    name="colorrole",
    description="Create a role named after its hex color.",
    contexts=[hikari.ApplicationContextType.GUILD],
    default_member_permissions=hikari.Permissions.MANAGE_ROLES,
):
    color = lightbulb.string(
        "color",
        "Six-digit hex color, such as #5865F2.",
    )

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        if ctx.guild_id is None:
            await ctx.respond(
                "This command can only be used in a server.",
                ephemeral=True,
            )
            return

        hex_color = self.color.strip()
        if hex_color.startswith("#"):
            hex_color = hex_color[1:]
        if len(hex_color) != 6 or any(
            character not in string.hexdigits for character in hex_color
        ):
            await ctx.respond(
                "Enter a six-digit hex color, such as `#5865F2`.",
                ephemeral=True,
            )
            return

        color_code = f"#{hex_color.upper()}"
        await ctx.defer(ephemeral=True)
        previous_role_id = storage.get_color_role_id(ctx.guild_id, ctx.user.id)
        role = await ctx.client.rest.create_role(
            guild=ctx.guild_id,
            name=color_code,
            color=int(hex_color, 16),
        )
        await ctx.client.rest.add_role_to_member(
            ctx.guild_id,
            ctx.user.id,
            role.id,
        )

        cleanup_note = ""
        if previous_role_id is not None and previous_role_id != int(role.id):
            guild_role_ids = {
                int(existing_role.id)
                for existing_role in await ctx.client.rest.fetch_roles(ctx.guild_id)
            }
            if previous_role_id in guild_role_ids:
                await ctx.client.rest.remove_role_from_member(
                    ctx.guild_id,
                    ctx.user.id,
                    previous_role_id,
                )
                previous_role_is_used = False
                async for member in ctx.client.rest.fetch_members(ctx.guild_id):
                    if int(member.id) == int(ctx.user.id):
                        continue
                    if any(
                        int(member_role_id) == previous_role_id
                        for member_role_id in member.role_ids
                    ):
                        previous_role_is_used = True
                        break
                if not previous_role_is_used:
                    await ctx.client.rest.delete_role(
                        ctx.guild_id,
                        previous_role_id,
                    )
                    cleanup_note = (
                        "The previous color role was deleted because nobody else had it."
                    )
                else:
                    cleanup_note = (
                        "The previous role remains because another member still has it."
                    )
            else:
                cleanup_note = "The previous color role no longer existed."

        storage.set_color_role_id(ctx.guild_id, ctx.user.id, int(role.id))
        response = f"Created and assigned role `{color_code}`."
        if cleanup_note:
            response = f"{response} {cleanup_note}"
        await ctx.respond(
            response,
            ephemeral=True,
        )
