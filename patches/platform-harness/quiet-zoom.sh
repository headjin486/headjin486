#!/usr/bin/env bash
# Real Android 16 startup gate for signed release builds; no real user data.
set -euo pipefail
PKG=com.earthunlock.app
ACT="$PKG/.MainActivity"
API_IMAGE='system-images;android-36;google_apis;x86_64'
AVD=my_earth_startup
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK not available}}"
export PATH="$SDK/emulator:$SDK/platform-tools:$PATH"
# Use one explicit AVD directory for both SDK manager and emulator.
export ANDROID_AVD_HOME="${RUNNER_TEMP:-/tmp}/my-earth-avds"
mkdir -p "$ANDROID_AVD_HOME"

sudo chmod a+rw /dev/kvm
sdkmanager --install "emulator" "$API_IMAGE"
printf 'no\n' | avdmanager create avd --force -n "$AVD" -k "$API_IMAGE" --device pixel_6 -p "$ANDROID_AVD_HOME/$AVD.avd"
if [[ ! -f "$ANDROID_AVD_HOME/$AVD.ini" && -f "$ANDROID_AVD_HOME/$AVD.avd/config.ini" ]]; then
  printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-36\n' "$ANDROID_AVD_HOME/$AVD.avd" > "$ANDROID_AVD_HOME/$AVD.ini"
fi
ls -la "$ANDROID_AVD_HOME"
test -f "$ANDROID_AVD_HOME/$AVD.avd/config.ini"
test -f "$ANDROID_AVD_HOME/$AVD.ini"
emulator -accel-check
emulator -list-avds
adb start-server
# Print startup diagnostics even when adb can't see the emulator.
LOG=/tmp/my-earth-emulator.log
emulator -avd "$AVD" -port 5554 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader -memory 2048 -camera-back none -camera-front none -verbose </dev/null >"$LOG" 2>&1 &
EMULATOR_PID=$!
cleanup() {
  result=$?
  if [[ "$result" -ne 0 ]]; then
    echo "Emulator / startup gate failed (exit $result)"
    adb logcat -b crash -d || true
    adb logcat -d -s AndroidRuntime:E | tail -100 || true
    tail -100 "$LOG" || true
    adb devices -l || true
    df -h || true
  fi
  adb emu kill >/dev/null 2>&1 || true
  kill "$EMULATOR_PID" >/dev/null 2>&1 || true
}
trap cleanup EXIT
for n in $(seq 1 90); do
  kill -0 "$EMULATOR_PID" 2>/dev/null || { echo "Emulator exited during boot"; exit 1; }
  if [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == "1" ]]; then break; fi
  sleep 3
done
[[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == "1" ]] || { echo "Emulator did not boot"; exit 1; }
adb shell input keyevent 82
adb shell cmd location set-location-enabled true
adb shell svc wifi disable
adb shell svc data disable
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0

launch_check() {
  local label="$1"
  adb shell am force-stop "$PKG"
  adb logcat -b crash -c
  adb shell am start -W -n "$ACT"
  sleep 8
  adb logcat -b crash -d > "/tmp/my-earth-$label-crash.txt"
  if grep -F "Process: $PKG" "/tmp/my-earth-$label-crash.txt"; then
    cat "/tmp/my-earth-$label-crash.txt"
    echo "FAILED: $label crashed"
    return 1
  fi
  adb shell pidof "$PKG" || { echo "FAILED: $label not running"; return 1; }
  adb shell dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity' | grep -F "$PKG" || { echo "FAILED: $label not resumed"; return 1; }
  echo "PASS: $label launched and remains visible"
}

