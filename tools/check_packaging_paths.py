#!/usr/bin/env python3
"""Report whether the app's llama-server bundle path matches the Swift lookup."""

from pathlib import Path, PurePosixPath
import os
import re
import sys


def inspect(builder_source: str, engine_source: str, resources_root: Path | None = None) -> dict:
    builder = re.search(r'\$RES/((?:[^"\s]*/)llama-server)', builder_source)
    engine = re.search(r'resourceURL\("([^"]*/llama-server)"\)', engine_source)
    if not builder or not engine:
        raise ValueError("could not find builder destination and Engine.swift lookup")
    built_rel, lookup_rel = builder.group(1), engine.group(1)
    report = {
        "builder_path": built_rel,
        "engine_path": lookup_rel,
        "paths_match": built_rel == lookup_rel,
        "resources_checked": resources_root is not None,
        "resources_dir_exists": None,
        "builder_file_exists": None,
        "builder_executable": None,
        "engine_file_exists": None,
        "engine_executable": None,
    }
    if resources_root is not None:
        built = resources_root.joinpath(*PurePosixPath(built_rel).parts)
        lookup = resources_root.joinpath(*PurePosixPath(lookup_rel).parts)
        report["resources_dir_exists"] = resources_root.is_dir()
        report["builder_file_exists"] = built.is_file()
        report["builder_executable"] = report["builder_file_exists"] and os.access(built, os.X_OK)
        report["engine_file_exists"] = lookup.is_file()
        report["engine_executable"] = report["engine_file_exists"] and os.access(lookup, os.X_OK)
    report["ok"] = report["paths_match"] and (
        resources_root is None or all(report[k] for k in (
            "resources_dir_exists", "builder_file_exists", "builder_executable",
            "engine_file_exists", "engine_executable")))
    return report


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    if len(sys.argv) > 2:
        print("usage: check_packaging_paths.py [APP/Contents/Resources]")
        return 2
    resources = Path(sys.argv[1]) if len(sys.argv) == 2 else None
    try:
        result = inspect(
            (root / "packaging/build_app.sh").read_text(),
            (root / "app/BlenderMind/Sources/Engine.swift").read_text(),
            resources,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR {exc}")
        return 2
    print(f"builder: Resources/{result['builder_path']}")
    print(f"engine:  Resources/{result['engine_path']}")
    if result["resources_checked"]:
        print(f"resources directory exists: {result['resources_dir_exists']}")
        print(f"builder file exists/executable: {result['builder_file_exists']}/{result['builder_executable']}")
        print(f"engine file exists/executable: {result['engine_file_exists']}/{result['engine_executable']}")
    if not result["paths_match"]:
        print("MISMATCH: bundled server will not be selected by this Engine.swift lookup")
        return 1
    if not result["resources_checked"]:
        print("SOURCE-ONLY: paths match; app resources were not checked")
        return 0
    if not result["ok"]:
        print("FAIL: app resource directory or llama-server file/executable check failed")
        return 1
    print("PASS: source paths match and bundled server exists and is executable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
