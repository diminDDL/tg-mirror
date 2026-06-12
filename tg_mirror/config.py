from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib
from typing import Any


CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.toml"


@dataclass(frozen=True)
class ChannelConfig:
    channel_id: int
    display_name: str
    archive_dir: Path


@dataclass(frozen=True)
class AppConfig:
    archive_root: Path
    channels: dict[int, ChannelConfig]


def normalize_folder_name(value: str, fallback: str) -> str:
    normalized = re.sub(r"[^\w]+", "-", value.strip().lower(), flags=re.UNICODE)
    normalized = re.sub(r"_+", "-", normalized)
    normalized = normalized.strip("-")
    return normalized or fallback


def load_config(path: Path = CONFIG_PATH, archive_root: str | Path = "./archive") -> AppConfig:
    root = Path(archive_root).expanduser().resolve()
    if not path.exists():
        raise RuntimeError(
            f"Config file not found at {path}. Create it from config.example.toml."
        )

    with path.open("rb") as handle:
        document = tomllib.load(handle)

    raw_channels = document.get("channels", [])
    if isinstance(raw_channels, dict):
        raise RuntimeError("Use [[channels]] tables in config.toml, not [channels].")

    channels: dict[int, ChannelConfig] = {}
    used_dirs: dict[Path, int] = {}

    for raw in raw_channels:
        channel = _load_channel(raw, root)
        if channel.channel_id in channels:
            raise RuntimeError(f"Duplicate channel id in config: {channel.channel_id}")
        if channel.archive_dir in used_dirs:
            other = used_dirs[channel.archive_dir]
            raise RuntimeError(
                f"Channels {other} and {channel.channel_id} resolve to the same archive path: "
                f"{channel.archive_dir}"
            )
        channels[channel.channel_id] = channel
        used_dirs[channel.archive_dir] = channel.channel_id

    if not channels:
        raise RuntimeError("No [[channels]] configured in config.toml.")

    return AppConfig(archive_root=root, channels=channels)


def _load_channel(raw: Any, archive_root: Path) -> ChannelConfig:
    try:
        channel_id = int(raw["id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Every [[channels]] entry must have an integer id.") from exc

    raw_name = str(raw.get("name") or "").strip()
    display_name = raw_name or f"Channel {channel_id}"
    explicit_path = raw.get("path")

    if explicit_path:
        relative_path = Path(str(explicit_path)).expanduser()
        if relative_path.is_absolute():
            raise RuntimeError(
                f"Channel {channel_id} path must be relative to ARCHIVE_ROOT, got {explicit_path!r}."
            )
        archive_dir = (archive_root / relative_path).resolve()
    else:
        folder = normalize_folder_name(raw_name, f"channel-{abs(channel_id)}")
        archive_dir = (archive_root / folder).resolve()

    if archive_root != archive_dir and archive_root not in archive_dir.parents:
        raise RuntimeError(
            f"Channel {channel_id} path escapes ARCHIVE_ROOT: {archive_dir}"
        )

    return ChannelConfig(
        channel_id=channel_id,
        display_name=display_name,
        archive_dir=archive_dir,
    )
