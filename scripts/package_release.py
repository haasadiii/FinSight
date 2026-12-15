"""Package complete and lightweight distributions with per-file hashes."""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finsight import __version__  # noqa: E402


def keep(path, thin):
    parts = path.parts
    name = path.name
    if (
        any(k in parts for k in ("__pycache__", ".git", ".venv", "local_state", "cache"))
        or name.endswith((".pyc", ".sqlite-wal", ".sqlite-shm", ".sqlite-journal", ".tmp"))
        or name in (".env", "release_manifest.json")
    ):
        return False
    if thin:
        if parts[:3] in [("sources", "sec", "companyfacts"), ("sources", "sec", "submissions")]:
            return False
        if parts[:2] == ("outputs", "latest") and name in (
            "raw_facts.csv",
            "transformation_log.csv",
            "finsight.sqlite",
        ):
            return False
        if parts[0] == "baseline" and name.endswith(".zip"):
            return False
    return True


def package(dest, thin):
    files = [
        (p.relative_to(ROOT), p)
        for p in ROOT.rglob("*")
        if p.is_file() and keep(p.relative_to(ROOT), thin)
    ]
    hashes = {
        str(n).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest() for n, p in files
    }
    manifest = {
        "edition": "lightweight" if thin else "complete",
        "version": __version__,
        "files": hashes,
        "omitted_from_lightweight": [
            "original SEC JSON",
            "raw observations, transformation logs and SQLite copies",
            "nested original V3 ZIP",
        ]
        if thin
        else [],
    }

    def write(z, n, data):
        zi = zipfile.ZipInfo("FinSight/" + n, date_time=(2026, 12, 15, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o100644 << 16
        z.writestr(zi, data, compresslevel=6)

    with zipfile.ZipFile(dest, "w", allowZip64=True) as z:
        for n, p in sorted(files):
            write(z, n.as_posix(), p.read_bytes())
        write(z, "release_manifest.json", json.dumps(manifest, indent=2, sort_keys=True).encode())
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        for name, digest in hashes.items():
            assert hashlib.sha256(z.read("FinSight/" + name)).hexdigest() == digest, name
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    dest.with_suffix(dest.suffix + ".sha256").write_text(digest + "  " + dest.name + "\n")
    print(dest.name, len(files) + 1, dest.stat().st_size, digest)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT.parent)
    p.add_argument("--thin-only", action="store_true")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if not a.thin_only:
        package(a.out / f"FinSight_{__version__}_Complete.zip", False)
    package(a.out / f"FinSight_{__version__}_GitHub_Release.zip", True)


if __name__ == "__main__":
    main()
