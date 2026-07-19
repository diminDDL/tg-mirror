import asyncio
import json
import logging
import sys
from collections import defaultdict
from os import getenv

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Message
from dotenv import load_dotenv

from tg_mirror.archive import ArchiveStore
from tg_mirror.config import CONFIG_PATH, AppConfig, ConfigError, load_config
from tg_mirror.export import message_to_export
from tg_mirror.media import download_message_media
from tg_mirror.render import render_archive_html


load_dotenv()

TOKEN = getenv("BOT_TOKEN")
ARCHIVE_ROOT = getenv("ARCHIVE_ROOT", "./archive")
MAX_MEDIA_BYTES = getenv("MAX_MEDIA_BYTES", "0") or "0"

dp = Dispatcher()
archive_config: AppConfig | None = None
stores: dict[int, ArchiveStore] = {}
max_media_bytes = 0
locks = defaultdict(asyncio.Lock)


@dp.channel_post()
async def channel_post_handler(message: Message, bot: Bot) -> None:
    await archive_message(message, bot)


@dp.edited_channel_post()
async def edited_channel_post_handler(message: Message, bot: Bot) -> None:
    await archive_message(message, bot)


async def archive_message(message: Message, bot: Bot) -> None:
    if archive_config is None:
        logging.error("Ignoring update because archive config is not loaded.")
        return

    chat = message.chat
    channel = archive_config.channels.get(chat.id)
    if channel is None:
        logging.warning(
            "Observed post from unconfigured channel: id=%s title=%r username=%r. "
            "Add it to config.toml as: [[channels]] id = %s name = %s",
            chat.id,
            getattr(chat, "title", None),
            getattr(chat, "username", None),
            chat.id,
            _toml_string(_suggest_channel_name(chat)),
        )
        return

    store = stores[channel.channel_id]
    async with locks[channel.channel_id]:
        archive = store.load(channel.display_name)
        media = await download_message_media(bot, message, store.root, max_media_bytes)
        export_message = message_to_export(message, channel, media)
        archive.upsert_message(export_message)
        store.save(archive)
        render_archive_html(archive, store.root / "messages.html")
        logging.info("Archived message %s from %s", message.message_id, channel.display_name)


async def main() -> None:
    global archive_config, stores, max_media_bytes

    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")

    try:
        max_media_bytes = int(MAX_MEDIA_BYTES)
    except ValueError:
        logging.error("Config error: MAX_MEDIA_BYTES must be an integer byte count, got %r.", MAX_MEDIA_BYTES)
        return

    try:
        archive_config = load_config(CONFIG_PATH, ARCHIVE_ROOT)
    except ConfigError as exc:
        logging.error("Config error: %s", exc)
        return

    stores = {
        channel.channel_id: ArchiveStore(channel.archive_dir)
        for channel in archive_config.channels.values()
    }
    logging.info("Loaded %s configured channel(s).", len(archive_config.channels))

    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)


def _suggest_channel_name(chat: object) -> str:
    return str(getattr(chat, "title", None) or getattr(chat, "username", None) or f"Channel {chat.id}")


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s:%(name)s:%(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    asyncio.run(main())
