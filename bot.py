import os

from dotenv import load_dotenv

import hikari
import lightbulb
import storage

load_dotenv()

BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set. Add it to your environment or .env file.")

guild_id = os.environ.get("DEFAULT_ENABLED_GUILD")
default_enabled_guilds = [int(guild_id)] if guild_id else []

bot = hikari.GatewayBot(
    token=BOT_TOKEN,
    intents=(
        hikari.Intents.ALL_UNPRIVILEGED
        | hikari.Intents.GUILD_MEMBERS
        | hikari.Intents.GUILD_MESSAGE_REACTIONS
        | hikari.Intents.MESSAGE_CONTENT
    ),
)
client = lightbulb.client_from_app(
    bot,
    default_enabled_guilds=default_enabled_guilds,
)


class Ping(lightbulb.SlashCommand, name="ping", description="Says pong!"):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        await ctx.respond(f"Pong! Latency: {bot.heartbeat_latency * 1000:.2f}ms.")


group = lightbulb.Group("group", "This is a group")


@group.register
class GroupSubcommand(
    lightbulb.SlashCommand,
    name="subcommand",
    description="This is a subcommand",
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        await ctx.respond("I am a subcommand!")


client.register(Ping)
client.register(group)


@bot.listen(hikari.StartedEvent)
async def bot_started(event: hikari.StartedEvent) -> None:
    print("Bot has started")
    await client.load_extensions(
        "extensions.announcement",
        "extensions.birthday",
        "extensions.color_roles",
        "extensions.echo",
        "extensions.info",
        "extensions.moderation_logs",
        "extensions.reminder",
        "extensions.quote",
        "extensions.reaction_roles",
        "extensions.timezone",
        "extensions.status",
    )
    await client.start()


@bot.listen(hikari.MemberCreateEvent)
async def on_group_join(event: hikari.MemberCreateEvent) -> None:
    print(f"{event.member} has joined the guild.")


@bot.listen(hikari.MemberDeleteEvent)
async def on_group_remove(event: hikari.MemberDeleteEvent) -> None:
    print(f"{event.user} has left the guild.")


@bot.listen(hikari.GuildMessageCreateEvent)
async def print_message(event: hikari.GuildMessageCreateEvent) -> None:
    if event.is_human:
        print(event.content)


if __name__ == "__main__":
    storage.initialize_database()
    bot.run()


