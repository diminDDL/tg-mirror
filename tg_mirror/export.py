from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from tg_mirror.config import ChannelConfig


def message_to_export(
    message: Any,
    channel: ChannelConfig,
    media: dict[str, Any] | None = None,
) -> dict[str, Any]:
    media = media or {}
    text = _message_text(message)
    message_date = _as_datetime(message.date)
    exported: dict[str, Any] = {
        "id": int(message.message_id),
        "type": "message",
        "date": _format_datetime(message_date),
        "date_unixtime": str(int(message_date.timestamp())),
        "from": channel.display_name,
        "from_id": f"channel{channel.channel_id}",
        "text": _export_text(text, _message_entities(message)),
        "text_entities": _export_text_entities(text, _message_entities(message)),
    }

    if getattr(message, "edit_date", None):
        edit_date = _as_datetime(message.edit_date)
        exported["edited"] = _format_datetime(edit_date)
        exported["edited_unixtime"] = str(int(edit_date.timestamp()))

    if getattr(message, "author_signature", None):
        exported["author"] = message.author_signature

    reply = getattr(message, "reply_to_message", None)
    if reply is not None and getattr(reply, "message_id", None) is not None:
        exported["reply_to_message_id"] = int(reply.message_id)

    media_group_id = getattr(message, "media_group_id", None)
    if media_group_id:
        exported["media_group_id"] = str(media_group_id)

    exported.update(_forward_fields(message))
    unsupported = _unsupported_features(message)
    if unsupported:
        exported["unsupported_media"] = unsupported
    exported.update(media)
    return exported


def _message_text(message: Any) -> str:
    return getattr(message, "text", None) or getattr(message, "caption", None) or ""


def _message_entities(message: Any) -> list[Any]:
    entities = getattr(message, "entities", None) or getattr(message, "caption_entities", None)
    return list(entities or [])


def _as_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    raise TypeError(f"Expected datetime or Unix timestamp, got {type(value).__name__}")


def _format_datetime(value: datetime) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.isoformat(timespec="seconds")


def _export_text(text: str, entities: list[Any]) -> str | list[Any]:
    if not text or not entities:
        return text
    chunks: list[Any] = []
    position = 0
    for entity in sorted(entities, key=lambda item: int(getattr(item, "offset", 0))):
        offset = int(getattr(entity, "offset", 0))
        length = int(getattr(entity, "length", 0))
        if offset > position:
            chunks.append(text[position:offset])
        chunks.append(_entity_export(entity, _extract_entity_text(entity, text)))
        position = max(position, offset + length)
    if position < len(text):
        chunks.append(text[position:])
    return chunks


def _export_text_entities(text: str, entities: list[Any]) -> list[dict[str, Any]]:
    if not text:
        return []
    if not entities:
        return [{"type": "plain", "text": text}]

    exported: list[dict[str, Any]] = []
    position = 0
    for entity in sorted(entities, key=lambda item: int(getattr(item, "offset", 0))):
        offset = int(getattr(entity, "offset", 0))
        length = int(getattr(entity, "length", 0))
        if offset > position:
            exported.append({"type": "plain", "text": text[position:offset]})
        exported.append(_entity_export(entity, _extract_entity_text(entity, text)))
        position = max(position, offset + length)
    if position < len(text):
        exported.append({"type": "plain", "text": text[position:]})
    return exported


def _entity_export(entity: Any, text: str) -> dict[str, Any]:
    entity_type = str(getattr(entity, "type", "plain"))
    item: dict[str, Any] = {"type": entity_type, "text": text}
    url = getattr(entity, "url", None)
    if url:
        item["href"] = url
    user = getattr(entity, "user", None)
    if user is not None and getattr(user, "id", None) is not None:
        item["user_id"] = int(user.id)
    return item


def _extract_entity_text(entity: Any, text: str) -> str:
    extractor = getattr(entity, "extract_from", None)
    if callable(extractor):
        return extractor(text)
    offset = int(getattr(entity, "offset", 0))
    length = int(getattr(entity, "length", 0))
    return text[offset : offset + length]


def _forward_fields(message: Any) -> dict[str, Any]:
    legacy_chat = getattr(message, "forward_from_chat", None)
    if legacy_chat is not None:
        fields = {"forwarded_from": getattr(legacy_chat, "title", None) or str(legacy_chat.id)}
        if getattr(legacy_chat, "id", None) is not None:
            fields["forwarded_from_id"] = f"channel{abs(int(legacy_chat.id))}"
        return fields

    sender_name = getattr(message, "forward_sender_name", None)
    if sender_name:
        return {"forwarded_from": sender_name}

    origin = getattr(message, "forward_origin", None)
    if origin is None:
        return {}

    chat = getattr(origin, "chat", None)
    if chat is not None:
        fields = {"forwarded_from": getattr(chat, "title", None) or str(chat.id)}
        if getattr(chat, "id", None) is not None:
            fields["forwarded_from_id"] = f"channel{abs(int(chat.id))}"
        return fields

    sender_user = getattr(origin, "sender_user", None)
    if sender_user is not None:
        name = getattr(sender_user, "full_name", None) or getattr(sender_user, "username", None)
        return {"forwarded_from": name or str(sender_user.id)}

    sender_user_name = getattr(origin, "sender_user_name", None)
    if sender_user_name:
        return {"forwarded_from": sender_user_name}

    return {}


def _unsupported_features(message: Any) -> list[str]:
    known_media = {"photo", "video", "animation", "document", "sticker"}
    unsupported = []
    for field in ("poll", "contact", "location", "venue", "dice", "voice", "audio"):
        if field not in known_media and getattr(message, field, None) is not None:
            unsupported.append(field)
    return unsupported
