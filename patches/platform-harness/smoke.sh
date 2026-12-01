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
test -s previous-1058/app-release.apk
test -s candidate-1061/app-release.apk
test -s platform-test.apk
adb install previous-1058/app-release.apk
launch_check old-1058
ui_find text English tap
sleep 3
ui_find class android.widget.EditText tap
adb shell input text SmokeTest
ui_find text Save tap
sleep 3
ui_find text "Open my map" tap
ui_find text SmokeTest check
adb install platform-test.apk
run_platform_test seed58
adb install -r candidate-1061/app-release.apk
sleep 6
if adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true'; then
  echo 'FAIL: stopped recording restarted on package replacement'; exit 1
fi
echo 'PASS: direct 0.10.58 to 0.10.61 stopped update did not start recording'
launch_check direct-upgrade-1058
run_platform_test verifyPolish
run_platform_test verifyTimelineRestore
run_platform_test verifyDepartureAnchor
launch_check post-storage
ui_find text SmokeTest check
ui_find text "Revealed area" check
python3 - <<'XMLPY'
import re,xml.etree.ElementTree as ET
nodes=list(ET.parse('/tmp/my-earth-smoke.xml').iter('node'))
def one(field, value):
    for node in nodes:
        if node.get(field)==value:
            return [int(x) for x in re.findall(r'\d+',node.get('bounds',''))]
    raise AssertionError(value+' not visible')
area=one('text','Revealed area')
timeline=one('content-desc','My footsteps')
record=one('text','Start recording')
assert timeline[0]>area[0] and record[0]==timeline[0] and record[1]>=timeline[3], 'Expected stacked right-side controls'
assert not any(n.get('content-desc')=='Account and backup' for n in nodes), 'Duplicate account entry on main screen'
XMLPY
adb exec-out screencap -p > dashboard-1061.png
ui_find content-desc "App menu" tap
ui_find text "My profile" check
ui_find text "Account and backup" check
ui_find text "Location and recording" check
ui_find text "Language" check
ui_find text "Privacy policy" check
ui_find text "App version 0.10.61" check
adb exec-out screencap -p > menu-1061-en.png
ui_find text "Account and backup" tap
ui_find text "Google account" check
ui_find text "Cloud backup" check
ui_find text "Connect Google account" check
ui_find text "Cloud backup: OFF" check
ui_find text "Google account: not connected" check
ui_find text "Backup scope · Map only" check
adb exec-out screencap -p > account-1061-en.png
ui_find text "Backup scope · Map only" tap
ui_find text "Footsteps are not currently synchronized" check
ui_find text "Close" tap
ui_find text "Manage account" tap
ui_find text "Delete account and cloud data" check
adb shell input keyevent 4
ui_find content-desc "App menu" tap
ui_find text "Account and backup" tap
ui_find text "Restore from existing Google account" tap
ui_find text "Footsteps can be restored only" check
adb shell input keyevent 4
# Check actual Google chooser intent, without using any real account.
ui_find content-desc "App menu" tap
ui_find text "Account and backup" tap
ui_find text "Connect Google account" tap
sleep 4
check_running google-sign-in-intent-1058
adb shell input keyevent 4
sleep 2
adb shell am start -W -n "$ACT"
sleep 2
# Exercise real timeline menu, current-day distance/area, and date navigation.
ui_find content-desc "My footsteps" tap
ui_find text "Monthly total" check
ui_find text "My footsteps" check
ui_find text "Newly revealed area" check
ui_find content-desc "OpenStreetMap contributors" check
ui_find content-desc "Zoom in" check
ui_find content-desc "Zoom out" check
adb exec-out screencap -p > timeline-1061.png
ui_find content-desc "Zoom in" tap
ui_find content-desc "Zoom out" tap
ui_find content-desc "About timeline records" tap
ui_find text "A dash" check
adb shell input keyevent 4
ui_find content-desc "Previous month" tap
ui_find text "No local records for this date" check
ui_find content-desc "Next month" tap
ui_find text "Monthly total" check
adb shell input keyevent 4
sleep 2
ui_find text SmokeTest check
# Unfold while timeline is already visible, not only after navigating from dashboard.
ui_find content-desc "My footsteps" tap
ui_find text "Monthly total" check
adb shell wm size 1440x1552
adb shell wm density 320
sleep 4
ui_find text "Monthly total" check
ui_find text "Newly revealed area" check
ui_find content-desc "OpenStreetMap contributors" check
adb exec-out screencap -p > timeline-1061-wide.png
python3 - <<'XMLPY'
import xml.etree.ElementTree as ET
root=ET.parse('/tmp/my-earth-smoke.xml')
scrolls=[n for n in root.iter('node') if n.get('class')=='android.widget.ScrollView']
assert scrolls and all(n.get('scrollable')=='false' for n in scrolls), 'Unfolded vertical timeline still scrolls'
XMLPY
# Return to folded dimensions without leaving timeline, then test direct unfolded entry.
adb shell wm size reset
adb shell wm density reset
sleep 4
ui_find text "Monthly total" check
adb shell input keyevent 4
adb shell wm size 1440x1552
adb shell wm density 320
sleep 4
ui_find content-desc "My footsteps" tap
ui_find text "Monthly total" check
# Use a real six-week calendar month; check the bottom metrics without swiping.
steps=$(python3 - <<'CALPY'
import calendar,datetime
d=datetime.date.today()
c=calendar.Calendar(6)
for n in range(1,13):
    a=d.replace(day=1)-datetime.timedelta(days=1)
    d=a
    if len(c.monthdayscalendar(d.year,d.month))==6:
        print(n); break
CALPY
)
for n in $(seq 1 "$steps"); do ui_find content-desc "Previous month" tap; done
ui_find text "Newly revealed area" check
python3 - <<'XMLPY'
import xml.etree.ElementTree as ET
root=ET.parse('/tmp/my-earth-smoke.xml')
scrolls=[n for n in root.iter('node') if n.get('class')=='android.widget.ScrollView']
assert scrolls and all(n.get('scrollable')=='false' for n in scrolls), 'Six-week unfolded timeline still scrolls'
XMLPY
adb exec-out screencap -p > timeline-1061-wide-six-weeks.png
adb shell input keyevent 4
adb exec-out screencap -p > dashboard-1061-wide.png
adb shell wm size reset
adb shell wm density reset
sleep 4
ui_find text SmokeTest check
ui_find text SmokeTest check
adb uninstall com.earthunlock.releaseharness
adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_BACKGROUND_LOCATION
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS
ui_find text "Start recording" tap
ui_find text "Agree and start" tap
ui_find text "Stop recording" check
# Real motion from cold start, no synthetic straight-line history injected.
adb logcat -c
adb shell input keyevent 3
for n in $(seq 1 8); do
  adb emu geo fix "128.400${n}" "36.200${n}"
  sleep 5
