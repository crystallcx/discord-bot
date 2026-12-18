import datetime

import lightbulb
import storage

loader = lightbulb.Loader()


@loader.command
class SetBirthday(
    lightbulb.SlashCommand,
    name="setbirthday",
    description="Set your birthday",
):
    date = lightbulb.string("date", "Enter your birthday as DD/MM/YYYY.")

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        try:
            birthday = datetime.datetime.strptime(self.date, "%d/%m/%Y").date()
        except ValueError:
            await ctx.respond(
                "Invalid date format. Please use the format 'DD/MM/YYYY'.",
                ephemeral=True,
            )
            return

        storage.set_birthday(ctx.user.id, birthday)
        await ctx.respond("Got it, I'll remember your birthday!", ephemeral=True)