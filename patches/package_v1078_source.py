#!/usr/bin/env python3
"""Package reconstructed v0.10.78 source for owner delivery, excluding signing credentials.
Run only after building and validating the candidate. No publishing or network.
Usage: python patches/package_v1078_source.py source output.zip
"""
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

source = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2]).resolve()
gradle = (source / "app/build.gradle.kts").read_text(encoding="utf-8")
assert 'versionCode = 131' in gradle and 'versionName = "0.10.78"' in gradle
assert (source / "app/src/main/res/drawable-nodpi/my_earth_launch_artwork.webp").is_file()
assert (source / "app/src/main/java/com/earthunlock/app/LaunchIntro.kt").is_file()
assert source not in output.parents, "Do not put the archive inside source"
excluded_names = {
    ".git", ".gradle", ".idea", ".kotlin", "build", "__pycache__", "node_modules",
    "local.properties", "keystore.properties", "google-services.json",
    "signing.properties", "key.properties", ".env", ".DS_Store",
}
excluded_suffixes = {".jks", ".keystore", ".p12", ".pfx", ".pem", ".key", ".apk", ".aab"}
root_files = {"settings.gradle.kts","settings.gradle","build.gradle.kts","build.gradle",
              "gradle.properties","gradlew","gradlew.bat","README.md","LICENSE","NOTICE",
              ".gitignore","gradle.lockfile"}
roots = {"app", "gradle", "scripts"}
selected = []
for file in sorted(source.rglob("*")):
    if not file.is_file() or file.is_symlink():
        continue
    relative = file.relative_to(source)
    if not (relative.parts[0] in roots or str(relative) in root_files):
        continue
    if any(p in excluded_names or p.startswith(".env.") for p in relative.parts):
        continue
    if file.suffix.lower() in excluded_suffixes:
        continue
    if file.name.lower() in {"credentials.json","service-account.json","serviceaccount.json"}:
        continue
    selected.append((file, relative.as_posix()))
names = {name for _,name in selected}
assert "app/build.gradle.kts" in names and "app/src/main/AndroidManifest.xml" in names
assert "app/src/main/res/drawable-nodpi/my_earth_launch_artwork.webp" in names
assert "app/src/main/java/com/earthunlock/app/MainActivity.kt" in names
assert not any("keystore.properties" in name or name.endswith(".jks") for name in names)
notes = """MY EARTH v0.10.78 / versionCode 131 (internal country exploration test)
Reconstructed Android project source. This archive is not a release approval.
For building, restore app/google-services.json for the existing Firebase project.
For signed release, restore the original owner's upload key and keystore.properties
through the existing secure build pipeline. Signing keys, passwords, machine-local
configuration and build caches are intentionally not distributed in this archive.
Never create a new signing key for an update to the existing Play package.
"""
output.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=6) as z:
    for file, name in selected:
        z.write(file, name)
    z.writestr("SOURCE-BUILD-NOTES.txt", notes)
with ZipFile(output) as z:
    assert z.testzip() is None
    assert all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist())
print("Files:", len(selected), "Bytes:", output.stat().st_size)
print("SHA256:", hashlib.sha256(output.read_bytes()).hexdigest())
