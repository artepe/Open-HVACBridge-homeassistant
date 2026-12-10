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
    parameter_engine.py workbench.py analysis_engine.py ai_diagnostics.py thermodynamics.py \
    scada.css scada.js process.js trend.js mango.py mango_mirror.py mango_r290.json connection_tools.py waveshare_monitor.py; do
    cp "$root/$file" "$service/"
done
mkdir -p "$service/drivers/nibe_emmy" "$service/drivers/mango_tuya" "$service/drivers/ouman" "$service/catalog"
cp "$root/drivers/nibe_emmy/nibe_usb_driver.py" "$service/drivers/nibe_emmy/"
for name in __init__.py protocol.py client.py profile.json descriptions.json LICENSE; do
    cp "$root/drivers/mango_tuya/$name" "$service/drivers/mango_tuya/"
done
cp "$root"/drivers/ouman/*.py "$service/drivers/ouman/"
cp "$root"/catalog/*.json "$service/catalog/"
assets="$(mktemp -d)"
trap 'rm -rf "$assets"' EXIT
cp "$root/package.json" "$root/package-lock.json" "$assets/"
npm ci --prefix "$assets" --ignore-scripts --no-audit --no-fund
cp "$assets/node_modules/echarts/dist/echarts.min.js" "$service/"
cp "$assets/node_modules/echarts/LICENSE" "$service/ECharts-LICENSE"
for notice in NOTICE NOTICE.txt; do
    if [[ -f "$assets/node_modules/echarts/$notice" ]]; then
        cp "$assets/node_modules/echarts/$notice" "$service/ECharts-NOTICE"
    fi
done
mkdir -p "$service/tools" "$service/custom_components/openlvi"
cp "$root/../refrigerant_state_calculator.py" "$service/tools/"
cp "$root/../../custom_components/openlvi/engineering.py" "$service/custom_components/openlvi/"
mkdir -p "$service/custom_components/openlvi/ouman_native"
cp "$root"/../../custom_components/openlvi/ouman_native/*.py "$service/custom_components/openlvi/ouman_native/"
/usr/bin/swiftc -O -target arm64-apple-macos13.0 "$root/macos/Keychain.swift" -o "$service/openid-keychain"
runtime="$resources/Python/bin/python3.12"
installer="${OPENHVAC_BUILD_PYTHON:-python3.12}"
packages="$resources/Python/lib/python3.12/site-packages"
"$installer" -m pip install --upgrade --target "$packages" -r "$root/requirements-mango.txt"
"$runtime" -I -B -c 'import serial, tinytuya; from websockets.sync.client import connect'
/usr/bin/swiftc -O -parse-as-library -target arm64-apple-macos13.0 \
    "$root/macos/OpenHVACApp.swift" -o "$output/Contents/MacOS/OpenHVAC Service Pro"
/usr/libexec/PlistBuddy -c 'Set :CFBundleShortVersionString 0.5.0' "$output/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleVersion 5' "$output/Contents/Info.plist"
/usr/bin/codesign --force --deep --sign - "$output"
/usr/bin/codesign --verify --deep --strict "$output"
