# The controller file format (schema version 1)

A Ramuli **template** is two JSON files:

| File | Says | `"format"` |
|---|---|---|
| **Device profile** | What the hardware is: its controls, the MIDI each one sends, where its LEDs are, its colours, the messages that set it up | `ramuli-device` |
| **Mapping** | What each control does in Ramuli, in which bank, with which buttons held, in which view | `ramuli-mapping` |

Both start with `"format"`, `"schemaVersion": 1` and an `"id"` (`a-z`, `0-9`, `_`, `-`). They may
have `"name"`, `"description"` and `"author"`. **Unknown keys are errors** (a typo never goes
unnoticed), and every error names the field: `layers[2].controls.knob_9: "knob_9" isn't a control
of example-8-knob`.

`tools/validate.py` applies exactly Ramuli's rules and messages; the JSON Schemas in `schema/` say
the same in a generic form (editors can use them for completion). Parameter IDs, actions and limits
are in [reference.md](reference.md).

---

## Device profile

```json
{
  "format": "ramuli-device", "schemaVersion": 1,
  "id": "example-8-knob", "name": "Example 8-knob controller",
  "ports": ["Example Controller"],
  "controls": [
    { "id": "knob_1", "kind": "knob", "cc": 48 },
    { "id": "fader", "kind": "fader", "cc": 7, "channel": 2 },
    { "id": "encoder", "kind": "encoder", "cc": 13 },
    { "id": "pad_1", "kind": "button", "note": 32, "led": true },
    { "id": "left", "kind": "button", "note": 97, "led": { "note": 97, "channel": 1 } }
  ],
  "colors": { "off": 0, "green": 21, "red_blink": { "velocity": 5, "channel": 14 } },
  "init": ["F0 47 7F 29 60 00 04 42 00 01 00 F7", "B0 38 02"],
  "exit": ["F0 47 7F 29 60 00 04 40 00 01 00 F7"]
}
```

- **`ports`**: text Ramuli looks for in MIDI port names to find the device ("APC40 mkII" matches
  "APC40 mkII Port 1"). Users can also pick ports by hand.
