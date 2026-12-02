#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/shenmeiq-checks.XXXXXX")"
ASSETS="${1:-$ROOT/Packages/RealityKitContent/Sources/RealityKitContent/shenmeiq}"
python3 "$ROOT/tools/validate_shenmeiq_assets.py" --assets "$ASSETS" --report "$WORK/assets.json" > "$WORK/assets.log" 2>&1
MODELS="$ROOT/DigitalCompanion/Models"
swiftc -module-cache-path "$WORK/module-cache" "$MODELS/ShenmeiAppearance.swift" "$MODELS/FacialShapeNames.swift" "$ROOT/tests/verify_shenmei_appearance.swift" -o "$WORK/routes"
"$WORK/routes"
swiftc -parse-as-library -module-cache-path "$WORK/module-cache" "$MODELS/ShenmeiAppearance.swift" "$MODELS/FacialShapeNames.swift" "$ROOT/tests/verify_shenmeiq_realitykit.swift" -o "$WORK/realitykit"
"$WORK/realitykit" "$ASSETS"
printf '\nReports: %s\n' "$WORK"
