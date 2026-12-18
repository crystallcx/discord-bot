import asyncio
import io
import logging
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import aiohttp
import hikari
import lightbulb
from PIL import Image, ImageDraw, ImageFont, ImageOps


loader = lightbulb.Loader()
logger = logging.getLogger(__name__)

CANVAS_SIZE = (1200, 675)
AVATAR_SIZE = 96
MAX_AVATAR_BYTES = 4 * 1024 * 1024
ALLOWED_AVATAR_HOSTS = {
    "cdn.discordapp.com",
    "cdn.discordapp.net",
    "media.discordapp.net",
}


class AvatarDownloadError(Exception):
    pass


def _avatar_url_with_size(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_AVATAR_HOSTS:
        raise AvatarDownloadError("Avatar URL is not on a Discord CDN host.")
    query = dict(parse_qsl(parts.query))
    query["size"] = "128"
    return urlunsplit(parts._replace(query=urlencode(query)))


async def _download_avatar(url: str) -> bytes:
    url = _avatar_url_with_size(url)
    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as response:
            response.raise_for_status()
            content = await response.content.read(MAX_AVATAR_BYTES + 1)
            if len(content) > MAX_AVATAR_BYTES:
                raise AvatarDownloadError("Avatar image exceeds the download size limit.")
            return content


def _load_font(size: int, *, bold: bool = False) -> ImageFont.ImageFont:
    names = (
        ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf")
        if bold
        else ("DejaVuSans.ttf", "Arial.ttf", "arial.ttf")
    )
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue

    paths = (
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",)
        if bold
        else ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",)
    )
    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _renderable_text(text: str, font: ImageFont.ImageFont) -> str:
    try:
        font.getbbox(text)
    except UnicodeEncodeError:
        return text.encode("ascii", "replace").decode("ascii")
    return text


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue

        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if draw.textlength(candidate, font=font) <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = word
        if current:
            lines.append(current)
    return lines


def render_quote(
    *,
    avatar_data: bytes,
    author_name: str,
    content: str,
    timestamp: str,
    channel_id: int,
) -> bytes:
    canvas = Image.new("RGB", CANVAS_SIZE, "#171923")
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((50, 50, 1150, 625), radius=28, fill="#222633")
    draw.rounded_rectangle((50, 50, 62, 625), radius=6, fill="#5865F2")

    with Image.open(io.BytesIO(avatar_data)) as source_avatar:
        avatar = ImageOps.fit(
            source_avatar.convert("RGB"),
            (AVATAR_SIZE, AVATAR_SIZE),
            method=Image.Resampling.LANCZOS,
        )
    avatar_mask = Image.new("L", (AVATAR_SIZE, AVATAR_SIZE), 0)
    ImageDraw.Draw(avatar_mask).ellipse((0, 0, AVATAR_SIZE - 1, AVATAR_SIZE - 1), fill=255)
    canvas.paste(avatar, (100, 100), avatar_mask)

    name_font = _load_font(30, bold=True)
    meta_font = _load_font(18)
    body_font = _load_font(29)
    name = _renderable_text(author_name[:40], name_font)
    timestamp_text = _renderable_text(timestamp, meta_font)
    draw.text((220, 104), name, font=name_font, fill="#F4F5F7")
    draw.text((222, 150), timestamp_text, font=meta_font, fill="#A8ADBA")
    draw.line((100, 220, 1100, 220), fill="#383E4D", width=2)

    content = content.strip() or "[No text content]"
    content = _renderable_text(content, body_font)
    lines = _wrap_text(draw, content, body_font, 1000)
    max_lines = 8
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" .") + "..."
    for index, line in enumerate(lines):
        draw.text(
            (105, 255 + index * 43),
            line,
            font=body_font,
            fill="#E8EAF0",
        )

    footer_font = _load_font(16)
    draw.text(
        (105, 572),
        f"QUOTED FROM CHANNEL {channel_id}",
        font=footer_font,
        fill="#858B9A",
    )

    output = io.BytesIO()
    canvas.save(output, format="PNG", optimize=True)
    return output.getvalue()


@loader.command
class QuoteThis(
    lightbulb.MessageCommand,
    name="Quote This",
    description="Create a shareable image from this message.",
):
    @lightbulb.invoke
    async def invoke(self, ctx: lightbulb.Context) -> None:
        message = self.target
        await ctx.defer(ephemeral=True)
        try:
            avatar_data = await _download_avatar(str(message.author.display_avatar_url))
            image_data = await asyncio.to_thread(
                render_quote,
                avatar_data=avatar_data,
                author_name=getattr(
                    message.member,
                    "display_name",
                    message.author.username,
                ),
                content=message.content or "",
                timestamp=message.timestamp.strftime("%b %d, %Y at %I:%M %p UTC"),
                channel_id=int(message.channel_id),
            )
        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
            AvatarDownloadError,
            OSError,
        ):
            logger.exception("Could not create quote image for message %s", message.id)
            await ctx.respond(
                "Could not retrieve or process the message author's avatar.",
                ephemeral=True,
            )
            return

        try:
            await ctx.client.rest.create_message(
                channel=message.channel_id,
                attachment=hikari.Bytes(image_data, "quote.png"),
                mentions_everyone=False,
                user_mentions=False,
                role_mentions=False,
            )
        except hikari.HTTPError:
            logger.exception("Could not post quote image for message %s", message.id)
            await ctx.respond(
                "Could not post the quote image. Check that the bot can send messages "
                "and attachments in the source channel.",
                ephemeral=True,
            )
            return

        await ctx.respond(
            f"Quote image posted in <#{message.channel_id}>.",
            ephemeral=True,
        )
