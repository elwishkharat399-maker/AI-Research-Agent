"""Start the local backend and frontend together. Ctrl+C stops both children."""
from pathlib import Path
import importlib.util
import shutil
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


def check_setup():
    missing = [name for name in ('fastapi', 'uvicorn', 'pymupdf', 'sklearn', 'dotenv')
               if importlib.util.find_spec(name) is None]
    if missing:
        raise RuntimeError('Missing Python dependencies. Run this environment\'s python -m pip install -r requirements.txt.')
    node = shutil.which('node')
    if not node or not (ROOT / 'frontend/node_modules/vite/bin/vite.js').exists():
        raise RuntimeError('Install Node.js 22.12+ and run npm ci in frontend first.')
    for port in (8000, 5173):
        with socket.socket() as connection:
            if connection.connect_ex(('127.0.0.1', port)) == 0:
                raise RuntimeError(f'Port {port} is already in use. If the app is running, open http://localhost:5173.')
    return node


def main():
    try:
        node = check_setup()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    children = []
    try:
        children.append(subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '8000'], cwd=ROOT))
        deadline = time.monotonic() + 30
        while True:
            if children[0].poll() is not None:
                raise RuntimeError('The backend exited during startup. Check its error above.')
            try:
                with urlopen('http://127.0.0.1:8000/api/health', timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, OSError):
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError('The backend did not become ready within 30 seconds.')
            time.sleep(.25)
        children.append(subprocess.Popen(
            [node, str(ROOT / 'frontend/node_modules/vite/bin/vite.js'), '--host', '127.0.0.1'], cwd=ROOT / 'frontend'))
        print('\nAI Research Agent: http://localhost:5173\nAPI documentation: http://127.0.0.1:8000/docs\nPress Ctrl+C to stop both servers.\n', flush=True)
        while all(child.poll() is None for child in children):
            time.sleep(.5)
        print('A server exited; stopping the other server.', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == '__main__':
    raise SystemExit(main())
