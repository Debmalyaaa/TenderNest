"""Run the production UI and API on loopback together on Windows."""
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "frontend"


def ready(url):
    try:
        with urlopen(url, timeout=2) as response:
            return response.status == 200
    except (URLError, TimeoutError):
        return False


def main():
    if not (UI / ".next/BUILD_ID").exists():
        print("Run npm ci and npm run build in frontend first.")
        return 1
    services = [
        ("http://127.0.0.1:8000/health", ROOT,
         [sys.executable, "-m", "uvicorn", "app.main_app:app", "--host", "127.0.0.1"]),
        ("http://127.0.0.1:3000", UI,
         ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1"]),
    ]
    children = []
    try:
        for url, folder, command in services:
            if not ready(url):
                children.append(subprocess.Popen(command, cwd=folder))
        for _ in range(90):
            if any(p.poll() is not None for p in children):
                raise RuntimeError("A service exited. Check ports 3000 and 8000.")
            if all(ready(url) for url, _, _ in services):
                break
            time.sleep(1)
        else:
            raise RuntimeError("TenderNest startup timed out.")
        webbrowser.open(services[1][0])
        if children:
            print("TenderNest is running. Press Ctrl+C to stop services started here.")
            while all(p.poll() is None for p in children):
                time.sleep(1)
            return 1
    except KeyboardInterrupt:
        pass
    finally:
        for process in children:
            if process.poll() is None:
                process.terminate()
            process.wait()
    return 0


if __name__ == "__main__":
    sys.exit(main())
