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
test -s previous-1053/app-release.apk
test -s previous-1054/app-release.apk
test -s previous-1055/app-release.apk
test -s previous-1056/app-release.apk
test -s previous-1057/app-release.apk
test -s previous-1058/app-release.apk
test -s previous-1059/app-release.apk
test -s candidate-1060/app-release.apk
test -s platform-test.apk
adb install previous-1053/app-release.apk
launch_check old-1053
ui_find text English tap
sleep 3
ui_find class android.widget.EditText tap
adb shell input text SmokeTest
ui_find text Save tap
sleep 3
ui_find text "Open my map" tap
sleep 2
ui_find text SmokeTest check
adb install platform-test.apk
run_platform_test seed
# First create the historical and daily timeline records using the actual
# previously released signed APK. Then update it without clearing app data.
adb install -r previous-1054/app-release.apk
launch_check upgrade-1054-baseline
ui_find text SmokeTest check
run_platform_test verify
run_platform_test snapshot1054
adb install -r previous-1055/app-release.apk
launch_check upgrade-1055-baseline
run_platform_test verifyPolish
adb install -r previous-1056/app-release.apk
launch_check upgrade-1056-baseline
run_platform_test verifyPolish
adb install -r previous-1057/app-release.apk
launch_check upgrade-1057-baseline
run_platform_test verifyPolish
adb install -r previous-1058/app-release.apk
launch_check upgrade-1058-baseline
run_platform_test verifyPolish
adb install -r previous-1059/app-release.apk
launch_check upgrade-1059-baseline
run_platform_test verifyPolish
adb install -r candidate-1060/app-release.apk
sleep 6
if adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true'; then
  echo 'FAIL: stopped recording restarted on package replacement'; exit 1
fi
echo 'PASS: stopped recording remains stopped on package replacement'
launch_check upgrade-1058
run_platform_test verifyPolish
run_platform_test verifyTimelineRestore
launch_check upgrade-1059-post-storage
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
adb exec-out screencap -p > dashboard-1060.png
ui_find content-desc "App menu" tap
ui_find text "My profile" check
ui_find text "Account and backup" check
ui_find text "Location and recording" check
ui_find text "Language" check
ui_find text "Privacy policy" check
ui_find text "App version 0.10.60" check
adb exec-out screencap -p > menu-1060-en.png
ui_find text "Account and backup" tap
ui_find text "Google account" check
ui_find text "Cloud backup" check
ui_find text "Connect Google account" check
ui_find text "Cloud backup: OFF" check
ui_find text "Google account: not connected" check
ui_find text "Backup scope · Map only" check
adb exec-out screencap -p > account-1060-en.png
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
adb exec-out screencap -p > timeline-1060.png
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
adb exec-out screencap -p > timeline-1060-wide.png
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
adb exec-out screencap -p > timeline-1060-wide-six-weeks.png
adb shell input keyevent 4
adb exec-out screencap -p > dashboard-1060-wide.png
adb shell wm size reset
adb shell wm density reset
sleep 4
ui_find text SmokeTest check
# Switch in the real overflow menu; check Japanese settings, timeline and privacy.
ui_find content-desc "App menu" tap
ui_find text "Language" tap
ui_find text "English" check
python3 - <<'XMLPY'
import xml.etree.ElementTree as ET
root=ET.parse('/tmp/my-earth-smoke.xml')
assert any(n.get('text')=='English' and n.get('selected')=='true' for n in root.iter('node')), 'Selected language not exposed'
XMLPY
adb exec-out screencap -p > language-1060-en.png
ui_find text "日本語" tap
sleep 3
ui_find text "記録開始" check
ui_find content-desc "アプリメニュー" tap
ui_find text "マイプロフィール" check
ui_find text "アプリバージョン 0.10.60" check
adb exec-out screencap -p > settings-1060-ja.png
ui_find text "アカウントとバックアップ" tap
ui_find text "クラウドバックアップ：オフ" check
ui_find text "既存の Google アカウントから復元" check
adb exec-out screencap -p > account-1060-ja.png
adb shell input keyevent 4
ui_find content-desc "私の足あと" tap
ui_find text "月間合計" check
ui_find content-desc "OpenStreetMap contributors" check
adb exec-out screencap -p > timeline-1060-ja.png
ui_find content-desc "記録について" tap
ui_find text "端末内の記録" check
adb shell input keyevent 4
adb shell input keyevent 4
ui_find content-desc "アプリメニュー" tap
ui_find text "プライバシーポリシー" tap
ui_find text "MY EARTH プライバシーポリシー（0.10.60）" check
adb shell input keyevent 4
ui_find content-desc "アプリメニュー" tap
ui_find text "言語設定" tap
ui_find text "한국어" tap
sleep 3
ui_find content-desc "나의 발자취" tap
ui_find text "월간 누적" check
ui_find text "신규 공개 면적" check
ui_find content-desc "OpenStreetMap contributors" check
adb exec-out screencap -p > timeline-1060-ko.png
ui_find content-desc "기록 기준 안내" tap
ui_find text "해당 수치를 확인할 수 없다는 뜻" check
adb shell input keyevent 4
adb shell input keyevent 4
ui_find content-desc "앱 메뉴" tap
ui_find text "계정 및 백업" check
adb exec-out screencap -p > menu-1060-ko.png
ui_find text "계정 및 백업" tap
ui_find text "Google 계정" check
ui_find text "클라우드 백업" check
adb exec-out screencap -p > account-1060-ko.png
adb shell input keyevent 4
ui_find content-desc "앱 메뉴" tap
ui_find text "언어 설정" tap
ui_find text "한국어" check
adb exec-out screencap -p > language-1060-ko.png
ui_find text "English" tap
sleep 3
run_platform_test verifyPolish
adb uninstall com.earthunlock.releaseharness
launch_check timeline-english-restored-1058
ui_find text SmokeTest check
# Pan repeatedly inside the map (relative to actual emulator screen).
read -r width height < <(adb shell wm size | tail -1 | sed -E 's/.* ([0-9]+)x([0-9]+).*/\1 \2/' | tr -d '\r')
for n in $(seq 1 6); do
  adb shell input swipe "$((width/4))" "$((height/3))" "$((width*3/4))" "$((height/3))" 120
  adb shell input swipe "$((width*3/4))" "$((height/3))" "$((width/4))" "$((height*2/5))" 120
