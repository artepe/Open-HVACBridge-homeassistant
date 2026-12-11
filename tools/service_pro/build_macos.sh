#!/bin/bash
set -euo pipefail

if [[ $# != 2 ]]; then
    echo "Usage: $0 PATH_TO_EXISTING_SERVICE_PRO_APP OUTPUT_APP" >&2
    exit 2
fi
root="$(cd "$(dirname "$0")" && pwd)"
template="$1"
output="$2"
if [[ ! -x "$template/Contents/Resources/Python/bin/python3.12" || -e "$output" ]]; then
    echo "A bundled Python 3.12 template and an unused output path are required." >&2
    exit 2
fi
/usr/bin/ditto "$template" "$output"
resources="$output/Contents/Resources"
service="$resources/Service"
mkdir -p "$service"
for file in launch.py service.py index.html engineering.js engineering.css service_history.py \
    parameter_engine.py mango.py mango_mirror.py mango_r290.json connection_tools.py waveshare_monitor.py; do
    cp "$root/$file" "$service/"
done
mkdir -p "$service/drivers/nibe_emmy" "$service/drivers/mango_tuya" "$service/drivers/ouman" "$service/catalog"
cp "$root/drivers/nibe_emmy/nibe_usb_driver.py" "$service/drivers/nibe_emmy/"
for name in __init__.py protocol.py client.py profile.json descriptions.json LICENSE; do
    cp "$root/drivers/mango_tuya/$name" "$service/drivers/mango_tuya/"
done
cp "$root"/drivers/ouman/*.py "$service/drivers/ouman/"
cp "$root"/catalog/*.json "$service/catalog/"
runtime="$resources/Python/bin/python3.12"
installer="${OPENHVAC_BUILD_PYTHON:-python3.12}"
packages="$resources/Python/lib/python3.12/site-packages"
"$installer" -m pip install --upgrade --target "$packages" -r "$root/requirements-mango.txt"
"$runtime" -I -B -c 'import serial, tinytuya; from websockets.sync.client import connect'
/usr/bin/swiftc -O -parse-as-library -target arm64-apple-macos13.0 \
    "$root/macos/OpenHVACApp.swift" -o "$output/Contents/MacOS/OpenHVAC Service Pro"
/usr/libexec/PlistBuddy -c 'Set :CFBundleShortVersionString 0.4.0' "$output/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleVersion 4' "$output/Contents/Info.plist"
/usr/bin/codesign --force --deep --sign - "$output"
/usr/bin/codesign --verify --deep --strict "$output"
