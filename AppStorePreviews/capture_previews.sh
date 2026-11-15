#!/bin/bash
# Capture the current App Store set using a built Debug simulator app.
# Usage: bash capture_previews.sh iphone|vision DEVICE_ID APP_PATH STAGING_DIRECTORY
set -euo pipefail
if [[ $# != 4 ]]; then echo "usage: $0 iphone|vision DEVICE_ID APP_PATH STAGING_DIRECTORY" >&2; exit 2; fi
platform=$1 device=$2 app=$3 output=$4
case "$platform" in
  iphone) bundle=bruce.DigitalCompanionOCPhone; folder=iPhone ;;
  vision) bundle=bruce.DigitalCompanionOC; folder=VisionPro ;;
  *) echo "Unknown platform: $platform" >&2; exit 2 ;;
esac
xcrun simctl bootstatus "$device" -b
xcrun simctl install "$device" "$app"
if [[ "$platform" == iphone ]]; then
    xcrun simctl status_bar "$device" override --time '9:41' --dataNetwork wifi \
        --wifiMode active --wifiBars 3 --cellularMode active --cellularBars 4 \
        --batteryState discharging --batteryLevel 100
fi

shot() {
    local route=$1 persona=$2 file=$3 seconds=$4 locale=$5
    xcrun simctl launch --terminate-running-process "$device" "$bundle" \
        --screenshot-demo "--screenshot-language=$locale" "--screenshot-route=$route" \
        "--screenshot-persona=$persona"
    sleep "$seconds"
    xcrun simctl io "$device" screenshot "$output/$locale/$folder/$file"
}

for lang in zh-Hans en; do
    mkdir -p "$output/$lang/$folder"
    if [[ "$platform" == iphone ]]; then
        shot chat shenmei 01-chat-raw.png 3 "$lang"
        shot chat kemei 02-chat-kemei-raw.png 3 "$lang"
        shot chat xiaochai 03-chat-xiaochai-raw.png 3 "$lang"
        shot profile shenmei 04-profile-raw.png 3 "$lang"
        shot memory shenmei 05-memory-raw.png 3 "$lang"
    else
        shot hero shenmei 01-hero-raw.png 6 "$lang"
        shot immersive kemei 02-immersive-kemei-raw.png 5 "$lang"
        shot immersive xiaochai 03-immersive-xiaochai-raw.png 5 "$lang"
        shot conversation shenmei 04-immersive-shenmei-raw.png 5 "$lang"
        shot gesture-guide shenmei 05-gesture-guide-raw.png 6 "$lang"
        shot avatar-studio shenmei 06-avatar-studio-raw.png 6 "$lang"
        shot movement xiaochai 07-movement-mode-raw.png 5 "$lang"
    fi
done
