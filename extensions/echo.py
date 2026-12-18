import lightbulb

loader = lightbulb.Loader()


@loader.command
class Echo(lightbulb.SlashCommand, name="echo", description="Repeats the given text"):
    text = lightbulb.string("text", "Text to repeat.")

    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        print(ctx.__dir__())
        await ctx.respond(self.text)