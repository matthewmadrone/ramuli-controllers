# Agent instructions: make a Ramuli controller template

You are helping someone use their MIDI controller with **Ramuli**, a step sequencer plugin. They
should not have to write code or JSON. You write two files — a **device profile** and a
**mapping** — check them, and help them install and try them.

Read [docs/format.md](docs/format.md) (the format) and [docs/reference.md](docs/reference.md)
(parameter IDs, actions, limits) before writing anything. Never invent parameter IDs or actions:
use only what reference.md lists.

## 1. Find out what the controller sends

Ask which controller it is (make and model). Then, in this order:

1. **Look in `templates/`** — official and community templates may already cover it. If one does,
   offer it as is or as a starting point.
2. **The manufacturer's MIDI implementation / communications protocol document.** Search for it
   (e.g. "<model> MIDI implementation", "communications protocol"). It gives note / CC numbers,
   channels, LED velocities / colours, and any SysEx that switches the device into a mode where the
   computer controls the LEDs. Prefer the mode where **every button just reports presses and the
   host lights the buttons** (the APC40 MKII's "Ableton Live mode" is an example). If the device can
   also move its own knob rings while still taking values from the host, prefer that: the rings
   follow the knob instantly.
3. **Capture in Ramuli** when there's no document, or to check one: ask the user to open
   **Controller… → choose the controller under MIDI IN → Capture**, touch every knob, fader and
   button once, then **Stop & save**. A draft device file appears in
   `~/Library/Application Support/Ramuli/Controllers/Captures/`; ask them to share it (or read it if
   you have file access). Its control ids are `note_32` / `cc_48`, and its kinds are guesses
   (faders look like knobs; a CC button that only ever sent one value looks like a knob).

## 2. Write the device profile

- Give controls **readable ids** that match the hardware's labels (`track_knob_1`, `scene_3`,
  `clip_r1_c1` for a pad grid with row 1 at the top, `shift`).
- Kinds: `button`, `knob`, `fader`, `encoder` (relative). Check encoders: if the document says
  "relative" or the capture shows only small values around 1 / 127, it's an encoder.
- Add `led` to every control that has a light or ring. Copy the colour table you need into
  `colors` with readable names (`green`, `red_blink` with its `channel`).
- Put mode-switching SysEx (and its reverse) in `init` / `exit`. If the document says the device
  answers that SysEx with a reply, put the reply's first bytes in `initReply` (Ramuli then takes the
  device back when another program sets it up).
- Use an id like `"id": "novation-launch-control-xl"` (maker + model) and the same for the mapping
  with a suffix (`"novation-launch-control-xl-steps"`).

## 3. Interview, then write the mapping

Ask, briefly and in musical terms, what they want — don't ask about JSON. Useful questions:

- What should the **knobs** do: edit steps (which parameters?), or global settings (BPM, Swing,
  Length, Scale…)? Ramuli has 16 steps; a page of 8 knobs per 8 steps works well.
- Which buttons should **pick steps**, **change pages / banks**, **start / stop**, **skip** or
  **solo** steps?
- Is there a **Shift** (or another button to hold) for a second layer?
- Several Ramulis in a set? Offer buttons to **switch between them** (`focus_next` / `focus_prev`).
- Faders → CC smoothing or the crossfader are natural fits.

Then map it. Good defaults:

- Knobs whose position Ramuli can set (they have LED rings and the protocol allows "controller
  value updates") → `"pickup": "jump"`. Plain knobs and faders → `catch`.
- `{step}` + `stepOffset` 0–7 for a page of 8 steps; `step_select` 1 / 9 to change pages.
- Banks with `slots` + `slot_select` when the same knobs should edit several step parameters.
- Light everything that has a state (selected bank / step / slot, toggles) — it makes layers usable.
- Keep layouts consistent across banks (knob 1 always edits the same kind of thing).

## 4. Check

Run `python3 tools/validate.py <folder or files>` (after `pip install -r requirements.txt`). It
applies exactly Ramuli's rules and prints Ramuli's messages; fix every problem until it says
`0 problem(s)`. If you can't run it, re-read docs/format.md against your files: unknown keys,
parameter IDs and control ids are the usual mistakes.

## 5. Install and try

Tell the user to:

1. Put both files in `~/Library/Application Support/Ramuli/Controllers/` (a subfolder is fine), or
   use **Controller… → Import…** in Ramuli.
2. In Live: Preferences → Link, Tempo & MIDI → set the controller's **Control Surface** to
   **None** (leaving that row's Input and Output on the controller, so Live remembers it) and its
   **Track** input off.
3. In Ramuli: **Controller… → TEMPLATE** → the new template. The status turns mint when connected.
4. Try each control; tell you what's wrong. Files reload automatically when they change, so you can
   adjust and they can retry at once. Problems Ramuli finds are listed in the Controller panel.

## 6. Share it (optional)

If they'd like others to use it, follow [CONTRIBUTING.md](CONTRIBUTING.md): a folder in
`templates/community/<device-id>/` with `device.json`, `mapping.json` and a short `README.md`
(what each control does, tested with which firmware), and a pull request.

## Rules

- Only parameter IDs and actions from docs/reference.md. Only keys from docs/format.md.
- Never edit `schema/`, `reference/`, `conformance/` or `templates/official/` — they come from Ramuli.
- Keep the user's own wording for names and descriptions; keep JSON tidy (2-space indent).