# UI interaction uses the real signed APK, not a mock or debug build.
ui_find() {
  local field="$1" target="$2" action="$3"
  for attempt in $(seq 1 5); do
    if adb shell uiautomator dump /sdcard/my-earth-smoke.xml >/dev/null 2>&1 && adb pull /sdcard/my-earth-smoke.xml /tmp/my-earth-smoke.xml >/dev/null 2>&1; then
      local coords
      if coords=$(python3 - "$field" "$target" <<'XMLPY'
import sys,re,xml.etree.ElementTree as ET
field,target=sys.argv[1:]
candidates=[]
for node in ET.parse('/tmp/my-earth-smoke.xml').iter('node'):
    value=node.attrib.get(field,'')
    if target.casefold() in value.casefold():
        nums=list(map(int,re.findall(r'\d+',node.attrib.get('bounds',''))))
        if len(nums)==4 and nums[2]>nums[0] and nums[3]>nums[1]:
            candidates.append((value.casefold()!=target.casefold(),(nums[2]-nums[0])*(nums[3]-nums[1]),(nums[0]+nums[2])//2,(nums[1]+nums[3])//2))
if candidates:
    _,_,x,y=sorted(candidates)[0]
    print(x,y)
    sys.exit(0)
sys.exit(1)
XMLPY
      ); then
        if [[ "$action" == tap ]]; then adb shell input tap $coords; fi
        echo "PASS: UI $action found $target"
        return 0
      fi
    fi
    sleep 2
  done
  echo "FAILED: UI $target not found"
  cat /tmp/my-earth-smoke.xml || true
  return 1
}
check_running() {
  local label="$1"
  adb logcat -b crash -d > "/tmp/my-earth-$label-crash.txt"
  if grep -F "Process: $PKG" "/tmp/my-earth-$label-crash.txt"; then
    cat "/tmp/my-earth-$label-crash.txt"
    return 1
  fi
  adb shell pidof "$PKG"
  echo "PASS: $label remains running"
}

run_platform_test() {
  local mode="$1"
  adb shell am instrument -w -r -e mode "$mode" com.earthunlock.releaseharness/com.earthunlock.releaseharness.ReleaseHarness | tee "/tmp/my-earth-$mode.txt"
  grep -F 'INSTRUMENTATION_CODE: -1' "/tmp/my-earth-$mode.txt"
  grep -F 'PASS:' "/tmp/my-earth-$mode.txt"
}
test -s previous-1064/app-release.apk
test -s candidate-1065/app-release.apk
test -s platform-test.apk
adb install previous-1064/app-release.apk
launch_check old-1064
ui_find text English tap
sleep 3
ui_find class android.widget.EditText tap
adb shell input text SmokeTest
ui_find text Save tap
sleep 3
ui_find text "Open my map" tap
ui_find text SmokeTest check
adb install platform-test.apk
run_platform_test seed64
adb install -r candidate-1065/app-release.apk
sleep 6
if adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true'; then
  echo 'FAIL: stopped recording restarted on package replacement'; exit 1
fi
echo 'PASS: direct 0.10.64 to 0.10.65 stopped update did not start recording'
launch_check direct-upgrade-1064
run_platform_test verifyPolish
run_platform_test verifyTimelineRestore
run_platform_test verifyDepartureAnchor
launch_check post-storage
ui_find text SmokeTest check
ui_find text "Revealed area" check
ui_find content-desc "App menu" tap
ui_find text "Open-source licences" tap
ui_find text "osmdroid 6.1.20" check
adb exec-out screencap -p > license-1065.png
ui_find text "Close" tap
check_zoom() {
  local label="$1" dims w h coords
  dims=$(adb shell wm size | tail -1 | tr -d '\r' | grep -oE '[0-9]+x[0-9]+')
  w=${dims%x*}; h=${dims#*x}
  adb shell input swipe $((w/3)) $((h/2)) $((w/2)) $((h/2)) 250
  adb exec-out screencap -p > "$label.png"
  # Screenshot capture and Android's idle detection can outlast the 3.5s
  # auto-hide. Refresh once before each hierarchy capture, never skip geometry.
  local visible=0
  for attempt in $(seq 1 3); do
    if adb shell "input swipe $((w/3)) $((h/2)) $((w/2)) $((h/2)) 150; uiautomator dump /sdcard/my-earth-smoke.xml" >/dev/null 2>&1 &&
       adb pull /sdcard/my-earth-smoke.xml /tmp/my-earth-smoke.xml >/dev/null 2>&1 &&
       grep -Fq 'content-desc="Zoom in"' /tmp/my-earth-smoke.xml &&
       grep -Fq 'content-desc="Zoom out"' /tmp/my-earth-smoke.xml; then
      visible=1; break
    fi
    sleep 1
  done
  [[ "$visible" == 1 ]] || { echo "FAIL: $label zoom buttons absent in 3 captures"; cat /tmp/my-earth-smoke.xml || true; return 1; }
  coords=$(python3 - <<'XMLPY'
import re,xml.etree.ElementTree as ET
nodes=list(ET.parse('/tmp/my-earth-smoke.xml').iter('node'))
def bounds(field,value):
    for n in nodes:
        if n.get(field)==value:
            return [int(x) for x in re.findall(r'\d+',n.get('bounds',''))]
    raise AssertionError(value+' not visible after drag')
plus=bounds('content-desc','Zoom in')
minus=bounds('content-desc','Zoom out')
area=bounds('text','Revealed area')
timeline=bounds('content-desc','My footsteps')
assert plus[0]==minus[0] and plus[2]==minus[2] and plus[3]<=minus[1]
assert minus[3]<min(area[1],timeline[1]), 'Zoom control overlaps dashboard'
assert plus[2]>=timeline[2] and plus[0]>=timeline[0], 'Controls not right aligned'
assert plus[2]-plus[0]==plus[3]-plus[1], 'Zoom control not square'
print((plus[0]+plus[2])//2,(plus[1]+plus[3])//2,(minus[0]+minus[2])//2,(minus[1]+minus[3])//2)
XMLPY
)
  echo "PASS: $label stacked square zoom controls clear above dashboard: $coords"
  read -r px py mx my <<< "$coords"
  adb shell input swipe $((w/3)) $((h/2)) $((w/3+15)) $((h/2)) 150
  adb shell input tap "$px" "$py"
  sleep 1
  adb shell input tap "$mx" "$my"
  sleep 6
  adb shell uiautomator dump /sdcard/my-earth-smoke.xml >/dev/null
  adb pull /sdcard/my-earth-smoke.xml /tmp/my-earth-smoke.xml >/dev/null
  python3 - <<'XMLPY'
import xml.etree.ElementTree as ET
assert not any(n.get('content-desc') in ('Zoom in','Zoom out') for n in ET.parse('/tmp/my-earth-smoke.xml').iter('node')), 'Zoom controls did not hide'
XMLPY
  echo "PASS: $label idle controls hidden after use"
}
check_zoom dashboard-1065-zoom
adb shell wm size 1440x1552
adb shell wm density 320
sleep 4
ui_find text SmokeTest check
check_zoom dashboard-1065-wide-zoom
adb shell wm size reset
adb shell wm density reset
sleep 4
ui_find content-desc "My footsteps" tap
ui_find text "Monthly total" check
ui_find text "Newly revealed area" check
ui_find content-desc "Zoom in" check
ui_find content-desc "Zoom out" check
adb exec-out screencap -p > timeline-1065-zoom.png
ui_find content-desc "Zoom in" tap
ui_find content-desc "Zoom out" tap
adb shell input keyevent 4
ui_find text SmokeTest check
adb uninstall com.earthunlock.releaseharness
adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_BACKGROUND_LOCATION
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS
adb emu geo fix 128.4000 36.2000
ui_find text "Start recording" tap
ui_find text "Agree and start" tap
ui_find text "Stop recording" check
adb logcat -c
adb shell input keyevent 3
for n in $(seq 1 4); do
  adb emu geo fix "128.400${n}" "36.200${n}"
  sleep 5
done
# One-minute signal: remain in the fast request, resume from measured fixes.
for n in $(seq 1 12); do adb emu geo fix 128.4004 36.2004; sleep 5; done
if adb logcat -d -s MyEarthTracking:I | grep -E 'mode=standby|mode=hold'; then
  echo 'FAIL: short signal stop left fast mode'; exit 1
fi
for n in $(seq 5 8); do
  adb emu geo fix "128.400${n}" "36.200${n}"
  sleep 5
done
# Five-minute parking: remain precise, then check the actual stored route.
for n in $(seq 1 60); do adb emu geo fix 128.4008 36.2008; sleep 5; done
adb logcat -d -s MyEarthTracking:I | tee /tmp/parking-modes.txt
grep -F 'mode=hold' /tmp/parking-modes.txt
if grep -F 'mode=standby' /tmp/parking-modes.txt; then
  echo 'FAIL: five-minute stop entered deep standby'; exit 1
fi
for n in $(seq 9 15); do
  LAT=$(python -c "print(f'{36.2+$n/10000:.6f}')")
  LON=$(python -c "print(f'{128.4+$n/10000:.6f}')")
  adb emu geo fix "$LON" "$LAT"
  sleep 5
done
for n in $(seq 1 3); do adb emu geo fix 128.4015 36.2015; sleep 3; done
adb logcat -d -s MyEarthTracking:I | tee /tmp/restart-modes.txt
grep -F 'mode=precise' /tmp/restart-modes.txt
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" tap
ui_find text "Start recording" check
adb install platform-test.apk
run_platform_test verifyParkingRoute
run_platform_test verifyTimelineRestore
adb uninstall com.earthunlock.releaseharness
launch_check post-drive
ui_find content-desc "My footsteps" tap
ui_find text "Newly revealed area" check
adb exec-out screencap -p > timeline-1065-zoom.png
adb shell input keyevent 4
# Separate cold-start/standby notification test; keep the normal schedule.
adb emu geo fix 128.4015 36.2015
ui_find text "Start recording" tap
ui_find text "Stop recording" check
adb logcat -c
adb shell dumpsys notification --noredact > /tmp/notification-start.txt
adb shell input keyevent 3
for n in $(seq 1 12); do adb emu geo fix 128.4015 36.2015; sleep 7; done
adb logcat -d -s MyEarthTracking:I | tee /tmp/quiet-modes.txt
grep -F 'mode=standby' /tmp/quiet-modes.txt
adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true'
adb shell dumpsys notification --noredact > /tmp/notification-standby.txt
for n in $(seq 16 36); do
  LAT=$(python -c "print(f'{36.2+$n/10000:.6f}')")
  LON=$(python -c "print(f'{128.4+$n/10000:.6f}')")
  adb emu geo fix "$LON" "$LAT"
  sleep 5
  adb logcat -d -s MyEarthTracking:I > /tmp/quiet-modes.txt
  if grep -Fq 'mode=precise' /tmp/quiet-modes.txt; then break; fi
done
grep -F 'mode=precise' /tmp/quiet-modes.txt
adb shell dumpsys notification --noredact > /tmp/notification-precise.txt
python3 - <<'PY'
import re
from pathlib import Path
def snapshot(name):
    s=Path('/tmp/notification-'+name+'.txt').read_text()
    for record in re.split(r'(?m)^\s*NotificationRecord\(',s)[1:]:
        first=record.splitlines()[0]
        if 'pkg=com.earthunlock.app' in first and re.search(r'\bid=41\b',first):
            update=re.search(r'\b(?:mUpdateTimeMs|postTime)\s*[=:]\s*(\d+)',record)
            if update:
                assert 'MY EARTH is recording your footsteps' in record
                return update.group(1)
            print('Active notification record fields:',record[:3500])
            raise AssertionError('No active notification update timestamp')
    raise AssertionError('No active recording notification in '+name)
times=[snapshot(name) for name in ('start','standby','precise')]
assert len(set(times))==1, 'Notification was reposted: '+str(times)
print('PASS: same foreground notification update timestamp across standby and precision:',times[0])
PY
adb shell cmd statusbar expand-notifications
sleep 1
adb exec-out screencap -p > notification-1065.png
adb shell cmd statusbar collapse
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" tap
ui_find text "Start recording" check
sleep 2
if adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true'; then
  echo 'FAIL: explicit stop left foreground recording active'; exit 1
fi
echo 'PASS: exact 0.10.64 signed APK direct upgrade, map UI and foreground notification regression'

