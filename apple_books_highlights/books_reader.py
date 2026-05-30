"""Read highlights and notes from Apple Books SQLite databases."""

from __future__ import annotations

import glob
import os
import shutil
import sqlite3
import tempfile
from dataclasses import dataclass
from pathlib import Path


ANNOTATION_DB_GLOB = (
    "~/Library/Containers/com.apple.iBooksX/Data/Documents/AEAnnotation/AEAnnotation*.sqlite"
)
LIBRARY_DB_GLOB = (
    "~/Library/Containers/com.apple.iBooksX/Data/Documents/BKLibrary/BKLibrary*.sqlite"
)

ANNOTATIONS_QUERY = """
SELECT
    a.ZANNOTATIONUUID AS uuid,
    a.ZANNOTATIONASSETID AS asset_id,
    a.ZANNOTATIONSELECTEDTEXT AS quote,
    a.ZANNOTATIONNOTE AS note,
    a.ZFUTUREPROOFING5 AS chapter,
    a.ZANNOTATIONCREATIONDATE AS created_at,
    a.ZANNOTATIONMODIFICATIONDATE AS modified_at,
    a.ZPLLOCATIONRANGESTART AS location_start
FROM ZAEANNOTATION a
WHERE a.ZANNOTATIONDELETED = 0
  AND a.ZANNOTATIONSELECTEDTEXT IS NOT NULL
  AND a.ZANNOTATIONSELECTEDTEXT <> ''
ORDER BY a.ZANNOTATIONASSETID, a.ZPLLOCATIONRANGESTART
"""

BOOKS_QUERY = """
SELECT
    ZASSETID AS asset_id,
    COALESCE(NULLIF(ZSORTTITLE, ''), ZTITLE, '未知书名') AS title,
    COALESCE(NULLIF(ZSORTAUTHOR, ''), ZAUTHOR, '未知作者') AS author
FROM ZBKLIBRARYASSET
"""


@dataclass(frozen=True)
class Highlight:
    uuid: str
    asset_id: str
    quote: str
    note: str | None
    chapter: str | None
    created_at: float | None
    modified_at: float | None
    book_title: str
    book_author: str


def _resolve_db_path(pattern: str) -> Path:
    matches = sorted(glob.glob(os.path.expanduser(pattern)))
    if not matches:
        raise FileNotFoundError(
            f"找不到 Apple Books 数据库：{pattern}\n"
            "请确认已安装「图书」App，并且至少创建过一条高亮。"
        )
    return Path(matches[-1])


def _copy_db_for_reading(source: Path) -> Path:
    """Copy DB and WAL sidecar files to temp dir to avoid lock errors."""
    temp_dir = Path(tempfile.mkdtemp(prefix="apple-books-highlights-"))
    for suffix in ("", "-wal", "-shm"):
        sidecar = Path(f"{source}{suffix}")
        if sidecar.exists():
            shutil.copy2(sidecar, temp_dir / sidecar.name)
    return temp_dir / source.name


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    # Prefer reading in place; Apple Books uses WAL and needs sidecar files when copying.
    for candidate in (db_path, _copy_db_for_reading(db_path)):
        try:
            conn = sqlite3.connect(f"file:{candidate}?mode=ro", uri=True)
            conn.execute("SELECT 1")
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.OperationalError:
            continue

    raise PermissionError(
        f"无法读取 Apple Books 数据库：{db_path}\n"
        "请在「系统设置 → 隐私与安全性 → 完全磁盘访问权限」中，"
        "为你运行此脚本的终端（Terminal / Cursor 等）开启权限。"
    )


def load_books() -> dict[str, tuple[str, str]]:
    db_path = _resolve_db_path(LIBRARY_DB_GLOB)
    conn = _connect_readonly(db_path)
    try:
        rows = conn.execute(BOOKS_QUERY).fetchall()
        return {row["asset_id"]: (row["title"], row["author"]) for row in rows}
    finally:
        conn.close()


def load_highlights(asset_id: str | None = None) -> list[Highlight]:
    annotation_db = _resolve_db_path(ANNOTATION_DB_GLOB)
    books = load_books()
    conn = _connect_readonly(annotation_db)
    try:
        query = ANNOTATIONS_QUERY
        params: tuple[str, ...] = ()
        if asset_id:
            query = query.replace(
                "ORDER BY",
                "AND a.ZANNOTATIONASSETID = ? ORDER BY",
            )
            params = (asset_id,)

        rows = conn.execute(query, params).fetchall()
        highlights: list[Highlight] = []
        for row in rows:
            title, author = books.get(row["asset_id"], ("未知书名", "未知作者"))
            highlights.append(
                Highlight(
                    uuid=row["uuid"],
                    asset_id=row["asset_id"],
                    quote=row["quote"],
                    note=row["note"] or None,
                    chapter=row["chapter"] or None,
                    created_at=row["created_at"],
                    modified_at=row["modified_at"],
                    book_title=title,
                    book_author=author,
                )
            )
        return highlights
    finally:
        conn.close()


def list_books_with_highlights() -> list[tuple[str, str, str, int]]:
    highlights = load_highlights()
    counts: dict[str, tuple[str, str, int]] = {}
    for item in highlights:
        key = item.asset_id
        if key not in counts:
            counts[key] = (item.book_title, item.book_author, 0)
        title, author, count = counts[key]
        counts[key] = (title, author, count + 1)

    return [
        (asset_id, title, author, count)
        for asset_id, (title, author, count) in sorted(
            counts.items(), key=lambda pair: pair[1][0]
        )
    ]
