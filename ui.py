#!/usr/bin/env python3
"""Launch the Books Highlights web UI."""

import webbrowser
from threading import Timer

import uvicorn


def main() -> None:
    url = "http://127.0.0.1:8765"
    Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(
        "apple_books_highlights.web.app:app",
        host="127.0.0.1",
        port=8765,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
