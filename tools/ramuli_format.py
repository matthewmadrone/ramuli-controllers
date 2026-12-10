"""Ramuli controller file rules, as Ramuli's own loader applies them.

This is a line-for-line port of Ramuli's loader (src/io/ControllerJson.cpp in Ramuli): the same
checks in the same order, with the same error messages. conformance/cases.json pins both to the
same results; tools/test_conformance.py checks this side. Limits and names (actions, views,
directions, parameter IDs) come from reference/ramuli-reference.json, which Ramuli generates.

Python 3.9+, standard library only.
"""

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = json.loads((ROOT / "reference" / "ramuli-reference.json").read_text())

LIMITS = REFERENCE["limits"]
SCHEMA_VERSION = REFERENCE["schemaVersion"]
ACTIONS = REFERENCE["actions"]
VIEWS = REFERENCE["views"]
DIRECTIONS = REFERENCE["directions"]
PARAMETER_IDS = {p["id"] for p in REFERENCE["parameters"]}

DEVICE_FORMAT = "ramuli-device"
MAPPING_FORMAT = "ramuli-mapping"
STEP = "{step}"
SLOT = "{slot}"
ACTIVE = "{active}"


class LoadError(Exception):
    """A file Ramuli wouldn't load; str() is Ramuli's message ("path: what")."""


def fail(path, what):
    raise LoadError(what if path == "" else f"{path}: {what}")


def join(path, key):
    return key if path == "" else f"{path}.{key}"


def index(path, i):
    return f"{path}[{i}]"


def q(s):
    return f'"{s}"'


# --- JSON value helpers (JSON numbers / booleans as Ramuli sees them) ---------------------------

def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_whole(v):
    return is_number(v) and (isinstance(v, int) or (math.isfinite(v) and v == math.floor(v)))


def as_string(v):
    """What Ramuli compares enum-like fields against (non-strings never match)."""
    return v if isinstance(v, str) else None


def obj(v, path):
    if not isinstance(v, dict):
        fail(path, "must be an object")
    return v


def arr(v, path):
    if not isinstance(v, list):
        fail(path, "must be an array")
    return v


def allow_keys(o, path, keys):
    for k in o:
        if k not in keys:
            fail(join(path, k), "unknown key")


def int_in(v, path, lo, hi):
    if not is_whole(v):
        fail(path, "must be a whole number")
    n = int(v)
    if n < lo or n > hi:
        fail(path, f"must be {lo} to {hi}")
    return n


def text(v, path):
    if not isinstance(v, str) or v == "":
        fail(path, "must be a non-empty string")
    return v


def check_id(s, path, allow_dash):
    ok = "abcdefghijklmnopqrstuvwxyz0123456789_" + ("-" if allow_dash else "")
    if not all(c in ok for c in s):
        fail(path, f"{q(s)} may only use a-z, 0-9, _" + (" and -" if allow_dash else ""))


def header(o, fmt):
    if as_string(o.get("format")) != fmt:
        fail("format", f"must be {q(fmt)}")
    if "schemaVersion" not in o:
        fail("schemaVersion", "missing")
    int_in(o["schemaVersion"], "schemaVersion", 1, SCHEMA_VERSION)


def address(o, path, default_channel):
    note, cc = "note" in o, "cc" in o
    if note == cc:
        fail(path, 'needs exactly one of "note" or "cc"')
    key = "note" if note else "cc"
    number = int_in(o[key], join(path, key), 0, 127)
    channel = int_in(o["channel"], join(path, "channel"), 1, 16) if "channel" in o else default_channel
    return (key, channel, number)


def midi_bytes(v, path):
    tokens = [t for t in re.split(r"[ ,]", text(v, path)) if t != ""]
    data = []
    for t in tokens:
        if len(t) > 2 or not all(c in "0123456789abcdefABCDEF" for c in t):
            fail(path, f'{q(t)} isn\'t a hex byte (write e.g. "F0 47 7F F7")')
        data.append(int(t, 16))
    if not data:
        fail(path, "is empty")
    if data[0] != 0xF0:
        status = data[0]
        length = 2 if status & 0xF0 in (0xC0, 0xD0) else 3
        if status < 0x80 or status > 0xEF or len(data) != length:
            fail(path, 'must be SysEx (F0 ... F7) or one short MIDI message such as "B0 38 02"')
        if any(b > 0x7F for b in data[1:]):
            fail(path, "data bytes must be 00 to 7F")
        return data
    if len(data) < 2 or data[-1] != 0xF7:
        fail(path, "SysEx must start with F0 and end with F7")
    if any(b > 0x7F for b in data[1:-1]):
        fail(path, "SysEx data bytes must be 00 to 7F")
    return data


