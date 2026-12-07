"""Blender entrypoint: read-only FBX sampling in the app's Y-up coordinates."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--input", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
pipeline = Path(__file__).resolve().parents[2] / "DigitalCompanion/tools/retarget/retarget_mixamo_named_glb.py"
spec = importlib.util.spec_from_file_location("retarget", pipeline)
retarget = importlib.util.module_from_spec(spec)
spec.loader.exec_module(retarget)
rest, frames, duration = retarget.sample_fbx(args.input, 30)
conversion = retarget.AXES.inverted().to_quaternion()
def quaternion(value):
    q = conversion @ value @ conversion.inverted()
    return [q.x, q.y, q.z, q.w]
result = {
    "fps": 30, "duration": duration, "source": str(args.input),
    "restPositions": {name: list(conversion @ p) for name, p in rest.items()},
    "frames": [{"rotations": {name: quaternion(q) for name, q in rotations.items()},
                "hips": list(conversion @ hips)} for rotations, hips in frames],
}
args.output.write_text(json.dumps(result, separators=(",", ":")))
print("SAMPLED", args.output, "seconds", duration, "frames", len(frames), flush=True)
