#!/usr/bin/env python3
"""Runs conformance/cases.json through tools/ramuli_format.py: every case must give exactly the
error Ramuli gives (Ramuli's own tests run the same cases). Cases Ramuli accepts must also pass the
JSON Schemas. Exit status 1 on any mismatch."""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ramuli_format as rf  # noqa: E402
from validate import schema_problem  # noqa: E402


def apply(doc, ops):
    for op in ops:
        remove = "remove" in op
        path = op["remove" if remove else "set"]
        parent = doc
        for key in path[:-1]:
            parent = parent[key]
        last = path[-1]
        if remove:
            del parent[last]
        else:
            parent[last] = copy.deepcopy(op["value"])


def main():
    data = json.loads((rf.ROOT / "conformance" / "cases.json").read_text())
    failures = 0
    for case in data["cases"]:
        device, mapping = copy.deepcopy(data["device"]), copy.deepcopy(data["mapping"])
        apply(device, case["device"])
        apply(mapping, case["mapping"])
        try:
            parsed = rf.parse_device(device)
            rf.parse_mapping(mapping, parsed)
            got = None
        except rf.LoadError as e:
            got = str(e)
        if got != case["error"]:
            print(f"FAIL {case['name']}\n  Ramuli:  {case['error']}\n  this:    {got}")
            failures += 1
        elif got is None:
            for doc in (device, mapping):
                problem = schema_problem(doc)
                if problem:
                    print(f"FAIL {case['name']} (Ramuli loads it, the schema doesn't)\n  {problem}")
                    failures += 1
    print(f"{len(data['cases'])} cases, {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