def control_kind(v, path):
    s = as_string(v)
    if s in ("button", "knob", "fader", "encoder"):
        return s
    fail(path, 'must be "button", "knob", "fader" or "encoder"')


def metadata(o):
    ident = text(o.get("id"), "id")
    check_id(ident, "id", True)
    if "name" in o:
        text(o["name"], "name")
    if "description" in o:
        text(o["description"], "description")
    if "author" in o:
        text(o["author"], "author")
    return ident


# --- device ------------------------------------------------------------------------------------

def parse_device(o):
    """Checks a device profile (parsed JSON). Returns {"id", "controls": [{id, kind, input}], "colors"}."""
    obj(o, "")
    allow_keys(o, "", ["format", "schemaVersion", "id", "name", "description", "author", "ports", "controls",
                       "colors", "init", "exit", "initReply"])
    header(o, DEVICE_FORMAT)
    device = {"id": metadata(o), "controls": [], "colors": {}}

    if "ports" in o:
        for i, p in enumerate(arr(o["ports"], "ports")):
            text(p, index("ports", i))

    if "controls" not in o:
        fail("controls", "missing")
    controls = arr(o["controls"], "controls")
    if len(controls) == 0 or len(controls) > LIMITS["controls"]:
        fail("controls", f"must list 1 to {LIMITS['controls']} controls")
    for i, c in enumerate(controls):
        path = index("controls", i)
        obj(c, path)
        allow_keys(c, path, ["id", "kind", "note", "cc", "channel", "led"])
        ident = text(c.get("id"), join(path, "id"))
        check_id(ident, join(path, "id"), False)
        if any(other["id"] == ident for other in device["controls"]):
            fail(join(path, "id"), f"{q(ident)} is used twice")
        if "kind" not in c:
            fail(join(path, "kind"), "missing")
        kind = control_kind(c["kind"], join(path, "kind"))
        inp = address(c, path, 1)
        if kind != "button" and inp[0] != "cc":
            fail(path, 'knobs, faders and encoders send "cc"')
        for other in device["controls"]:
            if other["input"] == inp:
                fail(path, f"same MIDI message as {q(other['id'])}")
        if "led" in c:
            led, led_path = c["led"], join(path, "led")
            if not isinstance(led, bool):
                obj(led, led_path)
                allow_keys(led, led_path, ["note", "cc", "channel"])
                address(led, led_path, inp[1])
        device["controls"].append({"id": ident, "kind": kind, "input": inp})

    if "colors" in o:
        colors = obj(o["colors"], "colors")
        for name, value in colors.items():
            cp = join("colors", name)
            check_id(name, cp, True)
            if isinstance(value, dict):
                allow_keys(value, cp, ["velocity", "channel"])
                if "velocity" not in value:
                    fail(join(cp, "velocity"), "missing")
                int_in(value["velocity"], join(cp, "velocity"), 0, 127)
                if "channel" in value:
                    int_in(value["channel"], join(cp, "channel"), 1, 16)
            else:
                int_in(value, cp, 0, 127)
            device["colors"][name] = value

    for key in ("init", "exit"):
        if key in o:
            for i, m in enumerate(arr(o[key], key)):
                midi_bytes(m, index(key, i))
    if "initReply" in o:
        data = []
        for t in [t for t in re.split(r"[ ,]", text(o["initReply"], "initReply")) if t != ""]:
            if len(t) > 2 or not all(c in "0123456789abcdefABCDEF" for c in t):
                fail("initReply", f'{q(t)} isn\'t a hex byte (write e.g. "F0 47 7F 29 61")')
            data.append(int(t, 16))
        if len(data) < 2 or data[0] != 0xF0:
            fail("initReply", "must be the start of a SysEx: F0 and at least one data byte")
        if len(data) > 16:
            fail("initReply", "at most 16 bytes")
        if any(b > 0x7F for b in data[1:]):
            fail("initReply", "data bytes must be 00 to 7F")
    return device


# --- mapping -----------------------------------------------------------------------------------

