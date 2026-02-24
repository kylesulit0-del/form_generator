"""
Python orchestrator for the GLB animation pipeline.

Loads keyframe JSON for a given exercise, finds Blender,
and invokes it in headless mode to build the rig and export GLB.

Usage: python pipeline.py <exercise_name>
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

# Resolve paths relative to this script's location, not CWD
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
KEYFRAMES_DIR = os.path.join(SCRIPT_DIR, "keyframes")
EXPORTS_DIR = os.path.join(PROJECT_ROOT, "exports")
BLENDER_SCRIPT = os.path.join(SCRIPT_DIR, "blender_script.py")


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate GLB animation for an exercise"
    )
    parser.add_argument(
        "exercise",
        help="Name of the exercise (e.g., squat)",
    )
    parser.add_argument(
        "--mesh-quality",
        choices=["athletic", "legacy"],
        default="athletic",
        help="Mesh quality: 'athletic' (new lofted) or 'legacy' (old primitives)",
    )
    return parser.parse_args()


def load_keyframes(exercise):
    """Load keyframe JSON for the given exercise.

    Returns the parsed keyframe data dict.
    Exits with error if the file is not found.
    """
    json_path = os.path.join(KEYFRAMES_DIR, f"{exercise}.json")

    if not os.path.isfile(json_path):
        # List available exercises
        available = []
        if os.path.isdir(KEYFRAMES_DIR):
            available = [
                f.replace(".json", "")
                for f in os.listdir(KEYFRAMES_DIR)
                if f.endswith(".json")
            ]

        avail_str = ", ".join(sorted(available)) if available else "(none)"
        print(
            f"Error: No keyframe data found for '{exercise}'. "
            f"Available: {avail_str}",
            file=sys.stderr,
        )
        sys.exit(1)

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return data


def find_blender():
    """Find the Blender executable.

    Search order:
    1. BLENDER_PATH environment variable
    2. 'blender' on PATH
    3. Common Windows install locations (4.2, 4.1, 4.0)

    Returns the path to the blender executable.
    Exits with error if not found.
    """
    # 1. Environment variable
    env_path = os.environ.get("BLENDER_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path

    # 2. On PATH
    which_path = shutil.which("blender")
    if which_path:
        return which_path

    # 3. Common Windows paths
    common_paths = [
        r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.1\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.0\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 3.6\blender.exe",
    ]
    for path in common_paths:
        if os.path.isfile(path):
            return path

    # Not found
    print(
        "Error: Blender not found.\n"
        "Install from https://blender.org and ensure it's on PATH,\n"
        "or set the BLENDER_PATH environment variable.",
        file=sys.stderr,
    )
    sys.exit(1)


def run_blender(blender_path, keyframe_data, output_path, mesh_quality="athletic"):
    """Invoke Blender in headless mode with the build script.

    Writes keyframe data to a temp JSON file, passes it to the
    Blender script via CLI arguments after the -- separator.

    Returns the output path on success.
    Exits with error on failure.
    """
    # Write keyframe data to temp file
    tmp_json = tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".json",
        delete=False,
        encoding="utf-8",
    )
    try:
        json.dump(keyframe_data, tmp_json)
        tmp_json.close()

        cmd = [
            blender_path,
            "--background",
            "--python",
            BLENDER_SCRIPT,
            "--",
            "--json",
            tmp_json.name,
            "--output",
            output_path,
            "--mesh-quality",
            mesh_quality,
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        if result.returncode != 0:
            print("Blender error:", file=sys.stderr)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
            if result.stdout:
                # Blender often prints errors to stdout
                print(result.stdout, file=sys.stderr)
            sys.exit(1)

        return output_path

    finally:
        # Clean up temp file
        try:
            os.unlink(tmp_json.name)
        except OSError:
            pass


def generate_output_path(exercise):
    """Generate a timestamped output file path.

    Format: exports/{exercise}_{YYYY-MM-DD}_{HHMMSS}.glb
    Example: exports/squat_2026-02-24_143022.glb
    """
    now = datetime.now()
    timestamp = now.strftime("%Y-%m-%d_%H%M%S")
    filename = f"{exercise}_{timestamp}.glb"
    return os.path.join(EXPORTS_DIR, filename)


def main():
    total_start = time.time()

    args = parse_args()
    exercise = args.exercise

    print(f"=== GLB Pipeline: {exercise} ===\n")

    # Step 1: Load keyframes
    step_start = time.time()
    print("Step 1: Loading keyframes...", end=" ", flush=True)
    keyframe_data = load_keyframes(exercise)
    n_keyframes = len(keyframe_data.get("keyframes", []))
    elapsed = time.time() - step_start
    interp = keyframe_data.get("interpolation", "LINEAR")
    schema_v = keyframe_data.get("schema_version", 1)
    print(f"done ({elapsed:.2f}s) [{n_keyframes} keyframes, {keyframe_data.get('fps', '?')} FPS, {interp} interp, v{schema_v}]")

    # Step 2: Find Blender
    step_start = time.time()
    print("Step 2: Finding Blender...", end=" ", flush=True)
    blender_path = find_blender()
    elapsed = time.time() - step_start
    print(f"done ({elapsed:.2f}s) [{blender_path}]")

    # Step 3: Build rig and export GLB
    step_start = time.time()
    print("Step 3: Building rig and exporting GLB...", end=" ", flush=True)

    # Ensure exports directory exists
    os.makedirs(EXPORTS_DIR, exist_ok=True)

    output_path = generate_output_path(exercise)
    output_path_abs = os.path.abspath(output_path)

    run_blender(blender_path, keyframe_data, output_path_abs, args.mesh_quality)
    elapsed = time.time() - step_start
    print(f"done ({elapsed:.2f}s)")

    # Step 4: Done
    total_elapsed = time.time() - total_start
    print(f"\nStep 4: Done! Total time: {total_elapsed:.2f}s")
    print(f"Output: {output_path_abs}")

    # Last line: machine-readable output path for Node.js CLI
    print(f"OUTPUT:{output_path_abs}")


if __name__ == "__main__":
    main()
