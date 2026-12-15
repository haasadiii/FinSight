"""Restore the original SEC JSON files into sources/sec, verifying their recorded hashes."""

import argparse
import base64
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finsight.engine import ROOT
from finsight.sec_client import sha256
from finsight.sources import stage_upload


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--dest", type=Path, default=ROOT / "sources/sec")
    p.add_argument(
        "--new-data",
        action="store_true",
        help="Use a new empty directory and new hashes; do not claim baseline identity",
    )
    a = p.parse_args()
    dest = a.dest.resolve()
    with tempfile.TemporaryDirectory() as d:
        stage = Path(d) / "sources"
        ticks = stage_upload(
            [{"data": base64.b64encode(x.read_bytes()).decode()} for x in a.files], stage
        )
        h = json.loads((stage / "sha256.json").read_text())
        if a.new_data:
            if dest.exists():
                raise ValueError("New data requires an unused destination")
            shutil.copytree(stage, dest)
        else:
            expected = json.loads((ROOT / "sources/sec/sha256.json").read_text())
            if h != expected:
                raise ValueError(
                    "Uploaded bytes differ from the recorded source hashes; use --new-data with a new destination"
                )
            for name, digest in h.items():
                p = dest / name
                if p.exists() and sha256(p.read_bytes()) != digest:
                    raise ValueError("Refusing to overwrite differing source: " + str(p))
            for name, digest in h.items():
                p = dest / name
                p.parent.mkdir(parents=True, exist_ok=True)
                if not p.exists():
                    shutil.copyfile(stage / name, p)
            if not (dest / "sha256.json").exists():
                shutil.copyfile(stage / "sha256.json", dest / "sha256.json")
        print("Restored", len(h), "files for", ", ".join(ticks), "at", dest)


if __name__ == "__main__":
    main()
