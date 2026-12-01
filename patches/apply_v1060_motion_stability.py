#!/usr/bin/env python3
"""Additive, opt-in timeline backup with original map/GPS and branded UI preserved."""
from pathlib import Path
import hashlib
import subprocess
import sys
root = Path(sys.argv[1]).resolve()
base = root / "app/src/main"
allowed = {"java/com/earthunlock/app/" + x + ".kt" for x in
           ("LocationTrackingService","PreciseMovementFilter","TrackingPowerPolicy","TimelineActivity","MainActivity")}
allowed |= {"res/" + f + "/strings.xml" for f in ("values","values-ko","values-ja")}
allowed.add("res/drawable/ic_brand_restore.xml")
def protected():
    return {str(p.relative_to(base)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and str(p.relative_to(base)) not in allowed}
before = protected()
subprocess.run(["patch","-p1","--batch","--forward","--fuzz=0"],cwd=root,
    input=Path(__file__).with_name("v1060-motion-stability.diff").read_bytes(),check=True)
assert protected()==before, "Unrelated map, GPS, manifest, auto-resume or UI code changed"
