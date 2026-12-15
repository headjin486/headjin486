from pathlib import Path
from PIL import Image
import hashlib
import sys
root=Path(sys.argv[1]); res=root/'app/src/main/res'
asset=Path('assets/my-earth-v1067-icon.png')
assert hashlib.sha256(asset.read_bytes()).hexdigest()=='86a9293b0aae8882bffe613a0249bdc1abb9b9b62213dd186406a1c405f0af1a', 'Approved PNG checksum mismatch'
art=Image.open(asset).convert('RGBA')
assert art.size==(512,512)
background=(1,7,20,255)
canvas=Image.new('RGBA',(1024,1024),background)
inner=art.resize((594,594),Image.Resampling.LANCZOS)
canvas.alpha_composite(inner,(215,215))
canvas.save(res/'drawable-nodpi/my_earth_approved_icon_safezone.png',optimize=True)
art.save(res/'drawable-nodpi/my_earth_approved_icon.png',optimize=True)
art.save(res/'mipmap-nodpi/ic_launcher.png',optimize=True)
(res/'drawable/my_earth_icon_background.xml').write_text('<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">\n    <solid android:color="#010714" />\n</shape>\n',encoding='utf-8')
assert 'my_earth_approved_icon_safezone' in (res/'mipmap-anydpi-v26/ic_launcher.xml').read_text()
for p in [root/'app/build.gradle.kts',root/'scripts/verify-v1061-continuity.py',root/'scripts/verify-play-release-policy.py']:
 s=p.read_text(); assert 'versionCode = 119' in s and 'versionName = "0.10.66"' in s,p
 p.write_text(s.replace('versionCode = 119','versionCode = 120').replace('versionName = "0.10.66"','versionName = "0.10.67"'),encoding='utf-8')
print('v0.10.67 icon resources and version updated')
