# Contributing a template

1. Make it (see [AGENTS.md](AGENTS.md) or [docs/format.md](docs/format.md)) and try it with the
   real controller in Ramuli.
2. Put it in `templates/community/<device-id>/`:
   - `device.json` — the device profile (`"id"` = the folder name),
   - `mapping.json` — the mapping (more mappings for the same device: `mapping-<name>.json`),
   - `README.md` — what each control does, the firmware / mode it was tested with, anything to set
     on the controller first.
3. Run `python3 tools/validate.py templates/community/<device-id>/` — it must report
   `0 problem(s)`. CI runs the same check on every pull request.
4. Open a pull request. By contributing you agree to release the files under CC0 1.0 (public
   domain), like the rest of the templates.

Ids must be unique across the repo: a device id names one device profile, and mapping ids don't
repeat. Prefer improving an existing device profile over adding a second one for the same
hardware.

Changes to `schema/`, `reference/`, `conformance/`, `templates/official/` and `examples/` come
from Ramuli itself — open an issue instead.
