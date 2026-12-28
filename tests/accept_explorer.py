"""CE-02. Exercise the real offline workbench against a clean Firefox profile."""

import json
import queue
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.parse import unquote
from unittest.mock import patch

from vanguard.config import load_config
from vanguard.workbench_server import create_workbench_server

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent / "Centurion"


def main():
    """Append a local test module to a disposable copy of the UI."""
    reference = (PROJECT / "docs/workbench/preprocessor-v1.json").read_bytes()
    revision = json.loads(reference)["revision"]
    subprocess.run(["git", "diff", "--exit-code", revision, "--", "models/sysml",
                    *json.loads(reference)["bindings"].values()], cwd=PROJECT, check=True)
    with tempfile.TemporaryDirectory() as folder:
        profile = Path(folder) / "profile"
        profile.mkdir()
        assets = Path(folder) / "assets"
        shutil.copytree(ROOT / "vanguard/workbench_assets", assets)
        index = assets / "index.html"
        index.write_text(index.read_text().replace("</body>", '<script type="module" src="/accept.mjs"></script></body>'))
        (assets / "reference.json").write_bytes(reference)
        shutil.copyfile(ROOT / "tests/accept_explorer.mjs", assets / "accept.mjs")
        with patch("vanguard.workbench_server._assets_dir", return_value=assets):
            check_browser(profile)


def check_browser(profile):
    """Collect only the test result on the temporary loopback server."""
    server, ctx = create_workbench_server(load_config(PROJECT), port=0, read_only=True)
    result = queue.Queue()

    class Handler(server.RequestHandlerClass):
        def do_GET(self):
            if self.path.startswith("/result?"):
                result.put(unquote(self.path.partition("?")[2]))
                self.send_response(204)
                self.end_headers()
                return
            super().do_GET()

    server.RequestHandlerClass = Handler
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with subprocess.Popen(["firefox", "--no-remote", "--headless", "--width", "1680", "--height", "1000", "--profile", str(profile), ctx["url"]]) as browser:
            try:
                message = result.get(timeout=75)
                if not message.startswith("PASS "):
                    raise AssertionError(message)
                print(message)
            finally:
                browser.terminate()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == "__main__":
    main()
