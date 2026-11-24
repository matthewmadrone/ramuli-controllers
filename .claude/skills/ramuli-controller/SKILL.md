---
name: ramuli-controller
description: Make, fix or explain a Ramuli controller template (device profile + mapping JSON) for a MIDI controller — find what the controller sends, interview the user about what each control should do, write and validate the files, and help install them. Use when someone wants their MIDI controller (knobs, pads, faders, LEDs) to control the Ramuli step sequencer.
---

# Ramuli controller templates

Follow [AGENTS.md](../../../AGENTS.md) step by step:

1. Identify the controller; check `templates/` first, then the maker's MIDI implementation /
   protocol document, else ask the user to run **Capture** in Ramuli and share the draft.
2. Write the **device profile** (readable control ids, kinds, LEDs, colours, mode-switch SysEx).
3. **Interview** the user in musical terms, then write the **mapping**. Use only parameter IDs and
   actions from `docs/reference.md` and keys from `docs/format.md`.
4. Run `python3 tools/validate.py <folder>` until it reports `0 problem(s)` (messages are
   Ramuli's own).
5. Tell the user how to install (Controllers folder or Import…), set Live's Control Surface to None,
   choose the template, and report back; files reload on change.
6. Offer to prepare a community contribution (CONTRIBUTING.md).

Never edit `schema/`, `reference/`, `conformance/`, `templates/official/` or `examples/`.
