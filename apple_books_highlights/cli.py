#!/usr/bin/env python3
"""Sync Apple Books highlights to Microsoft OneNote."""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

from apple_books_highlights.books_reader import Highlight, list_books_with_highlights, load_highlights
from apple_books_highlights.sync_state import SyncState


def _group_by_book(highlights: list[Highlight]) -> dict[str, list[Highlight]]:
    grouped: dict[str, list[Highlight]] = defaultdict(list)
    for item in highlights:
        grouped[item.asset_id].append(item)
    return grouped


def _format_markdown(highlights: list[Highlight]) -> str:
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


def cmd_list(_: argparse.Namespace) -> int:
    books = list_books_with_highlights()
    if not books:
        print("没有找到任何高亮。")
        return 0

    print(f"共 {len(books)} 本书有高亮记录：\n")
    for asset_id, title, author, count in books:
        print(f"- {title} / {author} ({count} 条)  [{asset_id[:8]}...]")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    highlights = load_highlights(args.book)
    if args.only_new:
        state = SyncState()
        highlights = [item for item in highlights if not state.is_synced(item.uuid)]

    if not highlights:
        print("没有可导出的高亮。")
        return 0

    output_dir = Path(args.output).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    grouped = _group_by_book(highlights)
    for asset_id, items in grouped.items():
        title = items[0].book_title.replace("/", "-")
        output_path = output_dir / f"{title}.md"
        output_path.write_text(_format_markdown(items), encoding="utf-8")
        print(f"已导出：{output_path} ({len(items)} 条)")

    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    highlights = load_highlights(args.book)
    state = SyncState()

    if not args.all and not args.only_new:
        highlights = [item for item in highlights if not state.is_synced(item.uuid)]

    if args.only_new:
        highlights = [item for item in highlights if not state.is_synced(item.uuid)]

    if not highlights:
        print("没有需要同步的高亮。")
        return 0

    grouped = _group_by_book(highlights)
    print(f"准备同步 {len(grouped)} 本书，共 {len(highlights)} 条高亮。")

    if args.dry_run:
        for asset_id, items in grouped.items():
            new_count = sum(1 for item in items if not state.is_synced(item.uuid))
            print(f"- {items[0].book_title}: {len(items)} 条（未同步 {new_count} 条）")
        return 0

    from apple_books_highlights.onenote_client import OneNoteClient

    client = OneNoteClient()
    client.authenticate()

    synced_count = 0
    for asset_id, items in grouped.items():
        to_sync = items
        if args.only_new or not args.all:
            to_sync = [item for item in items if not state.is_synced(item.uuid)]
        if not to_sync:
            continue

        title = f"{to_sync[0].book_title} - 读书笔记"
        payload = [(item.quote, item.note, item.chapter) for item in to_sync]

        if args.dry_run:
            print(f"[dry-run] 将创建页面：{title} ({len(to_sync)} 条)")
            continue

        page = client.create_page(title, payload)
        page_id = page.get("id")
        for item in to_sync:
            state.mark_synced(item.uuid, item.book_title, page_id)
            synced_count += 1

        state.save()
        print(f"已同步：{title} ({len(to_sync)} 条)")

    print(f"完成，本次共同步 {synced_count} 条高亮。")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="将 Mac「图书」App 的高亮同步到 Microsoft OneNote",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="列出所有有高亮的书")
    list_parser.set_defaults(func=cmd_list)

    export_parser = subparsers.add_parser("export", help="导出为 Markdown 文件")
    export_parser.add_argument(
        "--book",
        help="只导出指定 asset id 的书（可用 list 命令查看）",
    )
    export_parser.add_argument(
        "--output",
        default="~/BooksExports",
        help="Markdown 输出目录（默认 ~/BooksExports）",
    )
    export_parser.add_argument(
        "--only-new",
        action="store_true",
        help="只导出尚未同步到 OneNote 的高亮",
    )
    export_parser.set_defaults(func=cmd_export)

    sync_parser = subparsers.add_parser("sync", help="同步高亮到 OneNote")
    sync_parser.add_argument(
        "--book",
        help="只同步指定 asset id 的书",
    )
    sync_parser.add_argument(
        "--all",
        action="store_true",
        help="重新同步所有高亮（包括已同步过的）",
    )
    sync_parser.add_argument(
        "--only-new",
        action="store_true",
        help="只同步尚未同步过的高亮（默认行为）",
    )
    sync_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="预览将要同步的内容，不实际写入 OneNote",
    )
    sync_parser.set_defaults(func=cmd_sync)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except PermissionError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
