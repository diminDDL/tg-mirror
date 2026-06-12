import asyncio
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
from tg_mirror.config import CONFIG_PATH, load_config
from tg_mirror.export import message_to_export
from tg_mirror.media import download_message_media
from tg_mirror.render import render_archive_html


load_dotenv()

TOKEN = getenv("BOT_TOKEN")
ARCHIVE_ROOT = getenv("ARCHIVE_ROOT", "./archive")
MAX_MEDIA_BYTES = int(getenv("MAX_MEDIA_BYTES", "0") or "0")

dp = Dispatcher()
archive_config = load_config(CONFIG_PATH, ARCHIVE_ROOT)
stores = {
    channel.channel_id: ArchiveStore(channel.archive_dir)
    for channel in archive_config.channels.values()
}
locks = defaultdict(asyncio.Lock)


@dp.channel_post()
async def channel_post_handler(message: Message, bot: Bot) -> None:
    await archive_message(message, bot)


@dp.edited_channel_post()
async def edited_channel_post_handler(message: Message, bot: Bot) -> None:
    await archive_message(message, bot)


async def archive_message(message: Message, bot: Bot) -> None:
    chat = message.chat
    channel = archive_config.channels.get(chat.id)
    if channel is None:
        logging.info("Ignoring post from unconfigured channel %s", chat.id)
        return

    store = stores[channel.channel_id]
    async with locks[channel.channel_id]:
        archive = store.load(channel.display_name)
        media = await download_message_media(bot, message, store.root, MAX_MEDIA_BYTES)
        export_message = message_to_export(message, channel, media)
        archive.upsert_message(export_message)
        store.save(archive)
        render_archive_html(archive, store.root / "messages.html")
        logging.info("Archived message %s from %s", message.message_id, channel.display_name)


async def main() -> None:
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")

    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
