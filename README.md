# Discord Bot

A Discord bot built with Hikari and Hikari Lightbulb.

Create and configure a bot at the
[Discord Developer Portal](https://discord.com/developers/applications/).

## Features

| Command | Description |
| --- | --- |
| `/ping` | Shows the bot heartbeat latency. |
| `/echo text` | Repeats the supplied text. |
| `/group subcommand` | Example slash command group and subcommand. |
| `/userinfo [user]` | Displays member, account, join, and role information for a server member. |
| `/listroles` | Lists this server's role names and IDs, privately. |
| `/colorrole color` | Creates and assigns a role named with its six-digit hex color. |
| `/announce message channel [image] [ping]` | Posts an embedded announcement to a selected text channel. |
| `/reactionroles channel roles [title] [description]` | Creates a reaction-role embed with numbered reactions for the selected roles. |
| `/setbirthday date` | Saves a birthday using the `DD/MM/YYYY` format. |
| `/reminders add reminder` | Adds a reminder for the requesting user. |
| `/reminders show` | Lists the requesting user's saved reminders. |
| `/settimezone timezone` | Sets your IANA timezone for casual time conversions. |
| `/cleartimezone` | Clears your saved timezone. |
| `/setmodlog channel` | Enables ghost-ping alerts and bundled deletion logs in a channel. |
| `/disablemodlog` | Disables ghost-ping alerts and bundled deletion logs. |
| Message context menu: **Quote This** | Creates and posts a dark quote image for the selected message. |

The bot also logs member join and leave events and prints human-authored guild
messages to the console.

Birthdays, reminders, color-role assignments, timezone preferences, and
moderation-log channel settings persist in `data/bot.sqlite3`. Reaction-role
mappings persist in `data/reaction_roles.json`. Back up the `data/` directory to
preserve this information when moving the bot.

Set a timezone with an IANA name such as `/settimezone timezone:America/New_York`.
Time-only mentions such as `around 3pm` are converted only when the author has a
saved timezone; explicit zones such as `7pm EST` are also recognized. The bot
replies with a Discord timestamp for future times, and recognizes `tomorrow` as
the following day.

Use `/setmodlog channel:#mod-log` to opt in to ghost-ping alerts and deletion
incident logs. The bot caches message details in memory only while logging is
enabled, so it can identify deleted messages; same-author deletions are grouped
for 10 seconds, with a text transcript attached when the bundle is too large
for an embed. `/disablemodlog` turns both logging features off. The selected
channel needs **View Channel**, **Send Messages**, and **Embed Links**; **Attach
Files** is needed for large deletion transcripts.

Right-click a message and choose **Apps → Quote This** to post a generated quote
image in that message's channel. The bot needs **Send Messages** and **Attach
Files** there.

For `/reactionroles`, enter comma-separated role IDs in `roles`, for example
`1583037179687604254, 234567890123456789`. Reactions are assigned in order from
1️⃣ to 🔟, and role IDs must belong to the current server. Enable Developer Mode
in Discord to copy a role ID, or use `/listroles` to see the server's role IDs.
The command accepts up to 10 roles.

`/colorrole` accepts colors such as `#5865F2` or `5865F2` and names the
role `#5865F2`. It requires the user and bot to have **Manage Roles** access,
and the bot's highest role must be above the role it creates. When used again,
the command replaces the caller's previous color role and deletes it only if
no other server member still has it. This check uses the privileged Server
Members intent, which must be enabled in the Discord Developer Portal.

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
Discord Developer Portal when using the corresponding bot features. Message
content is required to capture deleted-message text for opted-in moderation
logs and to create quote images.

## Run

```bash
source env/bin/activate
python bot.py
```

## Development auto-reload

Install the development dependencies, then run the bot under Watchdog to restart
it whenever a Python file changes:

```bash
python -m pip install -r requirements-dev.txt
watchmedo auto-restart \
  --directory=. \
  --pattern="*.py" \
  --recursive \
  --ignore-patterns=".git/*;*/.git/*;env/*;*/env/*;venv/*;*/venv/*;.venv/*;*/.venv/*" \
  -- python bot.py
```

This is intended for development; it restarts the process rather than reloading
modules in place. Stop it with `Ctrl+C`.


## Troubleshooting
### Why is some information about my messages from MessageCreateEvent unavailable?
Intents are a feature in the Discord API that allow bots to specify which events they want to receive from the Discord server. By enabling or disabling certain intents, a bot can customize the set of events it receives, which can help reduce the amount of unnecessary data the bot receives and improve its performance.

You may have not enabled the Message Content Intent. This had been a thing for bots from August 31st, 2022 onward. For more info, refer to https://support-dev.discord.com/hc/en-us/articles/4404772028055

Firstly, go to your discord developer portal. In your bot application, in the bot section, tick this to be on. (check the attached screenshot: https://i.imgur.com/8Ps9Boi.png)
Secondly, in your bot's code, add the highlighted lines:
```
bot = hikari.GatewayBot(
    token="your token",
    intents=(
        hikari.Intents.ALL_UNPRIVILEGED
        | hikari.Intents.MESSAGE_CONTENT
        | hikari.Intents.GUILD_MEMBERS
        | hikari.Intents.GUILD_MESSAGE_REACTIONS
    ),
)
```

https://www.youtube.com/watch?v=RejwzqK6dJI