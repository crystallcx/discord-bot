import asyncio
import io
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import hikari
from PIL import Image

import storage
from extensions import moderation_logs, quote
from extensions.timezone import time_mention_timestamp


class TimezoneConversionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

    def test_time_only_mention_uses_saved_timezone(self) -> None:
        timestamp = time_mention_timestamp(
            "Let's meet around 3pm",
            "America/New_York",
            now=self.now,
        )

        self.assertEqual(
            timestamp,
            int(datetime(2026, 1, 1, 15, 0, tzinfo=ZoneInfo("America/New_York")).timestamp()),
        )

    def test_explicit_zone_works_without_a_saved_timezone(self) -> None:
        timestamp = time_mention_timestamp("Let's meet at 7pm EST", None, now=self.now)

        self.assertEqual(
            timestamp,
            int(datetime(2026, 1, 2, 0, 0, tzinfo=timezone.utc).timestamp()),
        )

    def test_time_only_mention_needs_a_saved_timezone(self) -> None:
        self.assertIsNone(time_mention_timestamp("around 3pm", None, now=self.now))

    def test_past_times_are_not_converted(self) -> None:
        self.assertIsNone(
            time_mention_timestamp(
                "around 6am",
                "America/New_York",
                now=self.now,
            )
        )

    def test_tomorrow_mention_uses_the_next_local_day(self) -> None:
        timestamp = time_mention_timestamp(
            "tomorrow at 8am",
            "America/New_York",
            now=self.now,
        )

        self.assertEqual(
            timestamp,
            int(datetime(2026, 1, 2, 8, 0, tzinfo=ZoneInfo("America/New_York")).timestamp()),
        )


class ModerationLogTests(unittest.IsolatedAsyncioTestCase):
    def test_snapshot_marks_deleted_mentions_as_ghost_pings(self) -> None:
        message = SimpleNamespace(
            id=123,
            channel_id=456,
            guild_id=789,
            author=SimpleNamespace(id=111, username="member", is_bot=False),
            content="hello <@222>",
            timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
            user_mentions={222: object()},
            role_mention_ids=[],
            mentions_everyone=False,
        )

        snapshot = moderation_logs._snapshot_message(message)

        self.assertIsNotNone(snapshot)
        self.assertTrue(snapshot.is_ghost_ping)
        self.assertEqual(snapshot.user_mention_ids, (222,))

    async def test_same_author_deletions_are_bundled(self) -> None:
        class FakeRest:
            def __init__(self) -> None:
                self.messages: list[dict[str, object]] = []

            async def create_message(self, **kwargs: object) -> None:
                self.messages.append(kwargs)

        rest = FakeRest()
        app = SimpleNamespace(rest=rest)
        now = datetime.now(timezone.utc)
        first = moderation_logs.CachedMessage(
            guild_id=700,
            channel_id=800,
            message_id=1,
            author_id=900,
            author_name="member",
            content="first",
            timestamp=now,
            user_mention_ids=(),
            role_mention_ids=(),
            mentions_everyone=False,
        )
        second = moderation_logs.CachedMessage(
            guild_id=700,
            channel_id=800,
            message_id=2,
            author_id=900,
            author_name="member",
            content="second",
            timestamp=now,
            user_mention_ids=(),
            role_mention_ids=(),
            mentions_everyone=False,
        )

        with (
            patch.dict(moderation_logs.mod_log_channels, {700: 1000}),
            patch.object(moderation_logs, "BUNDLE_WINDOW_SECONDS", 0.01),
        ):
            moderation_logs._record_deleted_message(app, first)
            moderation_logs._record_deleted_message(app, second)
            await asyncio.sleep(0.03)

        self.assertEqual(len(rest.messages), 1)
        self.assertEqual(rest.messages[0]["embed"].title, "Deleted messages (2)")

    async def test_large_deletion_bundle_attaches_a_transcript(self) -> None:
        class FakeRest:
            def __init__(self) -> None:
                self.message: dict[str, object] | None = None

            async def create_message(self, **kwargs: object) -> None:
                self.message = kwargs

        rest = FakeRest()
        app = SimpleNamespace(rest=rest)
        timestamp = datetime.now(timezone.utc)
        messages = [
            moderation_logs.CachedMessage(
                guild_id=701,
                channel_id=801,
                message_id=message_id,
                author_id=901,
                author_name="member",
                content="x" * 1900,
                timestamp=timestamp,
                user_mention_ids=(),
                role_mention_ids=(),
                mentions_everyone=False,
            )
            for message_id in (3, 4)
        ]

        with patch.dict(moderation_logs.mod_log_channels, {701: 1001}):
            await moderation_logs._send_deletion_bundle(app, messages)

        self.assertIsNotNone(rest.message)
        self.assertIsNot(rest.message["attachment"], hikari.UNDEFINED)


class QuoteRenderingTests(unittest.TestCase):
    def test_quote_renderer_creates_a_sized_png(self) -> None:
        avatar = io.BytesIO()
        Image.new("RGB", (32, 32), "#5865F2").save(avatar, format="PNG")

        result = quote.render_quote(
            avatar_data=avatar.getvalue(),
            author_name="Example User",
            content="A short message to quote.",
            timestamp="Jan 01, 2026 at 12:00 PM UTC",
            channel_id=123456,
        )

        with Image.open(io.BytesIO(result)) as rendered:
            self.assertEqual(rendered.format, "PNG")
            self.assertEqual(rendered.size, quote.CANVAS_SIZE)


class StorageFeatureTests(unittest.TestCase):
    def test_timezone_and_mod_log_preferences_persist(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "bot.sqlite3"
            with patch.object(storage, "DATABASE_PATH", database_path):
                storage.initialize_database()
                storage.set_user_timezone(111, "Europe/London")
                storage.set_mod_log_channel(222, 333)

                self.assertEqual(storage.get_user_timezone(111), "Europe/London")
                self.assertEqual(storage.get_mod_log_channels(), {222: 333})

                storage.clear_user_timezone(111)
                storage.clear_mod_log_channel(222)
                self.assertIsNone(storage.get_user_timezone(111))
                self.assertEqual(storage.get_mod_log_channels(), {})


if __name__ == "__main__":
    unittest.main()
