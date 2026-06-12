from __future__ import annotations

from pathlib import Path
import re
from typing import Any


MEDIA_DIRS = {
    "photo": "photos",
    "video": "video_files",
    "animation": "video_files",
    "document": "files",
    "sticker": "stickers",
}


async def download_message_media(bot: Any, message: Any, archive_root: Path) -> dict[str, Any]:
    media = _pick_media(message)
    if media is None:
        return {}

    kind, item = media
    file_id = getattr(item, "file_id", None)
    if not file_id:
        return {}

    file_name = _media_file_name(kind, item, message)
    relative_path = Path(MEDIA_DIRS[kind]) / file_name
    destination = archive_root / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)

    telegram_file = await bot.get_file(file_id)
    await bot.download_file(telegram_file.file_path, destination)

    result: dict[str, Any] = {}
    _add_media_json(result, kind, item, relative_path)
    await _download_thumbnail(bot, item, archive_root, relative_path, result)
    return result


def _pick_media(message: Any) -> tuple[str, Any] | None:
    photos = getattr(message, "photo", None)
    if photos:
        return "photo", list(photos)[-1]
    for kind in ("video", "animation", "document", "sticker"):
        item = getattr(message, kind, None)
        if item is not None:
            return kind, item
    return None


def _media_file_name(kind: str, item: Any, message: Any) -> str:
    stamp = message.date.strftime("%d-%m-%Y_%H-%M-%S")
    if kind == "document" and getattr(item, "file_name", None):
        return sanitize_file_name(item.file_name)

    extension = _extension(kind, item)
    prefix = "photo" if kind == "photo" else ("animation" if kind == "animation" else kind)
    return f"{prefix}_{message.message_id}@{stamp}{extension}"


def _extension(kind: str, item: Any) -> str:
    file_name = getattr(item, "file_name", None)
    if file_name and "." in file_name:
        return "." + sanitize_file_name(file_name).rsplit(".", 1)[-1]
    mime_type = str(getattr(item, "mime_type", "") or "")
    if kind == "photo":
        return ".jpg"
    if kind == "sticker":
        return ".webp"
    if mime_type == "video/mp4":
        return ".mp4"
    if mime_type == "image/gif":
        return ".gif"
    if "/" in mime_type:
        return "." + sanitize_file_name(mime_type.rsplit("/", 1)[-1])
    return ".bin"


def sanitize_file_name(value: str) -> str:
    value = value.strip().replace("/", "_").replace("\\", "_")
    value = re.sub(r"[\x00-\x1f]+", "", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" .") or "file"


def _add_media_json(result: dict[str, Any], kind: str, item: Any, relative_path: Path) -> None:
    path = relative_path.as_posix()
    file_size = getattr(item, "file_size", None)
    width = getattr(item, "width", None)
    height = getattr(item, "height", None)

    if kind == "photo":
        result["photo"] = path
        if file_size is not None:
            result["photo_file_size"] = int(file_size)
    else:
        result["file"] = path
        result["media_type"] = kind
        if getattr(item, "file_name", None):
            result["file_name"] = item.file_name
        if getattr(item, "mime_type", None):
            result["mime_type"] = item.mime_type
        if file_size is not None:
            result["file_size"] = int(file_size)
        if getattr(item, "duration", None) is not None:
            result["duration_seconds"] = int(item.duration)
        if kind == "sticker" and getattr(item, "emoji", None):
            result["sticker_emoji"] = item.emoji

    if width is not None:
        result["width"] = int(width)
    if height is not None:
        result["height"] = int(height)


async def _download_thumbnail(
    bot: Any,
    item: Any,
    archive_root: Path,
    relative_path: Path,
    result: dict[str, Any],
) -> None:
    thumbnail = getattr(item, "thumbnail", None) or getattr(item, "thumb", None)
    if thumbnail is None or getattr(thumbnail, "file_id", None) is None:
        return

    thumb_relative = Path(relative_path.as_posix() + "_thumb.jpg")
    destination = archive_root / thumb_relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    telegram_file = await bot.get_file(thumbnail.file_id)
    await bot.download_file(telegram_file.file_path, destination)
    result["thumbnail"] = thumb_relative.as_posix()
    if getattr(thumbnail, "file_size", None) is not None:
        result["thumbnail_file_size"] = int(thumbnail.file_size)