class MappingContext:
    def __init__(self, device, param_ids):
        self.device = device
        self.param_ids = param_ids
        self.banks = [{"name": "Bank 1", "slots": []}]
        self.modifiers = []
        self.modifier_rule = "last-wins"

    def control(self, v, path):
        ident = text(v, path)
        for c in self.device["controls"]:
            if c["id"] == ident:
                return c
        fail(path, f"{q(ident)} isn't a control of {self.device['id']}")

    def bank(self, v, path):
        if isinstance(v, str):
            for i, b in enumerate(self.banks):
                if b["name"] == v:
                    return i + 1
            fail(path, f"no bank named {q(v)}")
        return int_in(v, path, 1, len(self.banks))

    def check_param(self, ident, path, layer_bank):
        uses_slot = SLOT in ident
        if uses_slot:
            slots = [s for b, bank in enumerate(self.banks, 1) if layer_bank in (0, b) for s in bank["slots"]]
            if not slots:
                fail(path, '"{slot}" needs a bank with "slots"')
        else:
            slots = [""]
        if self.param_ids is None:
            return
        for slot in slots:
            probe = ident.replace(SLOT, slot).replace(STEP, "1").replace(ACTIVE, "1")
            if probe not in self.param_ids:
                fail(path, f"no parameter {q(probe)} (slot {q(slot)})" if uses_slot else f"no parameter {q(ident)}")

    def color(self, v, path):
        if isinstance(v, str):
            if v in self.device["colors"]:
                return
            fail(path, f"no colour {q(v)} in {self.device['id']}'s \"colors\"")
        int_in(v, path, 0, 127)

    def leds(self, v, path):
        obj(v, path)
        allow_keys(v, path, ["on", "off", "dim", "byValue"])
        for k in ("on", "off", "dim"):
            if k in v:
                self.color(v[k], join(path, k))
        if "byValue" in v:
            values = arr(v["byValue"], join(path, "byValue"))
            if not values:
                fail(join(path, "byValue"), "needs at least one colour")
            for i, c in enumerate(values):
                self.color(c, index(join(path, "byValue"), i))

    @staticmethod
    def pickup(v, path):
        if as_string(v) not in ("catch", "jump", "relative"):
            fail(path, 'must be "catch", "jump" or "relative"')

    def binding(self, o, control, path, layer_bank):
        obj(o, path)
        kind = control["kind"]
        is_param, is_action = "param" in o, "action" in o
        if is_param == is_action:
            fail(path, 'needs exactly one of "param" or "action"')

        if is_param:
            allow_keys(o, path, ["param", "stepOffset", "press", "value", "pickup", "led", "allSteps", "tick"])
            param = text(o["param"], join(path, "param"))
            stepped = STEP in param
            active = ACTIVE in param
            if stepped and active:
                fail(join(path, "param"), 'use "{step}" or "{active}", not both')
            if "stepOffset" in o:
                if not stepped:
                    fail(join(path, "stepOffset"), 'only for params with "{step}"')
                int_in(o["stepOffset"], join(path, "stepOffset"), -(LIMITS["steps"] - 1), LIMITS["steps"] - 1)
            self.check_param(param, join(path, "param"), layer_bank)

            if kind == "button":
                if "pickup" in o:
                    fail(join(path, "pickup"), "only for knobs and faders")
                if "led" in o:
                    self.leds(o["led"], join(path, "led"))
                press = as_string(o["press"]) if "press" in o else "toggle"
                if press not in ("toggle", "momentary", "set", "cycle"):
                    fail(join(path, "press"), 'must be "toggle", "momentary", "set" or "cycle"')
                if press == "set" and "value" not in o:
                    fail(path, '"press": "set" needs a "value"')
                if "value" in o and press not in ("set", "toggle"):
                    fail(path, '"value" is only for "press": "set" or "toggle"')
                if "value" in o and not is_number(o["value"]):
                    fail(join(path, "value"), "must be a number")
                for k in ("allSteps", "tick"):
                    if k in o:
                        fail(join(path, k), "only for encoders" if k == "tick" else "only for knobs and faders")
            else:
                for k in ("press", "value"):
                    if k in o:
                        fail(join(path, k), "only for buttons")
                if "allSteps" in o:
                    if kind == "encoder":
                        fail(join(path, "allSteps"), "only for knobs and faders")
                    if not isinstance(o["allSteps"], bool):
                        fail(join(path, "allSteps"), "must be true or false")
                    if o["allSteps"] and not stepped and not active:
                        fail(join(path, "allSteps"), 'needs a param with "{step}" or "{active}"')
                if "tick" in o:
                    if kind != "encoder":
                        fail(join(path, "tick"), "only for encoders")
                    if not is_number(o["tick"]) or o["tick"] <= 0:
                        fail(join(path, "tick"), "must be a number above 0")
                if "led" in o:
                    fail(join(path, "led"), "only for buttons (knobs and faders show their value on the ring)")
                if "pickup" in o:
                    if kind == "encoder":
                        fail(join(path, "pickup"), "encoders don't need pickup")
                    self.pickup(o["pickup"], join(path, "pickup"))
            return

        allow_keys(o, path, ["action", "bank", "step", "stepOffset", "instance", "slot", "view", "row", "col", "allSteps",
                             "direction", "led", "group"])
        if kind != "button":
            fail(join(path, "action"), "actions need a button")
        name = text(o["action"], join(path, "action"))
        if name not in ACTIONS:
            fail(join(path, "action"), f"unknown action {q(name)}")
        if "led" in o:
            self.leds(o["led"], join(path, "led"))

        required = {
            "bank_select": ["bank"], "step_select": ["step"], "focus_instance": ["instance"],
            "slot_select": ["slot"], "view_toggle": ["view"], "view_select": ["bank", "step"],
            "matrix_cell": ["row", "col"], "matrix_scroll": ["direction"], "group_toggle": ["group"],
        }.get(name, [])
        allowed = required if required else (
            ["step", "stepOffset"] if name in ("step_play", "step_clear", "step_record", "step_swap", "step_copy", "step_activate") else [])
        for k in ("bank", "step", "stepOffset", "instance", "slot", "view", "row", "col", "direction", "group"):
            if k in o and k not in allowed:
                fail(join(path, k), f"not used by {q(name)}")
        for k in required:
            if k not in o:
                fail(path, f"{q(name)} needs {q(k)}")
        if "step" in o and "stepOffset" in o:
            fail(path, 'use "step" or "stepOffset", not both')
        if "allSteps" in o:
            if name != "step_record":
                fail(join(path, "allSteps"), f"not used by {q(name)}")
            if not isinstance(o["allSteps"], bool):
                fail(join(path, "allSteps"), "must be true or false")

        steps = LIMITS["steps"]
        if "bank" in o:
            self.bank(o["bank"], join(path, "bank"))
        if "step" in o:
            int_in(o["step"], join(path, "step"), 1, steps)
        if "instance" in o:
            int_in(o["instance"], join(path, "instance"), 1, LIMITS["instances"])
        if "slot" in o:
            int_in(o["slot"], join(path, "slot"), 1, LIMITS["slots"])
        if "view" in o and as_string(o["view"]) not in VIEWS:
            fail(join(path, "view"), 'must be "routes", "entropy" or "matrix"')
        if "row" in o:
            int_in(o["row"], join(path, "row"), 1, LIMITS["matrixWindowRows"])
        if "col" in o:
            int_in(o["col"], join(path, "col"), 1, LIMITS["matrixWindowCols"])
        if "direction" in o and as_string(o["direction"]) not in DIRECTIONS:
            fail(join(path, "direction"), 'must be "up", "down", "left" or "right"')
        if "group" in o:
            group = as_string(o["group"])
            if not group or not any(b.get("group") == group for b in self.banks):
                fail(join(path, "group"), f"no bank has group {q(group)}")
        if "stepOffset" in o:
            int_in(o["stepOffset"], join(path, "stepOffset"), -(steps - 1), steps - 1)


