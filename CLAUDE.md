# CLAUDE.md

This repo is for making Ramuli controller templates. Follow [AGENTS.md](AGENTS.md) — the
`ramuli-controller` skill (`.claude/skills/ramuli-controller/SKILL.md`) is the same workflow.

- Check every file you write with `python3 tools/validate.py <folder>` (needs
  `pip install -r requirements.txt`) and fix all problems.
- Don't edit `schema/`, `reference/`, `conformance/`, `templates/official/` or `examples/`:
  Ramuli publishes them.
- Changing `tools/`? Run `python3 tools/test_conformance.py` — the validator must give exactly
  Ramuli's messages.
