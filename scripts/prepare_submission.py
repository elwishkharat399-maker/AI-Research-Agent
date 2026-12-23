"""Package runnable sources, templates, tests and docs; never package local data."""
from datetime import datetime
import hashlib
import os
from pathlib import Path
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = ('backend', 'research_agent', 'frontend', 'scripts', 'tests', 'docs')
ROOT_FILES = ('.env.example', '.gitignore', 'README.md', 'app.py', 'run.py',
              'start.ps1', 'requirements.txt', 'requirements-tested.txt', 'pytest.ini')
EXCLUDED_DIRS = {'node_modules', 'dist', 'build', 'data', 'tmp', 'submission',
                 '__pycache__', 'playwright-report', 'test-results', 'coverage', 'htmlcov', 'venv'}
EXCLUDED_SUFFIXES = {'.pyc', '.pyo', '.log', '.db', '.db-journal', '.db-wal', '.db-shm',
                     '.sqlite', '.sqlite3', '.zip', '.pem', '.key', '.pfx', '.p12'}


def source_files():
    for name in ROOT_FILES:
        path = ROOT / name
        if not path.is_file():
            raise RuntimeError(f'Required submission file is missing: {name}')
        yield path
    for name in SOURCE_DIRS:
        for folder, directories, files in os.walk(ROOT / name, followlinks=False):
            directories[:] = sorted(d for d in directories if not d.startswith('.')
                                    and d not in EXCLUDED_DIRS and not (Path(folder) / d).is_symlink())
            for filename in sorted(files):
                path = Path(folder) / filename
                if filename.startswith('.') or path.suffix.lower() in EXCLUDED_SUFFIXES or path.is_symlink():
                    continue
                yield path


def main():
    # Refuse to package a known local credential accidentally pasted into a source.
    secrets = []
    env_file = ROOT / '.env'
    if env_file.exists():
        for line in env_file.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            name, separator, value = line.partition('=')
            name = name.strip().upper()
            value = value.strip().strip('\"\'')
            credential = name.endswith(('_API_KEY', '_ACCESS_TOKEN', '_AUTH_TOKEN', '_SECRET', '_PASSWORD'))
            if separator and credential and len(value) >= 12:
                secrets.append(value.encode('utf-8'))
    files = list(source_files())
    for path in files:
        content = path.read_bytes()
        if any(secret in content for secret in secrets):
            raise RuntimeError(f'Local credential found in {path.relative_to(ROOT)}; ZIP was not created.')
    output = ROOT / 'submission'
    output.mkdir(exist_ok=True)
    archive_path = output / f'AI-Research-Agent-{datetime.now():%Y%m%d-%H%M%S}.zip'
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            name = 'ai-research-agent/' + path.relative_to(ROOT).as_posix()
            info = zipfile.ZipInfo(name, datetime.fromtimestamp(path.stat().st_mtime).timetuple()[:6])
            # Do not transfer the checkout's Windows Read-only bits to recipients.
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None or len(archive.infolist()) != len(files):
            raise RuntimeError('ZIP verification failed.')
    print(f'ZIP: {archive_path}')
    print(f'Files: {len(files)}; bytes: {archive_path.stat().st_size}')
    print(f'SHA256: {hashlib.sha256(archive_path.read_bytes()).hexdigest()}')
    print('Excluded local data/backups, environments, dependencies, build outputs, caches and secrets.')


if __name__ == '__main__':
    main()
