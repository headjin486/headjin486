#!/usr/bin/env bash
set -euo pipefail
PKG=com.earthunlock.app
ACT="$PKG/.MainActivity"
API_IMAGE='system-images;android-36;google_apis;x86_64'
AVD=my_earth_policy_demo
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:?Android SDK unavailable}}"
export PATH="$SDK/emulator:$SDK/platform-tools:$PATH"
export ANDROID_AVD_HOME="${RUNNER_TEMP:-/tmp}/my-earth-avds"
mkdir -p "$ANDROID_AVD_HOME" footage
sudo chmod a+rw /dev/kvm
sdkmanager --install emulator "$API_IMAGE"
printf 'no\n' | avdmanager create avd --force -n "$AVD" -k "$API_IMAGE" --device pixel_6 -p "$ANDROID_AVD_HOME/$AVD.avd"
if [[ ! -f "$ANDROID_AVD_HOME/$AVD.ini" ]]; then
  printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-36\n' "$ANDROID_AVD_HOME/$AVD.avd" > "$ANDROID_AVD_HOME/$AVD.ini"
fi
adb start-server
emulator -avd "$AVD" -port 5554 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader -memory 2048 -camera-back none -camera-front none </dev/null >/tmp/my-earth-video-emulator.log 2>&1 &
EPID=$!
cleanup(){
  code=$?
  if [ "$code" -ne 0 ]; then
    adb exec-out screencap -p > footage/failure.png || true
    adb logcat -b crash -d | tail -100 || true
    tail -60 /tmp/my-earth-video-emulator.log || true
  fi
  adb emu kill >/dev/null 2>&1 || true
  kill "$EPID" >/dev/null 2>&1 || true
}
trap cleanup EXIT
wait_boot(){
  timeout 150 adb wait-for-device
  for n in $(seq 1 90); do
    if [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == 1 ]]; then break; fi
    sleep 3
  done
  [[ "$(adb shell getprop sys.boot_completed | tr -d '\r')" == 1 ]]
  adb shell input keyevent 82
  sleep 3
}
wait_boot
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
adb shell cmd location set-location-enabled true
adb install candidate-1052/app-release.apk
adb shell am start -W -n "$ACT"
sleep 4
# UI state is read from the genuine installed APK and Android settings.
ui_find(){
  local field="$1" target="$2" action="${3:-check}"
  for n in $(seq 1 8); do
    if adb shell uiautomator dump /sdcard/earth-demo.xml >/dev/null 2>&1 && adb pull /sdcard/earth-demo.xml /tmp/earth-demo.xml >/dev/null 2>&1; then
      local xy
      if xy=$(python3 - "$field" "$target" <<'PY'
import re,sys,xml.etree.ElementTree as E
field,target=sys.argv[1:]
nodes=[]
for x in E.parse('/tmp/earth-demo.xml').iter('node'):
    if target.casefold() in x.get(field,'').casefold():
        v=list(map(int,re.findall(r'\d+',x.get('bounds',''))))
        if len(v)==4 and v[2]>v[0] and v[3]>v[1]:
            nodes.append(((0 if x.get(field,'').casefold()==target.casefold() else 1), (v[2]-v[0])*(v[3]-v[1]), (v[0]+v[2])//2, (v[1]+v[3])//2))
if nodes:
    _,_,a,b=sorted(nodes)[0];print(a,b);sys.exit(0)
sys.exit(1)
PY
      ); then
        if [[ "$action" == tap ]]; then adb shell input tap $xy; fi
        echo "PASS ui $action: $target"
        return 0
      fi
    fi
    sleep 1
  done
  echo "FAILED ui: $target"
  cat /tmp/earth-demo.xml || true
  return 1
}
snap(){
  adb exec-out screencap -p > "footage/$1.png"
}
start_capture(){
  CAP="$1"
  adb shell rm -f "/sdcard/$CAP.mp4"
  adb shell screenrecord --size 720x1600 --bit-rate 3000000 --time-limit 160 "/sdcard/$CAP.mp4" >"/tmp/$CAP.log" 2>&1 &
  REC=$!
  sleep 2
  kill -0 "$REC"
  echo "CAPTURE $CAP BEGIN $(date +%s.%N)"
}
end_capture(){
  sleep 1
  echo "CAPTURE $CAP END $(date +%s.%N)"
  adb shell 'p=$(pidof screenrecord); if [ -n "$p" ]; then kill -2 $p; fi'
  for n in $(seq 1 20); do
    if ! kill -0 "$REC" 2>/dev/null; then break; fi
    sleep 0.5
  done
  if kill -0 "$REC" 2>/dev/null; then kill "$REC" || true; fi
  wait "$REC" || true
  adb pull "/sdcard/$CAP.mp4" "footage/$CAP.mp4"
  test -s "footage/$CAP.mp4"
  if command -v ffprobe >/dev/null; then
    ffprobe -v error -select_streams v:0 -show_entries stream=width,height -show_entries format=duration -of json "footage/$CAP.mp4"
  fi
}
foreground_running(){
  adb shell dumpsys activity services "$PKG" | grep -F 'isForeground=true' >/dev/null
}
# Fresh device onboarding. Location disclosure and runtime prompt are actual UI.
ui_find text English tap
ui_find class android.widget.EditText tap
adb shell input text Demo
ui_find text Save tap
ui_find text Demo check
# Start once, demonstrating the preliminary foreground location request if needed.
start_capture 01_foreground_permission
ui_find text 'Start recording' tap
ui_find text '내용을 확인했고 동의합니다' check
snap foreground_disclosure
ui_find text '내용을 확인했고 동의합니다' tap
ui_find resource-id permission_allow_foreground_only_button check
snap foreground_runtime_prompt
ui_find resource-id permission_allow_foreground_only_button tap
ui_find text 'Stop recording' check
snap initial_record
end_capture
ui_find text 'Stop recording' tap
ui_find text 'Start recording' check
# Main demonstration: show voluntary opt-in and explicit data use disclosure before OS permissions.
start_capture 02_menu_and_disclosure
ui_find content-desc 'App menu' tap
ui_find text 'Resume recording after reboot' check
snap menu
ui_find text 'Resume recording after reboot' tap
ui_find text 'Agree and enable auto-resume' check
snap background_disclosure
sleep 5
end_capture
start_capture 03_consent_and_notification_prompt
ui_find text 'Agree and enable auto-resume' tap
ui_find resource-id permission_allow_button check
snap notification_prompt
ui_find resource-id permission_allow_button tap
ui_find text 'In app info' check
snap settings_instructions
end_capture
# Actual Android app permission UI, no adb pm grant.
start_capture 04_open_settings
ui_find text 'Open settings' tap
ui_find text 'Permissions' check
snap android_app_info
ui_find text 'Permissions' tap
ui_find text 'Location' check
snap android_permissions
ui_find text 'Location' tap
ui_find text 'Allow all the time' check
snap android_location_before
end_capture
start_capture 05_allow_background
ui_find text 'Allow all the time' tap
snap android_location_after
sleep 3
adb shell dumpsys package "$PKG" | grep -E 'ACCESS_(FINE|BACKGROUND)_LOCATION: granted=true|POST_NOTIFICATIONS: granted=true' | tee footage/permission-verification.txt
grep -F 'ACCESS_BACKGROUND_LOCATION: granted=true' footage/permission-verification.txt
grep -F 'ACCESS_FINE_LOCATION: granted=true' footage/permission-verification.txt
grep -F 'POST_NOTIFICATIONS: granted=true' footage/permission-verification.txt
end_capture
adb shell am start -W -n "$ACT"
sleep 2
ui_find text 'Start recording' check
# Fresh recorded route: synthetic coordinates in an isolated emulator, no real user location.
start_capture 06_record
ui_find text 'Start recording' tap
ui_find text 'Stop recording' check
adb emu geo fix 127.0450 37.5170
sleep 4
adb emu geo fix 127.0451 37.5171
sleep 5
snap recording_before_reboot
foreground_running
adb shell input keyevent 3
sleep 1
adb shell cmd statusbar expand-notifications
sleep 2
snap notification_before
end_capture
# Actual adb reboot; do not start the app before verifying the FGS.
echo "BOOT BEFORE $(adb shell cat /proc/sys/kernel/random/boot_id)" | tee footage/reboot-verification.txt
adb reboot
wait_boot
echo "BOOT AFTER $(adb shell cat /proc/sys/kernel/random/boot_id)" | tee -a footage/reboot-verification.txt
for n in $(seq 1 30); do if foreground_running; then break; fi; sleep 2; done
foreground_running
echo 'PASS: FGS automatically restarted after real reboot with no app launch' | tee -a footage/reboot-verification.txt
adb emu geo fix 127.0456 37.5176
sleep 7
start_capture 07_after_real_reboot
adb shell cmd statusbar expand-notifications
sleep 2
snap notification_after
ui_find text 'MY EARTH is recording your footsteps' check
ui_find text 'MY EARTH is recording your footsteps' tap
ui_find text 'Stop recording' check
snap recording_after_reboot
sleep 4
end_capture
start_capture 08_stop
ui_find text 'Stop recording' tap
ui_find text 'Start recording' check
sleep 2
snap stopped
end_capture
echo 'Capture complete'
