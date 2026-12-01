#!/usr/bin/env python3
"""v0.10.61: short-stop GPS continuity without synthetic tracks or schema changes."""
from pathlib import Path
import hashlib, subprocess, sys
root=Path(sys.argv[1]).resolve()
base=root/"app/src/main"
allowed={"java/com/earthunlock/app/"+name+".kt" for name in
         ("LocationTrackingService","PreciseMovementFilter","TrackingPowerPolicy","TrackStore")}
allowed|={"res/"+locale+"/strings.xml" for locale in ("values","values-ko","values-ja")}
def protected():
    return {str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in base.rglob("*") if p.is_file() and str(p.relative_to(base)) not in allowed}
before=protected()
subprocess.run(["patch","-p1","--batch","--forward","--fuzz=0"],cwd=root,
    input=Path(__file__).with_name("v1061-gps-continuity.diff").read_bytes(),check=True)
assert protected()==before,"Unrelated map, backup, manifest, permission or UI code changed"
