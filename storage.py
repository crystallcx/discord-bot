import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parent / "data" / "bot.sqlite3"


def initialize_database() -> None:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS birthdays (
                user_id TEXT PRIMARY KEY,
                birthday TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                content TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS reminders_user_id_idx
                ON reminders(user_id, id);
            CREATE TABLE IF NOT EXISTS color_role_assignments (
                guild_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                role_id TEXT NOT NULL,
                PRIMARY KEY (guild_id, user_id)
            );
            CREATE TABLE IF NOT EXISTS user_timezones (
                user_id TEXT PRIMARY KEY,
                timezone TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS mod_log_channels (
                guild_id TEXT PRIMARY KEY,
                channel_id TEXT NOT NULL
            );
            """
        )


def set_birthday(user_id: int, birthday: date) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            """
            INSERT INTO birthdays (user_id, birthday)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET birthday = excluded.birthday
            """,
            (str(user_id), birthday.isoformat()),
        )


def add_reminder(user_id: int, content: str) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            "INSERT INTO reminders (user_id, content) VALUES (?, ?)",
            (str(user_id), content),
        )


def get_reminders(user_id: int) -> list[str]:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        rows = connection.execute(
            "SELECT content FROM reminders WHERE user_id = ? ORDER BY id",
            (str(user_id),),
        ).fetchall()
    return [row[0] for row in rows]


def get_color_role_id(guild_id: int, user_id: int) -> int | None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        row = connection.execute(
            """
            SELECT role_id FROM color_role_assignments
            WHERE guild_id = ? AND user_id = ?
            """,
            (str(guild_id), str(user_id)),
        ).fetchone()
    return int(row[0]) if row else None


def set_color_role_id(guild_id: int, user_id: int, role_id: int) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            """
            INSERT INTO color_role_assignments (guild_id, user_id, role_id)
            VALUES (?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET role_id = excluded.role_id
            """,
            (str(guild_id), str(user_id), str(role_id)),
        )


def get_user_timezone(user_id: int) -> str | None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        row = connection.execute(
            "SELECT timezone FROM user_timezones WHERE user_id = ?",
            (str(user_id),),
        ).fetchone()
    return row[0] if row else None


def set_user_timezone(user_id: int, timezone: str) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            """
            INSERT INTO user_timezones (user_id, timezone)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET timezone = excluded.timezone
            """,
            (str(user_id), timezone),
        )


def clear_user_timezone(user_id: int) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            "DELETE FROM user_timezones WHERE user_id = ?",
            (str(user_id),),
        )


def get_mod_log_channels() -> dict[int, int]:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        rows = connection.execute(
            "SELECT guild_id, channel_id FROM mod_log_channels"
        ).fetchall()
    return {int(guild_id): int(channel_id) for guild_id, channel_id in rows}


def set_mod_log_channel(guild_id: int, channel_id: int) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            """
            INSERT INTO mod_log_channels (guild_id, channel_id)
            VALUES (?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET channel_id = excluded.channel_id
            """,
            (str(guild_id), str(channel_id)),
        )


def clear_mod_log_channel(guild_id: int) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection, connection:
        connection.execute(
            "DELETE FROM mod_log_channels WHERE guild_id = ?",
            (str(guild_id),),
        )