def parse_mapping(o, device, param_ids=PARAMETER_IDS):
    """Checks a mapping (parsed JSON) against its device (from parse_device). param_ids=None skips
    the parameter-ID check."""
    obj(o, "")
    allow_keys(o, "", ["format", "schemaVersion", "id", "name", "description", "author", "device", "banks",
                       "modifiers", "modifierRule", "pickup", "leds", "layers"])
    header(o, MAPPING_FORMAT)
    metadata(o)
    dev = text(o.get("device"), "device")
    if dev != device["id"]:
        fail("device", f"is {q(dev)} but the device profile is {q(device['id'])}")

    ctx = MappingContext(device, param_ids)

    if "banks" in o:
        banks = arr(o["banks"], "banks")
        if len(banks) == 0 or len(banks) > LIMITS["banks"]:
            fail("banks", f"must name 1 to {LIMITS['banks']} banks")
        ctx.banks = []
        for i, b in enumerate(banks):
            bp = index("banks", i)
            bank = {"name": "", "slots": []}
            if isinstance(b, dict):
                allow_keys(b, bp, ["name", "slots", "display", "group"])
                bank["name"] = text(b.get("name"), join(bp, "name"))
                if "slots" in b:
                    slots = arr(b["slots"], join(bp, "slots"))
                    if len(slots) == 0 or len(slots) > LIMITS["slots"]:
                        fail(join(bp, "slots"), f"must list 1 to {LIMITS['slots']} slots")
                    for k, s in enumerate(slots):
                        slot = text(s, index(join(bp, "slots"), k))
                        check_id(slot, index(join(bp, "slots"), k), False)
                        bank["slots"].append(slot)
                if "display" in b and as_string(b["display"]) not in ("notes", "route", "cc"):
                    fail(join(bp, "display"), 'must be "notes", "route" or "cc"')
                if "group" in b:
                    group = text(b["group"], join(bp, "group"))
                    check_id(group, join(bp, "group"), False)
                    bank["group"] = group
            else:
                bank["name"] = text(b, bp)
            if any(other["name"] == bank["name"] for other in ctx.banks):
                fail(bp, f"{q(bank['name'])} is used twice")
            ctx.banks.append(bank)

    if "modifiers" in o:
        mods = arr(o["modifiers"], "modifiers")
        if len(mods) > LIMITS["modifiers"]:
            fail("modifiers", f"at most {LIMITS['modifiers']}")
        for i, m in enumerate(mods):
            c = ctx.control(m, index("modifiers", i))
            if c["kind"] != "button":
                fail(index("modifiers", i), "modifiers must be buttons")
            if c["id"] in ctx.modifiers:
                fail(index("modifiers", i), "listed twice")
            ctx.modifiers.append(c["id"])

    if "modifierRule" in o:
        rule = as_string(o["modifierRule"])
        if rule not in ("last-wins", "priority", "chord"):
            fail("modifierRule", 'must be "last-wins", "priority" or "chord"')
        ctx.modifier_rule = rule
    if "pickup" in o:
        MappingContext.pickup(o["pickup"], "pickup")
    if "leds" in o:
        ctx.leds(o["leds"], "leds")

    if "layers" not in o:
        fail("layers", "missing")
    layers = arr(o["layers"], "layers")
    if not layers:
        fail("layers", "needs at least one layer")
    order = {c["id"]: i for i, c in enumerate(device["controls"])}
    seen = set()
    for i, layer in enumerate(layers):
        path = index("layers", i)
        obj(layer, path)
        allow_keys(layer, path, ["view", "bank", "held", "controls"])
        view = 0
        if "view" in layer:
            name = as_string(layer["view"])
            if name not in VIEWS:
                fail(join(path, "view"), 'must be "routes", "entropy" or "matrix"')
            view = VIEWS.index(name) + 1
        bank = ctx.bank(layer["bank"], join(path, "bank")) if "bank" in layer else 0
        held = []
        if "held" in layer:
            for k, h in enumerate(arr(layer["held"], join(path, "held"))):
                hp = index(join(path, "held"), k)
                c = ctx.control(h, hp)
                if c["id"] not in ctx.modifiers:
                    fail(hp, f"{q(h)} isn't in \"modifiers\"")
                if c["id"] in held:
                    fail(hp, "listed twice")
                held.append(c["id"])
            if ctx.modifier_rule != "chord" and len(held) > 1:
                fail(join(path, "held"), 'more than one held modifier needs "modifierRule": "chord"')
        key = (view, bank, tuple(sorted(order[h] for h in held)))
        if key in seen:
            fail(path, "another layer has the same view, bank and held modifiers")
        seen.add(key)

        if "controls" not in layer:
            fail(join(path, "controls"), "missing")
        controls = obj(layer["controls"], join(path, "controls"))
        for name, b in controls.items():
            cp = join(join(path, "controls"), name)
            c = ctx.control(name, cp)
            if c["id"] in held:
                fail(cp, "is held in this layer, so it can't also be mapped here")
            ctx.binding(b, c, cp, bank)
    return {"id": o["id"], "device": dev}
