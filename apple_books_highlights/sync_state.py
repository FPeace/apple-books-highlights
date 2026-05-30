"""Track which highlights have already been synced to OneNote."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_STATE_PATH = Path.home() / ".apple-books-highlights" / "sync_state.json"


@dataclass
class SyncRecord:
    uuid: str
    book_title: str
    synced_at: str
    onenote_page_id: str | None = None


class SyncState:
    def __init__(self, path: Path = DEFAULT_STATE_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._records: dict[str, SyncRecord] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        for item in data.get("synced", []):
            record = SyncRecord(**item)
            self._records[record.uuid] = record

    def save(self) -> None:
        payload = {
            "synced": [asdict(record) for record in self._records.values()],
        }
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def is_synced(self, uuid: str) -> bool:
        return uuid in self._records

    def mark_synced(
        self,
        uuid: str,
        book_title: str,
        onenote_page_id: str | None = None,
    ) -> None:
        self._records[uuid] = SyncRecord(
            uuid=uuid,
            book_title=book_title,
            synced_at=datetime.now(timezone.utc).isoformat(),
            onenote_page_id=onenote_page_id,
        )

    def unmark_synced(self, uuid: str) -> bool:
        if uuid not in self._records:
            return False
        del self._records[uuid]
        return True

    def unmark_book(self, book_title: str) -> int:
        to_remove = [
            uuid
            for uuid, record in self._records.items()
            if record.book_title == book_title
        ]
        for uuid in to_remove:
            del self._records[uuid]
        return len(to_remove)

    def get_synced_uuids(self) -> set[str]:
        return set(self._records.keys())
