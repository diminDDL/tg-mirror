from __future__ import annotations

from html import escape
from pathlib import Path
import os
import tempfile
from typing import Any
from urllib.parse import urlparse

from tg_mirror.archive import Archive


def render_archive_html(archive: Archive, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(_render_message(message) for message in archive.messages)
    html = _page(archive.name, body)
    _write_text_atomic(output_path, html)


def _page(title: str, body: str) -> str:
    escaped_title = escape(title)
    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>{escaped_title}</title>
  <style>
    body {{ margin: 0; background: #e7ebf0; font: 14px/1.4 Arial, sans-serif; color: #17212b; }}
    .page_header {{ position: sticky; top: 0; background: #5682a3; color: white; padding: 14px 20px; font-weight: 700; z-index: 1; }}
    .history {{ max-width: 860px; margin: 0 auto; padding: 20px 12px 40px; }}
    .message {{ display: flex; gap: 12px; margin: 12px 0; }}
    .userpic {{ flex: 0 0 42px; width: 42px; height: 42px; border-radius: 50%; background: #6aa3d5; color: white; display: grid; place-items: center; font-weight: 700; }}
    .body {{ background: white; border-radius: 6px; padding: 8px 10px; max-width: 720px; box-shadow: 0 1px 1px rgba(0,0,0,.12); }}
    .meta {{ color: #708499; font-size: 12px; margin-bottom: 4px; }}
    .from_name {{ color: #3a6d99; font-weight: 700; margin-bottom: 4px; }}
    .forwarded {{ border-left: 3px solid #9bb9d2; padding-left: 8px; color: #54738c; margin-bottom: 6px; }}
    .text {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
    .media {{ display: block; margin: 6px 0; }}
    .media img, .media video {{ max-width: min(100%, 520px); max-height: 520px; border-radius: 4px; }}
    .file {{ display: inline-block; padding: 8px 10px; background: #f2f6fa; border-radius: 4px; text-decoration: none; color: #276899; }}
    .signature {{ color: #708499; font-size: 12px; margin-top: 4px; }}
  </style>
</head>
<body>
  <div class="page_header">{escaped_title}</div>
  <main class="history">
{body}
  </main>
</body>
</html>
"""


def _render_message(message: dict[str, Any]) -> str:
    message_id = int(message.get("id", 0))
    title = escape(str(message.get("from", "")))
    date = escape(str(message.get("date", "")))
    forwarded = _render_forwarded(message)
    media = _render_media(message)
    media_status = _render_media_status(message)
    unsupported = _render_unsupported(message)
    text = _render_text(message.get("text_entities"), message.get("text", ""))
    signature = _tag("div", escape(str(message["author"])), "signature") if message.get("author") else ""
    initial = escape((str(message.get("from", "?")).strip() or "?")[0].upper())

    return f"""    <article class="message" id="message{message_id}">
      <div class="userpic">{initial}</div>
      <div class="body">
        <div class="meta">{date}</div>
        <div class="from_name">{title}</div>
        {forwarded}
        {media}
        {media_status}
        {unsupported}
        {text}
        {signature}
      </div>
    </article>"""


def _render_forwarded(message: dict[str, Any]) -> str:
    if not message.get("forwarded_from"):
        return ""
    return _tag("div", f"Forwarded from {escape(str(message['forwarded_from']))}", "forwarded")


def _render_media(message: dict[str, Any]) -> str:
    if message.get("photo"):
        path = escape(str(message["photo"]))
        return f'<a class="media" href="{path}"><img src="{path}" alt="photo"/></a>'

    file_path = message.get("file")
    if not file_path:
        return ""

    path = escape(str(file_path))
    media_type = message.get("media_type")
    if media_type in {"video", "animation"}:
        poster = f' poster="{escape(str(message["thumbnail"]))}"' if message.get("thumbnail") else ""
        return f'<a class="media" href="{path}"><video controls preload="metadata"{poster} src="{path}"></video></a>'
    if media_type == "sticker":
        return f'<a class="media" href="{path}"><img src="{path}" alt="sticker"/></a>'

    label = escape(str(message.get("file_name") or Path(str(file_path)).name))
    return f'<a class="file" href="{path}">{label}</a>'


def _render_unsupported(message: dict[str, Any]) -> str:
    unsupported = message.get("unsupported_media")
    if not unsupported:
        return ""
    label = ", ".join(escape(str(item)) for item in unsupported)
    return _tag("div", f"Unsupported content archived as metadata: {label}", "meta")


def _render_media_status(message: dict[str, Any]) -> str:
    reason = message.get("media_download_skipped")
    if not reason:
        return ""
    details = escape(str(reason).replace("_", " "))
    if message.get("file_size") and message.get("max_media_bytes"):
        details += (
            f" ({int(message['file_size'])} bytes exceeds "
            f"{int(message['max_media_bytes'])} bytes)"
        )
    return _tag("div", f"Media not downloaded: {details}", "meta")


def _render_text(entities: Any, fallback: Any) -> str:
    parts = entities if isinstance(entities, list) else []
    if not parts:
        if isinstance(fallback, list):
            rendered = "".join(
                escape(str(part.get("text", ""))) if isinstance(part, dict) else escape(str(part))
                for part in fallback
            )
        else:
            rendered = escape(str(fallback or ""))
        return _tag("div", rendered, "text") if rendered else ""

    rendered = "".join(_render_entity(entity) for entity in parts)
    return _tag("div", rendered, "text") if rendered else ""


def _render_entity(entity: Any) -> str:
    if not isinstance(entity, dict):
        return escape(str(entity))
    text = escape(str(entity.get("text", "")))
    entity_type = entity.get("type")
    if entity_type in {"link", "url", "text_link"}:
        href = escape(_safe_href(str(entity.get("href") or entity.get("text") or "#")))
        return f'<a href="{href}">{text}</a>'
    if entity_type == "mention":
        href = escape("https://t.me/" + str(entity.get("text", "")).lstrip("@"))
        return f'<a href="{href}">{text}</a>'
    if entity_type == "bold":
        return f"<strong>{text}</strong>"
    if entity_type == "italic":
        return f"<em>{text}</em>"
    if entity_type == "code":
        return f"<code>{text}</code>"
    return text


def _safe_href(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme.lower() in {"http", "https", "tg", "mailto"}:
        return value
    return "#"


def _tag(name: str, content: str, class_name: str) -> str:
    return f'<{name} class="{class_name}">{content}</{name}>'


def _write_text_atomic(path: Path, text: str) -> None:
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
        text=True,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        finally:
            raise
