from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
import os
import tempfile
from typing import Any


@dataclass
class Archive:
    name: str
    channel_id: int | None
    messages: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any], fallback_name: str) -> "Archive":
        raw_id = data.get("id")
        channel_id = int(raw_id) if raw_id is not None else None
        messages = data.get("messages")
        if not isinstance(messages, list):
            messages = []
        return cls(
            name=str(data.get("name") or fallback_name),
            channel_id=channel_id,
            messages=messages,
        )

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "type": "public_channel",
        }
        if self.channel_id is not None:
            data["id"] = self.channel_id
        data["messages"] = self.messages
        return data

    def upsert_message(self, message: dict[str, Any]) -> None:
        message_id = message["id"]
        for index, existing in enumerate(self.messages):
            if existing.get("id") == message_id:
                self.messages[index] = message
                break
        else:
            self.messages.append(message)
        self.messages.sort(key=lambda item: int(item.get("id", 0)))
        if self.channel_id is None:
            from_id = str(message.get("from_id", ""))
            if from_id.startswith("channel"):
                self.channel_id = int(from_id.removeprefix("channel"))


class ArchiveStore:
    def __init__(self, root: Path):
        self.root = root
        self.result_path = root / "result.json"

    def load(self, fallback_name: str) -> Archive:
        if not self.result_path.exists():
            return Archive(name=fallback_name, channel_id=None)

        with self.result_path.open("rb") as handle:
            return Archive.from_dict(json.loads(handle.read().decode("utf-8")), fallback_name)

    def save(self, archive: Archive) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        write_json_atomic(self.result_path, archive.to_dict())


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.write(b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        finally:
            raise
