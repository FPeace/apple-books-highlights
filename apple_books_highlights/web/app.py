"""Local web UI for browsing and managing Apple Books highlights."""

from __future__ import annotations

from pathlib import Path
from typing import Optional
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from apple_books_highlights.books_reader import load_highlights
from apple_books_highlights.service import (
    format_markdown,
    get_books_summary,
    get_highlights,
    get_stats,
    sync_highlights,
)
from apple_books_highlights.sync_state import SyncState

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Books Highlights", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class SyncRequest(BaseModel):
    asset_id: Optional[str] = None
    resync: bool = False


class UnsyncRequest(BaseModel):
    uuid: Optional[str] = None
    asset_id: Optional[str] = None


def _content_disposition(filename: str) -> str:
    """Build a Content-Disposition header safe for non-ASCII filenames."""
    try:
        ascii_fallback = filename.replace('"', "").encode("ascii").decode()
    except UnicodeEncodeError:
        ascii_fallback = "export.md"
    encoded = quote(filename, safe="")
    return (
        f'attachment; filename="{ascii_fallback}"; '
        f"filename*=UTF-8''{encoded}"
    )


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/stats")
async def api_stats() -> dict:
    return get_stats()


@app.get("/api/books")
async def api_books() -> list[dict]:
    return get_books_summary()


@app.get("/api/highlights")
async def api_highlights(
    asset_id: Optional[str] = None,
    q: Optional[str] = Query(default=None),
    synced: Optional[str] = Query(default=None),
) -> list[dict]:
    return get_highlights(asset_id=asset_id, query=q, synced_filter=synced)


@app.get("/api/export")
async def api_export(asset_id: Optional[str] = None) -> PlainTextResponse:
    highlights = load_highlights(asset_id)
    if not highlights:
        raise HTTPException(status_code=404, detail="没有找到高亮")

    if asset_id:
        title = highlights[0].book_title.replace("/", "-")
        content = format_markdown(highlights)
    else:
        from apple_books_highlights.service import group_by_book

        title = "全部高亮"
        sections = []
        for items in group_by_book(highlights).values():
            sections.append(format_markdown(items))
        content = "\n\n---\n\n".join(sections)

    filename = f"{title}.md"
    return PlainTextResponse(
        content,
        headers={"Content-Disposition": _content_disposition(filename)},
        media_type="text/markdown; charset=utf-8",
    )


@app.post("/api/sync")
async def api_sync(body: SyncRequest) -> dict:
    try:
        return sync_highlights(asset_id=body.asset_id, resync=body.resync)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/api/unsync")
async def api_unsync(body: UnsyncRequest) -> dict:
    state = SyncState()
    if body.uuid:
        removed = state.unmark_synced(body.uuid)
        if not removed:
            raise HTTPException(status_code=404, detail="未找到该同步记录")
        state.save()
        return {"removed_count": 1}

    if body.asset_id:
        highlights = load_highlights(body.asset_id)
        if not highlights:
            raise HTTPException(status_code=404, detail="未找到该书")
        removed = state.unmark_book(highlights[0].book_title)
        state.save()
        return {"removed_count": removed}

    raise HTTPException(status_code=400, detail="请提供 uuid 或 asset_id")
