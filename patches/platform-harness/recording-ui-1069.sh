#!/usr/bin/env bash
# Isolated 5-1 debug visual smoke test. No production user data or network.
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
adb shell settings put global animator_duration_scale 1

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

# UI interaction uses the compiled draft debug APK.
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
        if [[ "$action" == coords ]]; then printf "%s\n" "$coords"; return 0; fi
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
test -s source/app/build/outputs/apk/debug/app-debug.apk
mkdir -p visual-1069
adb install source/app/build/outputs/apk/debug/app-debug.apk
launch_check fresh-1069
ui_find text English tap
sleep 3
ui_find class android.widget.EditText tap
adb shell input text VisualTest
ui_find text Save tap
sleep 3
ui_find text "Open my map" tap
ui_find text VisualTest check
# Record a short synthetic route on this isolated emulator, never on a real account.
adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_BACKGROUND_LOCATION
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS
adb emu geo fix 128.4000 36.2000
ui_find text "Start recording" tap
ui_find text "Agree and start" tap
ui_find text "Stop recording" check
for n in $(seq 1 5); do
  adb emu geo fix "128.400${n}" "36.200${n}"
  sleep 5
done
ui_find text "Stop recording" tap
ui_find text "Start recording" check
ui_find content-desc "Today route" tap
sleep 3
adb exec-out screencap -p > visual-1069/dashboard.png
adb exec-out screencap -p > visual-1069/dashboard-route-on.png
ui_find content-desc "Today route" tap
adb exec-out screencap -p > visual-1069/dashboard-route-off.png
# Record a real cold start; no artificially extended splash.
adb shell input keyevent KEYCODE_HOME
adb shell am force-stop "$PKG"
sleep 1
adb shell screenrecord --time-limit 8 /sdcard/my-earth-intro.mp4 >/tmp/intro-record.log 2>&1 &
recorder=$!
sleep 1
adb shell am start -W -n "$ACT"
wait "$recorder"
adb pull /sdcard/my-earth-intro.mp4 visual-1069/intro.mp4
check_running cold-1069
# Exercise the real launcher path, not only am start (system surfaces can have
# different starting-window policy). Keep the unedited recording.
adb shell input keyevent KEYCODE_HOME
adb shell am force-stop "$PKG"
sleep 1
size=$(adb shell wm size | tail -1 | tr -d '\r' | grep -oE '[0-9]+x[0-9]+')
width=$(cut -dx -f1 <<< "$size"); height=$(cut -dx -f2 <<< "$size")
adb shell input swipe $((width/2)) $((height*86/100)) $((width/2)) $((height*20/100)) 400
sleep 1
launch_coords=$(ui_find text "MY EARTH" coords)
adb shell screenrecord --time-limit 8 /sdcard/my-earth-launcher-intro.mp4 >/tmp/intro-launcher-record.log 2>&1 &
recorder=$!
sleep 1
adb shell input tap $launch_coords
wait "$recorder"
adb pull /sdcard/my-earth-launcher-intro.mp4 visual-1069/intro-launcher.mp4
check_running launcher-cold-1069
ui_find text VisualTest check
ui_find content-desc Today tap
ui_find text "Newly revealed area" check
adb exec-out screencap -p > visual-1069/today.png
ui_find text Calendar tap
ui_find text "Monthly total" check
adb exec-out screencap -p > visual-1069/calendar.png
adb shell input keyevent 4
ui_find content-desc "App menu" tap
ui_find text "Open-source licences" check
sleep 1
adb exec-out screencap -p > visual-1069/menu.png
adb shell input keyevent 4
adb shell wm size 1440x1552
adb shell wm density 320
sleep 4
ui_find text VisualTest check
adb exec-out screencap -p > visual-1069/dashboard-wide.png
ui_find content-desc Today tap
ui_find text "Newly revealed area" check
adb exec-out screencap -p > visual-1069/today-wide.png
check_running wide-1069
echo 'PASS: compiled 5-1 cold launch, navigation and wide-window smoke; actual art present. Offline tile appearance, release upgrade and physical battery still require separate tests.'

# Independent consent path: simulate a user with the OS permissions granted.
# Actual system reboot tests use an isolated emulator, not production devices.
adb shell wm size reset
adb shell wm density reset
adb shell pm clear "$PKG"
adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_BACKGROUND_LOCATION
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS
adb shell am start -W -n "$ACT"
ui_find text English tap
sleep 3
ui_find class android.widget.EditText tap
adb shell input text RebootTest
ui_find text Save tap
sleep 3
ui_find text "Recommended recording setup" tap
ui_find text "Agree and start recording" tap
sleep 3
ui_find text "Not now" tap
ui_find text "Open my map" tap
ui_find text "Stop recording" check
adb shell input keyevent KEYCODE_HOME
reboot_device() {
  local oldboot newboot
  oldboot=$(adb shell cat /proc/sys/kernel/random/boot_id | tr -d '\r')
  adb reboot
  timeout 180 adb wait-for-device
  for n in $(seq 1 90); do
    newboot=$(adb shell cat /proc/sys/kernel/random/boot_id 2>/dev/null | tr -d '\r' || true)
    if [[ -n "$newboot" && "$newboot" != "$oldboot" &&
        "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == 1 ]]; then break; fi
    sleep 3
  done
  [[ -n "$newboot" && "$newboot" != "$oldboot" ]]
  [[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" == 1 ]]
  adb shell input keyevent 82
}
reboot_device
for n in $(seq 1 30); do
  if adb shell dumpsys activity services "$PKG" | grep -Fq 'isForeground=true'; then break; fi
  sleep 2
done
adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true'
echo 'PASS: actual reboot resumed explicitly requested recording without launching app'
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" tap
ui_find text "Start recording" check
adb shell input keyevent KEYCODE_HOME
reboot_device
sleep 15
if adb shell dumpsys activity services "$PKG" | grep -Fq 'isForeground=true'; then
  echo 'FAIL: explicitly stopped tracking restarted after boot'; exit 1
fi
echo 'PASS: manual recording stop remains stopped after actual reboot'
