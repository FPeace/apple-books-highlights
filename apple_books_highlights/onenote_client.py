"""Create OneNote pages via Microsoft Graph."""

from __future__ import annotations

import html
import json
from pathlib import Path
from urllib.parse import quote

import msal
import requests

GRAPH_ROOT = "https://graph.microsoft.com/v1.0"
DEFAULT_CONFIG_PATH = Path.home() / ".apple-books-highlights" / "config.json"
TOKEN_CACHE_PATH = Path.home() / ".apple-books-highlights" / "token_cache.json"

DEFAULT_AUTHORITY = "https://login.microsoftonline.com/common"
DEFAULT_SCOPES = ["Notes.Create", "Notes.ReadWrite", "User.Read"]


class OneNoteClient:
    def __init__(self, config_path: Path = DEFAULT_CONFIG_PATH) -> None:
        self.config = self._load_config(config_path)
        self.client_id = self.config.get("client_id")
        if not self.client_id:
            raise RuntimeError(
                "缺少 client_id。请复制 config.example.json 到 "
                "~/.apple-books-highlights/config.json 并填入 Azure 应用 ID。"
            )
        self.authority = self.config.get("authority", DEFAULT_AUTHORITY)
        self.scopes = self.config.get("scopes", DEFAULT_SCOPES)
        self.section_name = self.config.get("section_name", "读书笔记")
        self._token: str | None = None

    @staticmethod
    def _load_config(path: Path) -> dict:
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def _load_token_cache(self) -> msal.SerializableTokenCache:
        cache = msal.SerializableTokenCache()
        if TOKEN_CACHE_PATH.exists():
            cache.deserialize(TOKEN_CACHE_PATH.read_text(encoding="utf-8"))
        return cache

    def _save_token_cache(self, cache: msal.SerializableTokenCache) -> None:
        if cache.has_state_changed:
            TOKEN_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            TOKEN_CACHE_PATH.write_text(cache.serialize(), encoding="utf-8")

    def authenticate(self) -> None:
        cache = self._load_token_cache()
        app = msal.PublicClientApplication(
            self.client_id,
            authority=self.authority,
            token_cache=cache,
        )

        accounts = app.get_accounts()
        result = None
        if accounts:
            result = app.acquire_token_silent(self.scopes, account=accounts[0])

        if not result:
            flow = app.initiate_device_flow(scopes=self.scopes)
            if "message" not in flow:
                raise RuntimeError(f"无法启动 Microsoft 登录流程：{flow}")
            print(flow["message"])
            result = app.acquire_token_by_device_flow(flow)

        self._save_token_cache(cache)

        if "access_token" not in result:
            raise RuntimeError(
                f"登录失败：{result.get('error_description', result)}"
            )
        self._token = result["access_token"]

    @property
    def headers(self) -> dict[str, str]:
        if not self._token:
            raise RuntimeError("请先完成 Microsoft 登录。")
        return {"Authorization": f"Bearer {self._token}"}

    def create_page(
        self,
        title: str,
        highlights: list[tuple[str, str | None, str | None]],
    ) -> dict:
        """
        Create a OneNote page for one book.

        highlights: list of (quote, note, chapter)
        """
        body_parts: list[str] = []
        for index, (quote, note, chapter) in enumerate(highlights, start=1):
            chapter_html = ""
            if chapter:
                chapter_html = (
                    f'<p style="color:#666;font-size:12px;">'
                    f"{html.escape(chapter)}</p>"
                )
            note_html = ""
            if note:
                note_html = (
                    f'<p style="color:#444;font-style:italic;">'
                    f"笔记：{html.escape(note)}</p>"
                )
            body_parts.append(
                "<li>"
                f"{chapter_html}"
                f"<p>{html.escape(quote)}</p>"
                f"{note_html}"
                "</li>"
            )

        page_html = (
            "<!DOCTYPE html>"
            "<html><head><title>"
            f"{html.escape(title)}"
            "</title></head><body>"
            f"<h1>{html.escape(title)}</h1>"
            f"<ol>{''.join(body_parts)}</ol>"
            "</body></html>"
        )

        url = (
            f"{GRAPH_ROOT}/me/onenote/pages"
            f"?sectionName={quote(self.section_name)}"
        )

        response = requests.post(
            url,
            headers={
                **self.headers,
                "Content-Type": "text/html",
            },
            data=page_html.encode("utf-8"),
            timeout=60,
        )
        if response.status_code >= 400:
            raise RuntimeError(
                f"创建 OneNote 页面失败 ({response.status_code}): {response.text}"
            )
        return response.json()
