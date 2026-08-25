from __future__ import annotations

import argparse
import contextlib
import importlib
import socket
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Any

from master_of_hwp_studio.server import run as run_studio_server

DEFAULT_EDITOR_PORT = 7700
DEFAULT_STUDIO_PORT = 8000


def _find_free_port(preferred: int) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", preferred))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _rhwp_editor_dir() -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    candidates: list[Path] = []
    if frozen_root:
        candidates.append(Path(str(frozen_root)) / "master_of_hwp_studio" / "rhwp_editor")
    candidates.append(Path(__file__).resolve().parent / "rhwp_editor")
    with contextlib.suppress(FileNotFoundError, ModuleNotFoundError, TypeError):
        candidates.append(Path(str(resources.files("master_of_hwp_studio") / "rhwp_editor")))

    for candidate in candidates:
        if candidate.is_dir() and (candidate / "index.html").is_file():
            return candidate
    raise RuntimeError("번들된 rhwp editor를 찾을 수 없습니다.")


def _serve(server: ThreadingHTTPServer) -> threading.Thread:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return thread


def run_desktop(
    *,
    port: int = DEFAULT_STUDIO_PORT,
    editor_port: int = DEFAULT_EDITOR_PORT,
    verify: bool = False,
) -> None:
    try:
        webview: Any = importlib.import_module("webview")
    except ImportError as exc:
        raise RuntimeError(
            "desktop 실행에는 pywebview가 필요합니다. `pip install .[desktop]`를 실행하세요."
        ) from exc

    editor_port = _find_free_port(editor_port)
    studio_server = run_studio_server(
        "127.0.0.1",
        _find_free_port(port),
        editor_port=editor_port,
    )
    editor_server: ThreadingHTTPServer | None = None
    stopped = False

    def shutdown() -> None:
        nonlocal stopped
        if stopped:
            return
        stopped = True
        studio_server.shutdown()
        studio_server.server_close()
        if editor_server is not None:
            editor_server.shutdown()
            editor_server.server_close()

    try:
        editor_dir = _rhwp_editor_dir()
        handler = partial(SimpleHTTPRequestHandler, directory=str(editor_dir))
        editor_server = ThreadingHTTPServer(("127.0.0.1", editor_port), handler)
        _serve(studio_server)
        _serve(editor_server)
        studio_port = int(studio_server.server_address[1])
        window = webview.create_window(
            "한글의 달인",
            f"http://127.0.0.1:{studio_port}/",
            width=1440,
            height=960,
            min_size=(1024, 720),
        )
        window.events.closed += shutdown
        if verify:
            timer = threading.Timer(2.0, window.destroy)
            timer.daemon = True
            timer.start()
        webview.start()
    finally:
        shutdown()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="한글의 달인 desktop launcher")
    parser.add_argument("--port", type=int, default=DEFAULT_STUDIO_PORT)
    parser.add_argument("--editor-port", type=int, default=DEFAULT_EDITOR_PORT)
    parser.add_argument("--verify", action="store_true", help="start the window briefly and exit")
    args = parser.parse_args(argv)
    run_desktop(port=args.port, editor_port=args.editor_port, verify=args.verify)


if __name__ == "__main__":
    main()
