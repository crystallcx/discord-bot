import hikari
import lightbulb
import storage

loader = lightbulb.Loader()


reminder_group = lightbulb.Group("reminders", "Reminder Group")


@reminder_group.register
class ShowReminders(
    lightbulb.SlashCommand,
    name="show",
    description="Show reminders",
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        user_reminders = storage.get_reminders(ctx.user.id)
        description = "\n".join(f"- {reminder}" for reminder in user_reminders)
        embed = hikari.Embed(
            title="Reminders!",
            description=description or "You have no reminders.",
        )
        await ctx.respond(embed=embed)


@reminder_group.register
class AddReminder(
    lightbulb.SlashCommand,
    name="add",
    description="Add reminder to list",
):
    reminder = lightbulb.string("reminder", "e.g. +$40 shoes")

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        reminder_text = self.reminder.strip()
        if not reminder_text:
            await ctx.respond("Reminder text cannot be empty.", ephemeral=True)
            return

        storage.add_reminder(ctx.user.id, reminder_text)
        await ctx.respond("Reminder added.", ephemeral=True)


loader.command(reminder_group)
