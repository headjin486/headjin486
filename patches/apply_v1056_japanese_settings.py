#!/usr/bin/env python3
"""MY EARTH v0.10.56: localized UI, consent-safe first-run recommendation and timeline layout."""
from pathlib import Path
import hashlib
import subprocess
import sys
root = Path(sys.argv[1]).resolve()
base = root / "app/src/main"
allowed = {
    "java/com/earthunlock/app/" + name + ".kt" for name in (
        "AppLocale", "FirebaseBackupManager", "FirstRunSetupPanel", "MainActivity",
        "PrivacyPolicyActivity", "RecordingResume", "TimelineActivity")
} | {"res/" + folder + "/strings.xml" for folder in ("values","values-ko","values-ja")}
def protected():
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and str(p.relative_to(base)) not in allowed}
before = protected()
diff = Path(__file__).with_name("v1056-japanese-settings.diff").read_bytes()
subprocess.run(["patch", "-p1", "--batch", "--forward", "--fuzz=0"], cwd=root, input=diff, check=True)
assert protected() == before, "Non-UI source, storage, tracking service, manifest or map data changed"
