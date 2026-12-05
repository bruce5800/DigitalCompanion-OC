#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/jinmei-checks.XXXXXX")"
ASSETS="${1:-$ROOT/Packages/RealityKitContent/Sources/RealityKitContent}"
MODELS="$ROOT/DigitalCompanion/Models"
swiftc -swift-version 6 -module-cache-path "$WORK/cache" "$MODELS/ShenmeiAppearance.swift" "$MODELS/FacialShapeNames.swift" "$ROOT/tests/verify_kemei_appearance.swift" -o "$WORK/routes"
"$WORK/routes"
swiftc -swift-version 6 -parse-as-library -module-cache-path "$WORK/cache" "$MODELS/FacialShapeNames.swift" "$MODELS/FacialBlendShapeDriver.swift" "$ROOT/tests/verify_jinmei_realitykit.swift" -o "$WORK/runtime"
for prefix in jinmei jinmeiq; do "$WORK/runtime" "$ASSETS/$prefix" "$prefix"; done
printf '\nReports: %s\n' "$WORK"