done
sleep 4
check_running map-and-timeline-1055
# Exercise background/resume without force stop, then a separate relaunch.
adb shell input keyevent 3
sleep 2
adb shell am start -W -n "$ACT"
sleep 4
ui_find text SmokeTest check
check_running resume-1052
adb shell pm grant "$PKG" android.permission.ACCESS_COARSE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_FINE_LOCATION
adb shell pm grant "$PKG" android.permission.ACCESS_BACKGROUND_LOCATION
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS
# Grant actual permissions in the test emulator, then give separate consent through real UI.
ui_find content-desc "App menu" tap
ui_find text "Location and recording" tap
ui_find text "Precise location allowed" check
ui_find text "Resume recording after reboot or update" check
adb exec-out screencap -p > location-1060-en.png
ui_find text "Configure auto-resume" tap
ui_find text "Status: enabled." check
adb exec-out screencap -p > resume-1060-en.png
ui_find text "Open settings" tap
ui_find text "In app info" check
adb shell input keyevent 4
sleep 2
ui_find text "Start recording" tap
ui_find text "Agree and start" tap
ui_find text "Stop recording" check
adb emu geo fix 128.36 36.14
sleep 7
adb emu geo fix 128.3601 36.1401
sleep 7
check_running recording-1052
# Stationary recording must release the continuous precise request.
adb shell input keyevent 3
sleep 70
adb logcat -d -s MyEarthTracking:I | grep -F 'mode=standby'
foreground_running_later=$(adb shell dumpsys activity services "$PKG")
grep -F 'isForeground=true' <<< "$foreground_running_later"
echo 'PASS: stationary tracking entered standby without ending recording'

