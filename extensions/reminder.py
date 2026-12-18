import hikari
import lightbulb
plugin = lightbulb.Plugin('reminders')
reminders = {}

def load(bot):
    bot.add_plugin(plugin)

@plugin.command
@lightbulb.command('reminders', 'Reminder Group')
@lightbulb.implements(lightbulb.SlashCommandGroup)
async def reminders(ctx):
    pass #do nothing

# subcommand of my_group
@reminders.child
@lightbulb.command('show', 'Show reminders')
@lightbulb.implements(lightbulb.SlashSubCommand)
async def show_reminders(ctx: lightbulb.SlashContext) -> None:
    user_reminders = reminders.get(ctx.author.id, [])
    description = "\n".join(f"- {reminder}" for reminder in user_reminders)
    embed = hikari.Embed(
        title="Reminders!",
        description=description or "You have no reminders.",
    )
    await ctx.respond(embed)

# subcommand of my_group
@reminders.child
@lightbulb.option('reminder', 'e.g. +$40 shoes', type = str)
@lightbulb.command('add', 'Add reminder to list', pass_options=True)
@lightbulb.implements(lightbulb.SlashSubCommand)
async def add_reminder(ctx: lightbulb.SlashContext, reminder: str) -> None:
    reminder = reminder.strip()
    if not reminder:
        await ctx.respond("Reminder text cannot be empty.")
        return
    reminders.setdefault(ctx.author.id, []).append(reminder)
    await ctx.respond("Reminder added.")
