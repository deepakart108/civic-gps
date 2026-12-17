"""Assemble the static site: site/ plus the published data snapshot into dist/."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(out: Path = ROOT / "dist") -> Path:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "site", out)
    (out / "data").mkdir()
    for name in ("latest.json", "status.json"):
        src = ROOT / "data" / name
        if not src.exists():
            sys.exit(f"Missing {src}; run `python -m pipeline.refresh` first.")
        shutil.copy2(src, out / "data" / name)
    # World Benchmarks are optional: the tab says so if the file is not there yet.
    bench = ROOT / "data" / "benchmarks.json"
    if bench.exists():
        shutil.copy2(bench, out / "data" / "benchmarks.json")
    (out / ".nojekyll").write_text("")
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"))