- **`controls`** (1–512), each:
  - `id`: `a-z`, `0-9`, `_` — unique. Use readable names (`track_knob_3`, `scene_2`, `shift`).
  - `kind`: `button` (note on / off, or a CC that goes above 0 / back to 0), `knob` and `fader`
    (absolute CC 0–127), `encoder` (relative CC: 1–63 up, 65–127 down).
  - `note` **or** `cc` (0–127) and `channel` (1–16, default 1). Knobs, faders and encoders use
    `cc`. No two controls may send the same message.
  - `led` (optional): where Ramuli sends feedback. `true` = the same note / CC; or
    `{ "note" | "cc": N, "channel": C }` (channel defaults to the control's). A button LED gets a
    note-on whose velocity is the colour; a knob / fader "LED" gets a CC with the parameter's value
    (rings — and, on controllers that accept it, the knob's own position).
- **`colors`**: names for LED velocities, used by mappings. A colour can be
  `{ "velocity": V, "channel": C }` when the device uses the MIDI channel for the LED's behaviour
  (the APC40 MKII: blink / pulse).
- **`init` / `exit`**: messages sent when Ramuli connects / lets go: SysEx (`"F0 … F7"`) or single
  short messages (`"B0 38 02"`), as hex bytes separated by spaces or commas. Use them to switch the
  device into a mode where the computer controls its LEDs, and back.
- **`initReply`** (optional): the start of the SysEx the device sends back when it's set up
  (`"F0 47 7F 29 61"` on the APC40 MKII), F0 plus up to 15 bytes. If it arrives when Ramuli didn't
  just send `init`, another program (such as Live's control surface script) set the device up and
  probably cleared its LEDs: Ramuli sends `init` again and redraws every LED. Without it, the user
  can click **Reconnect** in the Controller panel.

---

## Mapping

```json
{
  "format": "ramuli-mapping", "schemaVersion": 1,
  "id": "example-8-knob-default", "name": "Example: step editor", "device": "example-8-knob",
  "banks": ["Notes", "Globals"],
  "modifiers": ["shift"],
  "modifierRule": "last-wins",
  "pickup": "catch",
  "leds": { "on": "green", "off": "off" },
  "layers": [
    { "controls": { "pad_1": { "action": "step_select", "step": 1 } } },
    { "bank": "Notes", "controls": { "knob_1": { "param": "s{step}_note" } } },
    { "held": ["shift"], "controls": { "left": { "action": "step_prev" } } }
  ]
}
```

### Banks, modifiers, layers

- **`banks`** (1–16, default one bank): names, or objects
  `{ "name": "Notes 1", "slots": ["route", "mode", "note"], "display": "notes" }`.
  - `slots`: what `{slot}` means in this bank; `slot_select` picks one (each bank remembers its
    choice). Typically step parameter names, so one set of knobs can edit Note, then Velocity…
  - `display`: `notes` / `route` / `cc` — Ramuli's window switches to that view (Notes | Route | CC)
    when this bank is selected. `route` needs Ramuli 0.2.0.
  - `group` (`a-z`, `0-9`, `_`): banks in a group form a **mode**. `bank_next` / `bank_prev` stay
    inside the current bank's group, and `group_toggle` switches groups (each group remembers its
    last bank). Banks without a group share the default one.
- **`modifiers`**: buttons that act as modifiers while held (Shift…), in priority order.
- **`modifierRule`**: which held modifiers pick the layer — `last-wins` (default; the latest
  pressed), `priority` (the first held in `modifiers`), `chord` (all of them together; needed for
  layers that hold more than one).
- **`layers`**: each `{ "view"?, "bank"?, "held"?, "controls": { "<control id>": binding } }`.
  - `bank`: number (1-based) or name; omitted = every bank. `held`: modifiers held. `view`: only
    while that controller view is open (`routes`, `entropy`, `matrix`).
  - A control's binding is looked up: the open view's layers first, then (this bank, held) →
    (any bank, held) → (this bank, nothing held) → (any bank, nothing held). **Controls a layer
    doesn't map fall through**, so a Shift layer only needs the controls Shift changes.
  - A modifier can have its own binding: it fires as a **tap** (released without using anything
    else). A held control can't be mapped in its own layer.
  - Each (view, bank, held) combination appears once.

### Bindings: `param`

```json
{ "param": "s{step}_velocity", "stepOffset": 3, "pickup": "jump" }
```

- `param`: a parameter ID from [reference.md](reference.md). Placeholders:
  - `{step}` = the **selected step** (`step_select`, `step_next`…) + `stepOffset` (−15…15).
    Eight knobs with offsets 0–7 edit a page of 8 steps; selecting step 9 moves them to 9–16.
  - `{slot}` = the bank's selected slot (`"s{step}_{slot}"`).
  - `{active}` = the **active step** (`step_activate`): one step's parameters on several knobs
    (`"s{active}_note"`, `"s{active}_velocity"`…). It can't be combined with `{step}`, and takes no
    `stepOffset`.
- **Knobs / faders**: `pickup` (default from the mapping's `pickup`): `catch` (nothing happens until
  the knob reaches the value; best for faders), `jump` (takes over at once; best for knobs whose
  position Ramuli can set), `relative` (adds the movement). `allSteps: true` (with `{step}` or `{active}`): the
  movement is added on **all 16 steps** (a Shift layer for "change every step").
- **Encoders**: `tick` = plain units per tick (`"tick": 1` on `bpm` = 1 BPM; default one option, or
  1/127 of the range).
- **Buttons**: `press` =
  - `toggle` (default): not at its minimum → minimum, else `value` (if given) or the maximum;
  - `momentary`: maximum while held;
  - `set`: sets `value` (plain, see reference.md: choices count from 0);
  - `cycle`: next option, wrapping (lane A → B → AB).
- Button `led` (see LEDs).

### Bindings: `action` (buttons only)

| Action | Arguments | Does |
|---|---|---|
| `play`, `stop`, `play_toggle` | — | Transport |
| `bank_next`, `bank_prev`, `bank_select` | `bank` (number or name) | Change bank (clamped) |
| `step_select`, `step_next`, `step_prev` | `step` | The step `{step}` follows |
| `slot_select` | `slot` (1–16) | What `{slot}` means in this bank |
| `view_toggle` | `view` | Open / close the Routes / Entropy / Matrix view (and Ramuli's panel) |
| `view_select` | `bank`, `step` | Bank and selected step at once |
| `step_play` | `step` or `stepOffset` | Press = jump + solo, release ends it |
| `step_clear` | `step` or `stepOffset` | Clear the step's recording |
| `step_record` | `step` or `stepOffset` | Start / stop recording cycles on the step |
| `step_swap`, `step_copy` | `step` or `stepOffset` | Press one step to arm, another to swap / copy, the same one to cancel |
| `swap_lanes` | — | Crossfader Swap (A ↔ B) |
| `snapshot`, `reset` | — | Take a snapshot / go back to it |
| `focus_instance` | `instance` (1–16) | Give the controller to "Ramuli N" |
| `focus_next`, `focus_prev` | — | Next / previous Ramuli |
| `matrix_cell` | `row` (1–5), `col` (1–8) | Toggle a cell of the matrix window (col = after step, row = next step) |
| `matrix_scroll` | `direction` (`up`/`down`/`left`/`right`) | Move the matrix window |
| `group_toggle` | `group` | Go to that bank group (its last bank); pressed again, back to the group you came from |
| `step_activate` | `step` or `stepOffset` | The step `{active}` follows. Kept relative to the selected step, so after a page change the same button stays active |

Without `step`, step actions use the selected step + `stepOffset`.

`step_record` also takes `"allSteps": true`: the press starts recording on **all 16 steps**, or, if
any step is already recording, stops them all (a Shift layer for "record everything"). `step` /
`stepOffset` then only choose which step's recording state the button's LED shows.

### LEDs

The mapping's `leds` sets the default button colours; a binding's `led` overrides them:

```json
"led": { "on": "green", "off": "off", "dim": "green_dim", "byValue": ["yellow", "orange", "off"] }
```

Colours are velocities (0–127) or names from the device's `colors`.

- **on / off** — params: on when not at the minimum (or at the `set` value); actions: the selected
  bank / step / slot / view, playing, the playhead on a `step_play` step, a recorded `step_clear`
  step, a recording `step_record` step, the focused instance, the group of a `group_toggle`, the active
  `step_activate` step, an armed `step_swap` / `step_copy`
  step, a lit matrix cell.
- **dim** — a third state: a `step_clear` step that is recording, the other steps while a
  `step_swap` / `step_copy` is armed, matrix cells beyond the pattern Length.
- **byValue** — params: one colour per option (index = plain value), e.g. lane A / B / AB.

Knob and fader LEDs (rings) always show the parameter's value. While a knob is being turned (and
200 ms after) Ramuli doesn't echo its value back; then, if the knob's own position already gives the
parameter's value, that position is sent back (the ring updates, the knob isn't moved); otherwise the
parameter's value is sent and sets the knob.

---

## Where files go

- **macOS:** `~/Library/Application Support/Ramuli/Controllers/` (subfolders are fine — you can
  clone this repo there). Ramuli reloads files when they change; **Controller… → Open folder**
  shows the folder. Captures go to `Controllers/Captures/`.
- In Ramuli: **Controller… → TEMPLATE**. Problems are listed under FILES WITH PROBLEMS with the same
  messages `tools/validate.py` prints.
- In Live: set the controller's Control Surface to **None** (leave that row's Input and Output on the
  controller, or Live forgets the row and picks the controller again at its next launch) and its
  track input **off**.

## Compatibility

Parameter IDs and action names never change or disappear; new ones are added. Schema version 1 is
frozen: new optional fields come with a new `schemaVersion`, and Ramuli keeps reading older files.
