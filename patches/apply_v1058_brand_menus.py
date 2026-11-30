#!/usr/bin/env python3
"""MY EARTH v0.10.58: consistent app-owned menus and dialogs."""
from pathlib import Path
import hashlib
import subprocess
import sys
root = Path(sys.argv[1]).resolve()
base = root / "app/src/main"
allowed = {
    "java/com/earthunlock/app/MainActivity.kt",
    "java/com/earthunlock/app/TimelineActivity.kt",
    "java/com/earthunlock/app/BrandDialog.kt",
} | {"res/" + folder + "/strings.xml" for folder in ("values", "values-ko", "values-ja")}
allowed |= {"res/drawable/ic_brand_" + icon + ".xml" for icon in (
    "profile","cloud","location","language","shield","info","check","refresh",
    "restore","gear","delete","record")}
def protected():
    return {str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and str(p.relative_to(base)) not in allowed}
before = protected()
subprocess.run(["patch","-p1","--batch","--forward","--fuzz=0"], cwd=root,
    input=Path(__file__).with_name("v1058-brand-menus.diff").read_bytes(), check=True)
assert protected() == before, "GPS, map, database, manifest, auto-resume or cloud code unexpectedly changed"
