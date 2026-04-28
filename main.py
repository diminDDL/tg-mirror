import asyncio
import logging
import sys
import tomlkit
from tomlkit.toml_document import TOMLDocument
from tomlkit.items import Table
from os import getenv, path
from dotenv import load_dotenv


from aiogram import Bot, Dispatcher, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

load_dotenv()

# Bot token can be obtained via https://t.me/BotFather
TOKEN = getenv("BOT_TOKEN")
CONF_PATH = path.join(path.dirname(__file__), "config.toml")

if not TOKEN:
    raise RuntimeError("Failed tp load bot token from .env file. Please make sure that BOT_TOKEN variable is set.")

config = None
admin_list = []
channel_list = []
bot_id = None

if not path.exists(CONF_PATH):
    with open(CONF_PATH, "wb") as conf_file:
        print(f"Config file not found, creating new one at {CONF_PATH}")
        conf_file.write(tomlkit.dumps({
            "admin": {
                "user_ids": []
            },
            "channels": {
                "ids": []
            }
        }).encode("utf-8"))
else:
    with open(CONF_PATH, "rb") as conf_file:
        config = tomlkit.loads(conf_file.read().decode("utf-8"))
        admin = config.get("admin")
        if admin is not None:
            admin_list = admin.get("user_ids", [])
        channels = config.get("channels")
        if channels is not None:
            channel_list = channels.get("ids", [])
        

# All handlers should be attached to the Router (or Dispatcher)
dp = Dispatcher()

def is_admin(user_id: int, admin_list: list) -> bool:
    if config is None:
        return False
    return user_id in admin_list

async def admin_check(message: Message) -> bool:
    if message.from_user is None:
        return False
    
    if not is_admin(message.from_user.id, admin_list):
        return  False   # Just ignore anyone who is not an admin of the bot
        await message.answer("You are not an admin of this bot!")
        return
    
    return True

def set_channel_ids(config: TOMLDocument, channel_list: list[int]) -> None:
    channels = config["channels"]

    if not isinstance(channels, Table):
        raise TypeError("config['channels'] must be a TOML table")

    channels["ids"] = channel_list

@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    """
    This handler receives messages with `/start` command
    """
    if not await admin_check(message):
        return

    await message.answer("Welcome to the bot! You can use /list command to see which channels the bot has access to and can mirror messages from them.")

@dp.message(Command("list"))
async def command_list_handler(message: Message) -> None:
    """
    This method lists the channels the bot has access to and can mirror messages from them
    """
    if not await admin_check(message):
        return

    if len(channel_list) == 0:
        await message.answer("The bot doesn't know any channels yet. Please add it to the channel and forward any message from it to the bot so it can learn about the channel.")
        return
    
@dp.message()
async def message_handler(message: Message) -> None:
    """
    Only look at forwards, and check if we are in the channel list, if so add to the list of channels.
    """
    if not await admin_check(message):
        return

    message_forward_from_chat = message.forward_from_chat
    if message_forward_from_chat is None:
        return

    if bot_id is None:
        return    
    print(f"Bot ID: {bot_id}")


    our_bot_member = message_forward_from_chat.get_member(bot_id)  # Check if the bot is a member of the channel, if not it will raise an error and we will ignore this message
    channel_title = message_forward_from_chat.title
    we_admin = False
    if(channel_title is not None):
        ret = message_forward_from_chat.set_title(channel_title[:-1] + "_") # Try to change the channel title to check if we are an admin, if we are not an admin it will fail and we will ignore this message
        print(f"Set title result: {ret}")
        
        if(ret.title is not None and ret.title.endswith("_")):
            we_admin = True
            # Revert the title change
            message_forward_from_chat.set_title(channel_title)
        else:
            print("Failed to change the channel title, probably not an admin")
    # by definition a bot needs to be an admin in a channel
    
    print(f"Bot member id in the channel: {our_bot_member.user_id}")
    channel_id = our_bot_member.chat_id # Get the ID from ourselves to make sure we are part of the channel
    # Check if the channel is not in the list and we are a member of the channel
    if our_bot_member.user_id == bot_id:
        if channel_id not in channel_list: 
            channel_list.append(channel_id)
            if config is not None:
                set_channel_ids(config, channel_list)
                with open(CONF_PATH, "wb") as conf_file:
                    conf_file.write(tomlkit.dumps(config).encode("utf-8"))
            if message_forward_from_chat.title is not None:
                await message.answer(f"Channel {html.quote(message_forward_from_chat.title)} added to the list of channels to mirror messages from!")
        else:
            await message.answer("This channel is already in the list of channels to mirror messages from!")
    else:
        await message.answer("The bot is not a member of the channel from which the message was forwarded. Please add the bot to the channel and forward any message from it to the bot so it can learn about the channel.")
    return
    
    try:
        # Send a copy of the received message
        await message.send_copy(chat_id=message.chat.id)
    except TypeError:
        # But not all the types is supported to be copied so need to handle it
        await message.answer("Nice try!")


async def main() -> None:
    if TOKEN is None:
        raise RuntimeError("Failed to load bot token from .env file. Please make sure that BOT_TOKEN variable is set.")
    # Initialize Bot instance with default bot properties which will be passed to all API calls
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    global bot_id
    bot_id = (await bot.get_me()).id
    # And the run events dispatching
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
