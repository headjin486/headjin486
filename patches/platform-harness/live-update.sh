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
ui_find text "Configure auto-resume" tap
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

# Confirm real reboot resumption using the same exact signed APK.
adb shell am start -W -n "$ACT"
ui_find text "Start recording" tap
ui_find text "Stop recording" check
adb shell input keyevent 3
reboot_phone() {
  adb reboot
  timeout 150 adb wait-for-device
  for n in $(seq 1 90); do
    if [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == "1" ]]; then break; fi
    sleep 3
  done
  [[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" == "1" ]]
  adb shell input keyevent 82
  adb shell cmd location set-location-enabled true
  sleep 5
}
reboot_phone
for n in $(seq 1 30); do
  if foreground_running; then break; fi
  sleep 2
done
foreground_running
echo 'PASS: active recording resumed after real reboot without opening app'
for n in $(seq 1 8); do
  adb emu geo fix "128.360${n}" "36.140${n}"
  sleep 5
done
for n in $(seq 1 3); do adb emu geo fix 128.3608 36.1408; sleep 3; done
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" tap
ui_find text "Start recording" check
adb shell input keyevent 3
reboot_phone
sleep 15
if foreground_running; then echo 'FAIL: explicit stop did not survive reboot'; exit 1; fi
adb install platform-test.apk
run_platform_test verifyRebootFix
adb uninstall com.earthunlock.releaseharness
echo 'PASS: recorded fresh fixes after real reboot; explicit stop survived second reboot'
