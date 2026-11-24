#!/usr/bin/env python3
"""Checks Ramuli controller files: the same rules and messages as Ramuli, plus the JSON Schemas.

  python3 tools/validate.py my-controller/             # every *.json in a folder (subfolders too)
  python3 tools/validate.py device.json mapping.json   # files
  python3 tools/validate.py --all                      # everything in templates/ and examples/

A mapping is checked against the device profile with the id in its "device" field, looked for among
the files given and then everywhere in this repo. Exit status 1 if any file has a problem.
Needs: pip install -r requirements.txt (jsonschema).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ramuli_format as rf  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    sys.exit("jsonschema is missing: pip install -r requirements.txt")

SCHEMAS = {
    rf.DEVICE_FORMAT: Draft202012Validator(json.loads((rf.ROOT / "schema" / "ramuli-device.schema.json").read_text())),
    rf.MAPPING_FORMAT: Draft202012Validator(json.loads((rf.ROOT / "schema" / "ramuli-mapping.schema.json").read_text())),
}


def json_files(args):
    for a in args:
        p = Path(a)
        if p.is_dir():
            yield from sorted(p.rglob("*.json"))
        else:
            yield p


def schema_problem(doc):
    errors = sorted(SCHEMAS[doc["format"]].iter_errors(doc), key=lambda e: list(e.absolute_path))
    if not errors:
        return None
    e = errors[0]
    where = "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in e.absolute_path).lstrip(".")
    return f"schema: {where + ': ' if where else ''}{e.message}"


def main(argv):
    if not argv or argv == ["-h"] or argv == ["--help"]:
        print(__doc__)
        return 0
    if argv == ["--all"]:
        argv = [str(rf.ROOT / "templates"), str(rf.ROOT / "examples")]

    docs = {}
    problems = 0
    for f in json_files(argv):
        try:
            doc = json.loads(f.read_text())
        except (OSError, ValueError) as e:
            print(f"{f}: not valid JSON: {e}")
            problems += 1
            continue
        if isinstance(doc, dict) and doc.get("format") in SCHEMAS:
            docs[f] = doc

    # Devices: the given files first, then the whole repo (mappings may use an official device).
    devices = {}
    for f in list(docs) + sorted(rf.ROOT.rglob("*.json")):
        doc = docs.get(f)
        if doc is None and f not in docs:
            try:
                doc = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
        if isinstance(doc, dict) and doc.get("format") == rf.DEVICE_FORMAT and isinstance(doc.get("id"), str):
            devices.setdefault(doc["id"], (f, doc))

    for f, doc in docs.items():
        try:
            if doc["format"] == rf.DEVICE_FORMAT:
                rf.parse_device(doc)
            else:
                found = devices.get(doc.get("device"))
                if found is None:
                    raise rf.LoadError(f'device: no device profile with id "{doc.get("device")}"')
                device = rf.parse_device(found[1])
                rf.parse_mapping(doc, device)
        except rf.LoadError as e:
            print(f"{f}: {e}")
            problems += 1
            continue
        schema = schema_problem(doc)
        if schema:  # Ramuli would load it, but the schema disagrees: a bug in the SDK — please report it.
            print(f"{f}: {schema}")
            problems += 1
            continue
        print(f"{f}: OK")
    print(f"{len(docs)} file(s), {problems} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
