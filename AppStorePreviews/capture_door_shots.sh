#!/bin/bash
# Reproduce the approved level door composition. Requires explicitly authorized
# local Simulator camera input (adjust_camera.swift); does not change macOS settings.
# Usage: bash capture_door_shots.sh DEVICE APP STAGING hero|pairs|all
set -euo pipefail
if [[ $# != 4 ]]; then echo "usage: $0 DEVICE APP STAGING hero|pairs|all" >&2; exit 2; fi
device=$1 app=$2 output=$3 mode=$4
case "$mode" in hero|pairs|all) ;; *) exit 2 ;; esac
directory=$(cd "$(dirname "$0")" && pwd)
camera=/tmp/dc-store-door-camera
swiftc "$directory/adjust_camera.swift" -o "$camera"
xcrun simctl bootstatus "$device" -b
xcrun simctl install "$device" "$app"
shot() {
    local route=$1 persona=$2 file=$3 locale=${4:-zh-Hans}
    if [[ -n "${DC_CAPTURE_PERSONA:-}" && "$persona" != "$DC_CAPTURE_PERSONA" ]]; then return; fi
    osascript -e 'tell application "Simulator" to activate' \
        -e 'tell application "System Events" to tell process "Simulator" to click button 1 of front window'
    sleep 2
    xcrun simctl launch --terminate-running-process "$device" bruce.DigitalCompanionOC \
        --screenshot-demo "--screenshot-language=$locale" "--screenshot-route=$route" \
        "--screenshot-persona=$persona" --hug-placement=door
    sleep 20
    osascript -e 'tell application "Simulator" to activate'
    sleep 1
    # Translation only. No tilt, orbit or roll. Keep the short motions separate
    # to match the approved capture rather than keyboard repeat acceleration.
    "$camera" key q 0.5
    sleep 1
    "$camera" key s 0.35
    sleep 1
    "$camera" key a 0.35
    sleep 1
    "$camera" key s 0.2
    sleep 1
    "$camera" key s 0.1
    sleep 5
    mkdir -p "$output/zh-Hans/VisionPro" "$output/en/VisionPro"
    xcrun simctl io "$device" screenshot "$output/$locale/VisionPro/$file"
    # Hero has no UI text. Pair captures contain localized chat, so capture each locale.
    if [[ "$route" == hug-study ]]; then
        cp "$output/zh-Hans/VisionPro/$file" "$output/en/VisionPro/$file"
    fi
}
if [[ "$mode" != pairs ]]; then shot hug-study shenmei 01-hero-raw.png; fi
if [[ "$mode" != hero ]]; then
    for locale in ${DC_CAPTURE_LOCALES:-zh-Hans en}; do
        shot pair kemei 02-immersive-kemei-raw.png "$locale"
        shot pair xiaochai 03-immersive-xiaochai-raw.png "$locale"
        shot pair shenmei 04-immersive-shenmei-raw.png "$locale"
        shot pair jinmei 08-immersive-jinmei-raw.png "$locale"
    done
fi
