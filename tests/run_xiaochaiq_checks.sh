#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/xiaochaiq-checks.XXXXXX")"
ASSETS="${1:-$ROOT/Packages/RealityKitContent/Sources/RealityKitContent/xiaochaiq}"
MODELS="$ROOT/DigitalCompanion/Models"
python3 "$ROOT/tools/validate_xiaochaiq_assets.py" --assets "$ASSETS" --report "$WORK/assets.json"
swiftc -swift-version 6 -module-cache-path "$WORK/cache" "$MODELS/ShenmeiAppearance.swift" "$MODELS/FacialShapeNames.swift" "$ROOT/tests/verify_kemei_appearance.swift" -o "$WORK/routes"
"$WORK/routes"
swiftc -swift-version 6 -parse-as-library -module-cache-path "$WORK/cache" "$MODELS/FacialShapeNames.swift" "$MODELS/FacialBlendShapeDriver.swift" "$ROOT/tests/verify_xiaochaiq_realitykit.swift" -o "$WORK/runtime"
"$WORK/runtime" "$ASSETS"
printf '\nReports: %s\n' "$WORK"
