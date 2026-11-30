#!/usr/bin/env python3
"""MY EARTH v0.10.57: adaptive vertical timeline, compact map panel and update resume."""
from pathlib import Path
import hashlib
import subprocess
import sys
root = Path(sys.argv[1]).resolve()
base = root / "app/src/main"
allowed = {
    "AndroidManifest.xml",
    "java/com/earthunlock/app/MainActivity.kt",
    "java/com/earthunlock/app/TimelineActivity.kt",
    "java/com/earthunlock/app/RecordingResume.kt",
} | {"res/" + folder + "/strings.xml" for folder in ("values", "values-ko", "values-ja")}
def protected():
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and str(p.relative_to(base)) not in allowed}
before = protected()
diff = Path(__file__).with_name("v1057-adaptive-dashboard.diff").read_bytes()
subprocess.run(["patch", "-p1", "--batch", "--forward", "--fuzz=0"], cwd=root, input=diff, check=True)
assert protected() == before, "Unrelated tracking, storage, map or cloud-backup sources changed"
