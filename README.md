# Discord Bot

A Discord bot built with Hikari and Hikari Lightbulb.

Create and configure a bot at the
[Discord Developer Portal](https://discord.com/developers/applications/).

## Features

| Command | Description |
| --- | --- |
| `/ping` | Shows the bot heartbeat latency. |
| `/add num1 num2` | Adds two integers and responds with the result. |
| `/echo text` | Repeats the supplied text. |
| `/group subcommand` | Example slash command group and subcommand. |
| `/userinfo [user]` | Displays member, account, join, and role information for a server member. |
| `/announce message channel [image] [ping]` | Posts an embedded announcement to a selected text channel. |
| `/reactionroles channel [title] [description] emoji1 role1 ...` | Creates an embed where reactions grant and remove the matching roles. Supports up to five emoji-role pairs. |
| `/setbirthday date` | Saves a birthday using the `DD/MM/YYYY` format. |
| `/reminders add reminder` | Adds a reminder for the requesting user. |
| `/reminders show` | Lists the requesting user's saved reminders. |

The bot also logs member join and leave events and prints human-authored guild
messages to the console.

> Birthdays and reminders are stored in memory and reset when the bot restarts.

## Setup

1. Use Python 3.10.
2. Create a virtual environment:

   ```bash
   python3 -m venv env
   source env/bin/activate
   ```

3. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Create a `.env` file:

   ```dotenv
   BOT_TOKEN=your_discord_bot_token
   DEFAULT_ENABLED_GUILD=your_guild_id
   ```

   `DEFAULT_ENABLED_GUILD` is optional. When set, slash commands are registered
   only for that guild, which makes command updates faster during development.

Enable the **Server Members Intent** and **Message Content Intent** in the
Discord Developer Portal when using the corresponding bot features.

## Run

```bash
source env/bin/activate
python bot.py
```


## Troubleshooting
### Why is some information about my messages from MessageCreateEvent unavailable?
Intents are a feature in the Discord API that allow bots to specify which events they want to receive from the Discord server. By enabling or disabling certain intents, a bot can customize the set of events it receives, which can help reduce the amount of unnecessary data the bot receives and improve its performance.

You may have not enabled the Message Content Intent. This had been a thing for bots from August 31st, 2022 onward. For more info, refer to https://support-dev.discord.com/hc/en-us/articles/4404772028055

Firstly, go to your discord developer portal. In your bot application, in the bot section, tick this to be on. (check the attached screenshot: https://i.imgur.com/8Ps9Boi.png)
Secondly, in your bot's code, add the highlighted lines:
```
bot = hikari.GatewayBot( # or lightbulb.BotApp
    "your token",
    intents=hikari.Intents.ALL_UNPRIVILEGED | hikari.Intents.MESSAGE_CONTENT # Add this line
)
```
