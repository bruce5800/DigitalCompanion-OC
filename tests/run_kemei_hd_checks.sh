#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ASSETS="${1:-$ROOT/Packages/RealityKitContent/Sources/RealityKitContent/kemei}"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/kemei-hd-checks.XXXXXX")"
python3 "$ROOT/tools/validate_kemei_hd_assets.py" "$ASSETS" --report "$WORK/structure.json"
swiftc -swift-version 6 -parse-as-library -module-cache-path "$WORK/cache" "$ROOT/DigitalCompanion/Models/FacialShapeNames.swift" "$ROOT/DigitalCompanion/Models/FacialBlendShapeDriver.swift" "$ROOT/tests/verify_kemei_hd_realitykit.swift" -o "$WORK/runtime"
"$WORK/runtime" "$ASSETS" kemei
printf 'Reports: %s\n' "$WORK"