foreground_running() {
  adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true' >/dev/null
}
reboot_phone() {
  adb shell input keyevent 3
  adb reboot
  timeout 150 adb wait-for-device
  for n in $(seq 1 90); do
    if [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == "1" ]]; then break; fi
    sleep 3
  done
  [[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" == "1" ]]
  adb shell input keyevent 82
adb shell cmd location set-location-enabled true
  sleep 6
}
# Real reboot: never launch the app before checking the location foreground service.
reboot_phone
for n in $(seq 1 30); do
  if foreground_running; then break; fi
  sleep 2
done
foreground_running
echo 'PASS: enabled prior recording restarted automatically after real reboot without opening app'
for n in $(seq 1 9); do
  adb emu geo fix 128.3606 36.1406
  sleep 5
done
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" check
ui_find text "Stop recording" tap
ui_find text "Start recording" check
sleep 3
if foreground_running; then echo 'FAIL: service still running after explicit stop'; exit 1; fi
reboot_phone
sleep 15
if foreground_running; then echo 'FAIL: explicitly stopped recording restarted'; exit 1; fi
echo 'PASS: explicitly stopped recording remains stopped after a second real reboot'

# Validate actual post-boot location persisted and stop intent survived reboot.
adb install platform-test.apk
run_platform_test verifyRebootFix
adb uninstall com.earthunlock.releaseharness
launch_check relaunch-1052
ui_find text SmokeTest check
# New install: skip is permitted and is durable.
new_user() {
  ui_find text English tap
  sleep 2
  ui_find class android.widget.EditText tap
  adb shell input text NewUser
  ui_find text Save tap
  ui_find text "Make the world your own map." check
  ui_find text "Open my map" check
}
adb uninstall "$PKG"
adb install candidate-1060/app-release.apk
launch_check fresh-1053
new_user
ui_find text "0 of 4 ready" check
ui_find text "ON recommended" check
ui_find text "Open my map" tap
ui_find text "Start recording" check
if foreground_running; then echo "FAIL: skipped onboarding started recording"; exit 1; fi
adb install platform-test.apk
run_platform_test verifyFreshSkip
adb uninstall com.earthunlock.releaseharness
launch_check fresh-skip-relaunch-1053
ui_find text "Start recording" check
echo "PASS: skipped onboarding did not return on relaunch"

# Separate fresh-install scenario: real Google chooser cancellation, location disclosure,
# Android permission dialog, explicit auto-resume consent, and Android settings.
adb shell pm clear "$PKG"
launch_check fresh-consent-1053
new_user
ui_find content-desc "Google account · Set up" tap
sleep 5
check_running fresh-google-chooser-1053
adb shell input keyevent 4
sleep 2
adb shell input keyevent 3
adb shell am start -W -n "$ACT"
ui_find text "Make the world your own map." check
ui_find content-desc "Location permissions · Set up" tap
ui_find text "Location data use" check
ui_find text "Agree and allow location" tap
ui_find text "While using the app" tap
ui_find text "1 of 4 ready" check
if foreground_running; then echo "FAIL: granting location started recording"; exit 1; fi
ui_find content-desc "Resume after reboot · Set up" tap
ui_find text "Resume recording after reboot or update" check
ui_find text "Agree and enable auto-resume" tap
ui_find text "Allow" tap
ui_find text "In app info" check
ui_find text "Open settings" tap
ui_find text "Permissions" tap
ui_find text "Location" tap
ui_find text "Allow all the time" tap
adb shell input keyevent 4
sleep 1
adb shell input keyevent 4
sleep 1
adb shell input keyevent 4
sleep 2
adb shell input keyevent 3
adb shell am start -W -n "$ACT"
ui_find text "2 of 4 ready" check
adb exec-out screencap -p > onboarding-1060.png
ui_find text "Open my map" tap
ui_find text "Start recording" check
if foreground_running; then echo "FAIL: setup started recording"; exit 1; fi
adb install platform-test.apk
run_platform_test verifyFreshSetup
adb uninstall com.earthunlock.releaseharness
launch_check fresh-setup-relaunch-1053
ui_find text "Start recording" check
ui_find text "Start recording" tap
ui_find text "Stop recording" check
foreground_running
ui_find text "Stop recording" tap
ui_find text "Start recording" check
echo "PASS: actual location recording starts only upon explicit user action after onboarding"
# Japanese fresh install: select Japanese first, deny location, then skip.
adb shell pm clear "$PKG"
launch_check fresh-ja-1058
ui_find text "日本語" tap
sleep 2
ui_find class android.widget.EditText tap
adb shell input text NewUser
ui_find text "保存" tap
ui_find text "世界をあなただけの地図に。" check
ui_find text "オンを推奨" check
adb exec-out screencap -p > onboarding-1060-ja.png
ui_find content-desc "位置情報の権限 · 設定" tap
ui_find text "同意して位置情報を許可" tap
# System permission UI follows emulator language, not the app preference.
ui_find text "Don’t allow" tap || ui_find text "Don't allow" tap
ui_find text "正確な位置情報が必要です" check || ui_find text "位置情報の権限" check
adb shell input keyevent 4
ui_find text "地図を開く" tap
ui_find text "記録開始" check
if foreground_running; then echo "FAIL: denied permission started recording"; exit 1; fi
adb install platform-test.apk
run_platform_test verifyDenied
adb uninstall com.earthunlock.releaseharness
# Update while recording on the actual previous signed build. Do not open the
# candidate until Android has restarted the foreground service itself.
adb uninstall "$PKG"
adb install previous-1056/app-release.apk
launch_check active-update-old-1056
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
adb install -r candidate-1060/app-release.apk
for n in $(seq 1 30); do
  if foreground_running; then break; fi
  sleep 2
done
foreground_running
echo 'PASS: active recording resumed after real package replacement without opening app'
for n in $(seq 1 9); do adb emu geo fix 128.4706 36.2506; sleep 5; done
adb shell am start -W -n "$ACT"
ui_find text "Stop recording" tap
ui_find text "Start recording" check
adb install platform-test.apk
run_platform_test verifyUpdateFix
adb uninstall com.earthunlock.releaseharness
echo "All 0.10.60 upgrade, localization, storage, reboot, update, layout, onboarding and permission checks passed."
