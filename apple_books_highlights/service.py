"""Shared helpers for CLI and web UI."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from apple_books_highlights.books_reader import Highlight, load_highlights
from apple_books_highlights.sync_state import SyncState

APPLE_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)


def format_apple_timestamp(value: float | None) -> str | None:
    if value is None:
        return None
    return (APPLE_EPOCH + timedelta(seconds=value)).strftime("%Y-%m-%d %H:%M")


def highlight_to_dict(item: Highlight, synced: bool) -> dict[str, Any]:
    return {
        "uuid": item.uuid,
        "asset_id": item.asset_id,
        "quote": item.quote,
        "note": item.note,
        "chapter": item.chapter,
        "book_title": item.book_title,
        "book_author": item.book_author,
        "created_at": format_apple_timestamp(item.created_at),
        "modified_at": format_apple_timestamp(item.modified_at),
        "synced": synced,
    }


def get_books_summary() -> list[dict[str, Any]]:
    state = SyncState()
    highlights = load_highlights()
    grouped: dict[str, list[Highlight]] = defaultdict(list)
    for item in highlights:
        grouped[item.asset_id].append(item)

    books: list[dict[str, Any]] = []
    for asset_id, items in grouped.items():
        synced_count = sum(1 for item in items if state.is_synced(item.uuid))
        books.append(
            {
                "asset_id": asset_id,
                "title": items[0].book_title,
                "author": items[0].book_author,
                "highlight_count": len(items),
                "synced_count": synced_count,
                "unsynced_count": len(items) - synced_count,
            }
        )

    books.sort(key=lambda book: book["title"].lower())
    return books


def get_stats() -> dict[str, int]:
    books = get_books_summary()
    return {
        "book_count": len(books),
        "highlight_count": sum(book["highlight_count"] for book in books),
        "synced_count": sum(book["synced_count"] for book in books),
        "unsynced_count": sum(book["unsynced_count"] for book in books),
    }


def get_highlights(
    asset_id: str | None = None,
    query: str | None = None,
    synced_filter: str | None = None,
) -> list[dict[str, Any]]:
    state = SyncState()
    highlights = load_highlights(asset_id)
    query_lower = query.lower().strip() if query else None

    results: list[dict[str, Any]] = []
    for item in highlights:
        synced = state.is_synced(item.uuid)
        if synced_filter == "synced" and not synced:
            continue
        if synced_filter == "unsynced" and synced:
            continue
        if query_lower:
            haystack = " ".join(
                filter(
                    None,
                    [item.quote, item.note or "", item.chapter or "", item.book_title],
                )
            ).lower()
            if query_lower not in haystack:
                continue
        results.append(highlight_to_dict(item, synced))

    return results


def format_markdown(highlights: list[Highlight]) -> str:
    if not highlights:
        return ""
    first = highlights[0]
    lines = [f"# {first.book_title}", f"**作者：** {first.book_author}", ""]
    for index, item in enumerate(highlights, start=1):
        if item.chapter:
            lines.append(f"## {item.chapter}")
        lines.append(f"{index}. {item.quote}")
        if item.note:
            lines.append(f"   > 笔记：{item.note}")
        lines.append("")
    return "\n".join(lines)


def group_by_book(highlights: list[Highlight]) -> dict[str, list[Highlight]]:
    grouped: dict[str, list[Highlight]] = defaultdict(list)
    for item in highlights:
        grouped[item.asset_id].append(item)
    return grouped


def sync_highlights(asset_id: str | None = None, resync: bool = False) -> dict[str, Any]:
    from apple_books_highlights.onenote_client import OneNoteClient

    state = SyncState()
    highlights = load_highlights(asset_id)
    if not resync:
        highlights = [item for item in highlights if not state.is_synced(item.uuid)]

    if not highlights:
        return {"synced_count": 0, "books": []}

    grouped = group_by_book(highlights)
    client = OneNoteClient()
    client.authenticate()

    synced_count = 0
    books_synced: list[dict[str, Any]] = []
    for items in grouped.values():
        to_sync = items if resync else [item for item in items if not state.is_synced(item.uuid)]
        if not to_sync:
            continue

        title = f"{to_sync[0].book_title} - 读书笔记"
        payload = [(item.quote, item.note, item.chapter) for item in to_sync]
        page = client.create_page(title, payload)
        page_id = page.get("id")

        for item in to_sync:
            state.mark_synced(item.uuid, item.book_title, page_id)
            synced_count += 1

        books_synced.append({"title": to_sync[0].book_title, "count": len(to_sync)})

    state.save()
    return {"synced_count": synced_count, "books": books_synced}
