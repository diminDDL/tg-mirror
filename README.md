# tg-mirror

`tg-mirror` keeps an export-like backup of new Telegram channel posts using a bot account.

Important limitation: Telegram bots cannot read old channel history. Create the initial historical export yourself with Telegram Desktop, keep that export untouched, and use this bot to archive new posts into a separate folder from the point where the bot is added to the channel.

## What It Writes

For each configured channel, the bot creates one archive folder under `ARCHIVE_ROOT`.

Each channel archive contains:

- `result.json` as the canonical Telegram-export-like data.
- `messages.html` as a browseable static HTML view regenerated from `result.json`.
- Media folders such as `photos/`, `video_files/`, `files/`, and `stickers/`.

The channel folder is resolved from `config.toml`:

- `path` wins when explicitly configured.
- Otherwise the configured channel `name` is normalized to lowercase kebab-case.
- Empty normalized names fall back to `channel-<id>`.

## Setup

1. Create a virtual environment and install dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Create the environment file:

```bash
cp .env.example .env
nano .env
```

Set `BOT_TOKEN` to the token from BotFather. `ARCHIVE_ROOT` is optional and defaults to `./archive`.

3. Create the channel config:

```bash
cp config.example.toml config.toml
nano config.toml
```

Example:

```toml
[[channels]]
id = -1001234567890
name = "Meme Channel!"

[[channels]]
id = -1009876543210
name = "Another Channel"
path = "manually-chosen-folder"
```

Channel IDs must match the channel IDs Telegram sends to the bot. Add the bot to the channel first, then use Telegram logs or a temporary debug run if you need to discover the ID.

4. Run the bot:

```bash
source .env
python main.py
```

## Docker Compose

The bot can also run with Docker Compose while keeping the archive on the host:

```bash
mkdir -p archive
docker compose up --build
```

Compose uses:

- `.env` for `BOT_TOKEN`.
- `./config.toml` mounted read-only at `/app/config.toml`.
- `./archive` bind-mounted at `/archive`.
- `ARCHIVE_ROOT=/archive` inside the container.
- The container runs as `${UID:-1000}:${GID:-1000}` to avoid root-owned archive files on typical Linux hosts.

The local `./archive` folder remains outside Docker and can be backed up, browsed, or bind-mounted elsewhere later.

## Supported Content

The bot archives text, captions, photos, videos, animations/GIFs, documents, stickers, forwards when Telegram exposes the metadata, replies, edits, and media group IDs. Unsupported message features should still appear as a message entry in `result.json` and `messages.html` instead of stopping the archive.