done
# Exactly five minutes of stationary input. Keep a real measured parking fix.
for n in $(seq 1 43); do
  adb emu geo fix 128.4008 36.2008
  sleep 7
done
adb logcat -d -s MyEarthTracking:I | tee /tmp/parking-modes.txt
grep -F 'mode=hold' /tmp/parking-modes.txt
if grep -F 'mode=standby' /tmp/parking-modes.txt; then echo 'FAIL: five-minute stop entered deep standby';exit 1;fi
echo 'PASS: five-minute stop retained precise holding mode'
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
adb exec-out screencap -p > timeline-1061-parking-route.png
adb shell input keyevent 4
# Cold, stationary/no confirmed trip should still enter deep standby after 60 seconds.
ui_find text "Start recording" tap
ui_find text "Stop recording" check
adb logcat -c
adb shell input keyevent 3
for n in $(seq 1 12); do adb emu geo fix 128.4015 36.2015; sleep 7; done
adb logcat -d -s MyEarthTracking:I | grep -F 'mode=standby'
adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true'
echo 'PASS: cold stationary recording entered deep standby while remaining enabled'
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" tap
ui_find text "Start recording" check
new_user() {
  ui_find text English tap
  sleep 2
  ui_find class android.widget.EditText tap
  adb shell input text NewUser
  ui_find text Save tap
  ui_find text "Make the world your own map." check
  ui_find text "Open my map" check
}
foreground_running() {
  adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true' >/dev/null
}
test -s previous-1058/app-release.apk
test -s candidate-1061/app-release.apk
test -s platform-test.apk
# Update while recording on the actual previous signed build. Do not open the
# candidate until Android has restarted the foreground service itself.
adb uninstall "$PKG" || true
adb install previous-1058/app-release.apk
launch_check active-update-old-1058
new_user
ui_find text "Open my map" tap
adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_BACKGROUND_LOCATION
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS
ui_find content-desc "App menu" tap
ui_find text "Location and recording" tap
ui_find text "Resume recording after reboot" tap
ui_find text "Agree and enable auto-resume" tap
ui_find text "In app info" check
adb shell input keyevent 4
ui_find text "Start recording" tap
ui_find text "Agree and start" tap
ui_find text "Stop recording" check
adb emu geo fix 128.4701 36.2501
sleep 7
foreground_running
adb shell input keyevent 3
adb install -r candidate-1061/app-release.apk
for n in $(seq 1 30); do
  if foreground_running; then break; fi
  sleep 2
done
foreground_running
echo 'PASS: active recording resumed after real package replacement without opening app'
# Simulate continuous real travel, rather than a single uncorroborated jump.
# Exact same signed candidate APK and permission state as the original test.
for n in $(seq 2 8); do
  adb emu geo fix "128.470${n}" "36.250${n}"
  sleep 5
done
for n in $(seq 1 3); do adb emu geo fix 128.4708 36.2508; sleep 3; done
adb logcat -d -s MyEarthTracking:I | tail -30 || true
adb shell dumpsys location | grep -E "com.earthunlock.app|fused" | tail -25 || true
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" tap
ui_find text "Start recording" check
adb install platform-test.apk
run_platform_test verifyUpdateFix
adb uninstall com.earthunlock.releaseharness
echo "PASS: exact 0.10.61 signed APK active-update GPS regression"
