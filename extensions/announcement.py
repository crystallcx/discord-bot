import hikari
import lightbulb

loader = lightbulb.Loader()


@loader.command
class Announce(
    lightbulb.SlashCommand,
    name="announce",
    description="Make an announcement!",
):
    message = lightbulb.string("message", "The message to announce.")
    channel = lightbulb.channel(
        "channel",
        "Channel to post announcement to.",
        channel_types=[
            hikari.ChannelType.GUILD_TEXT,
            hikari.ChannelType.GUILD_NEWS,
            hikari.ChannelType.GUILD_PUBLIC_THREAD,
            hikari.ChannelType.GUILD_PRIVATE_THREAD,
        ],
    )
    image = lightbulb.attachment("image", "Announcement attachment.", default=None)
    ping = lightbulb.role("ping", "Role to ping with announcement.", default=None)

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        await ctx.defer(ephemeral=True)
        embed = hikari.Embed(title="Announcement!", description=self.message)
        if self.image:
            embed.set_image(self.image.url)
        await ctx.client.rest.create_message(
            channel=self.channel.id,
            content=self.ping.mention if self.ping else hikari.UNDEFINED,
            embed=embed,
            role_mentions=True,
        )
        await ctx.respond(
            f"Announcement posted to <#{self.channel.id}>!",
            ephemeral=True,
        )