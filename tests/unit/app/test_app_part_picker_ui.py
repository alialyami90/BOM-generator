"""The one part picker's behaviour (plan N19, M168; docs/ui/components.md "Part picker").

picker.js (plan Q184; in screens-parts.js until M183) runs in node with the Library's one search
(`App.partFind`, screens-library.js) on a stand-in page: the field, its popover, the
keys, the chips and the parts a row does not offer.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

UI_DIR = Path(__file__).parents[3] / "src" / "bomgen" / "app" / "ui"

_PAGE = r"""
let active = null;
const changes = [], docL = {}, els = {};
const icon = (n) => `<i data-icon="${n}"></i>`;
const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
  .replace(/"/g, '&quot;');
const node = (name) => ({ name, innerHTML: '', textContent: '', style: {}, attrs: {}, listeners: {},
  inPop: true, value: '', tagName: name === 'input' ? 'INPUT' : 'DIV',
  classList: { toggle() {}, add() {}, remove() {} },
  setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; },
  removeAttribute(k) { delete this.attrs[k]; },
  addEventListener(t, f) { (this.listeners[t] ||= []).push(f); }, focus() { active = this; },
  closest: () => null,
  querySelector(sel) {
    const on = sel === '.is-active' && this.innerHTML.includes('is-active');
    return on ? { scrollIntoView() {} } : null;
  } });
let pop = null;
const makePop = () => {
  const parts = {};
  ['.pkr-list', '.pkr-rule', '.pkr-chips', '.pkr-live', '.pkr-lib', 'input'].forEach((s) => {
    parts[s] = node(s === 'input' ? 'input' : s);
  });
  pop = Object.assign(node('pop'), {
    parts, removed: false, remove() { this.removed = true; },
    contains: (x) => !!(x && x.inPop),
    querySelector(sel) {
      if (parts[sel]) return parts[sel];
      if (sel === '.is-active') return parts['.pkr-list'].innerHTML.includes('is-active')
        ? { scrollIntoView() {} } : null;
      return null;
    },
    querySelectorAll: () => [parts.input] });
  return pop;
};
globalThis.document = {
  addEventListener: (t, f) => (docL[t] ||= []).push(f),
  getElementById: (id) => els[id] || null,
  createElement: () => makePop(),
  body: { appendChild() {} },
  get activeElement() { return active; },
};
globalThis.window = { addEventListener() {} };
globalThis.innerHeight = 900; globalThis.innerWidth = 1280;
globalThis.CSS = { escape: (s) => s };
const ACTIONS = {}, App = {}, S = {};
Object.assign(App, { esc, S, ACTIONS });
const field = (id) => {
  const b = { id, value: (PICKS[id] || {}).value || '', attrs: {}, inPop: false, title: '',
    firstElementChild: { textContent: '' }, classList: { toggle() {}, remove() {} },
    setAttribute(k, v) { this.attrs[k] = String(v); }, focus() { active = this; },
    getBoundingClientRect: () => ({ left: 40, top: 100, bottom: 132 }),
    dispatchEvent(e) { changes.push([id, this.value, e.type]); } };
  els[id] = b; return b;
};
"""

_STEPS = r"""
const PICKS = {};
const draw = (id, cfg) => {
  PICKS[id] = cfg; const html = App.partField(id, cfg); field(id); return html;
};
const open = (id) => ACTIONS['pf-open'](els[id]);
const input = () => pop.parts.input;
const type = (q) => { input().value = q; input().listeners.input.forEach((f) => f()); };
const key = (k, more = {}) => {
  const e = { key: k, target: input(), ctrlKey: !!more.ctrl, shiftKey: !!more.shift,
    defaultPrevented: false, stopped: false,
    preventDefault() { this.defaultPrevented = true; },
    stopPropagation() { this.stopped = true; } };
  pop.listeners.keydown.forEach((f) => f(e)); return e;
};
const click = (target) => pop.listeners.click.forEach((f) => f({ target }));
const hit = (sel, dataset) => ({ closest: (s) => (s === sel ? { dataset } : null) });
const option = (i) => hit('.pkr-opt', { i: String(i) });
const chip = (label, group) => hit('[data-chip]', { chip: label, group });
const button = (pk) => hit('[data-pk]', { pk });
const list = () => pop.parts['.pkr-list'].innerHTML;
const names = () => [...list().matchAll(/class="pkr-nm">([^<]*)</g)].map((m) => m[1]);
const state = () => ({ names: names(), list: list(), rule: pop.parts['.pkr-rule'].innerHTML,
  chips: pop.parts['.pkr-chips'].innerHTML, live: pop.parts['.pkr-live'].textContent,
  lib: pop.parts['.pkr-lib'].textContent, active: input().attrs['aria-activedescendant'],
  open: !pop.removed });
const tick = async () => {
  for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0));
};
"""

P = {
    "rst": {
        "part_id": "RST2228-L2",
        "make": "Siemens",
        "model": "RST-2228",
        "ordering_code": "6GK6222-6AB00-5CC0",
        "description": "LAN- Industrial Ethernet switch (Level-2)",
        "role": "L2 switch",
        "category": "network_switch",
        "port_total": 24,
        "tags": ["Network switch", "L2 switch", "24-port", "1G SFP", "125 V DC"],
        "facts": ["125 V DC", "77 W", "1 U", "20 \u00d7 1G SFP"],
        "chips": [
            {"group": "Ports", "label": "1G SFP"},
            {"group": "Supply", "label": "125 V DC"},
        ],
        "marks": [],
        "tier": None,
        "replaces": None,
    },
    "moxa": {
        "part_id": "MOX-PT-G7728",
        "make": "Moxa",
        "model": "PT-G7728",
        "ordering_code": "PT-G7728-HV",
        "description": "Rackmount switch",
        "role": "L2 switch",
        "category": "network_switch",
        "port_total": 28,
        "tags": ["Network switch", "L2 switch", "28-port", "1G SFP", "24 V DC"],
        "facts": ["24 V DC", "31 W", "2 U"],
        "chips": [
            {"group": "Ports", "label": "1G SFP"},
            {"group": "Supply", "label": "24 V DC"},
        ],
        "marks": [
            {"kind": "plain", "text": "Partial record", "title": "partial"},
            {"kind": "warn", "text": "Assumed power", "title": "assumed"},
            {"kind": "warn", "text": "Not on the list", "title": "list"},
        ],
        "tier": None,
        "replaces": None,
    },
    "moxa24": {
        "part_id": "MOX-EDS-24",
        "make": "Moxa",
        "model": "EDS-24",
        "ordering_code": "EDS-24-SFP",
        "description": "Compact switch",
        "role": "L2 switch",
        "category": "network_switch",
        "port_total": 24,
        "tags": ["Network switch", "L2 switch", "24-port", "100M MM", "125 V DC"],
        "facts": ["125 V DC", "15 W", "1 U"],
        "chips": [
            {"group": "Ports", "label": "100M MM"},
            {"group": "Supply", "label": "125 V DC"},
        ],
        "marks": [],
        "tier": None,
        "replaces": None,
    },
    "l1": {
        "part_id": "RST2228-L1",
        "make": "Siemens",
        "model": "RST-2228",
        "ordering_code": "6GK6222-6AB00-5CC5",
        "description": "LAN- Industrial Ethernet switch (Level-1)",
        "role": "L1 switch",
        "category": "network_switch",
        "port_total": 28,
        "tags": ["Network switch", "L1 switch", "28-port", "100M MM"],
        "facts": ["125 V DC", "77 W", "1 U"],
        "chips": [{"group": "Ports", "label": "100M MM"}],
        "marks": [],
        "tier": None,
        "replaces": None,
    },
}
L1_REASON = "An L1 switch. This row takes L2 switches."
ROW = (
    "const P = " + json.dumps(P) + ";\n"
    "const L2 = () => ({ rule: 'L2 switches', library: 'psa-devices 1.31.0',"
    " offered: [P.rst, P.moxa, P.moxa24],"
    f" others: [{{ ...P.l1, reason: {json.dumps(L1_REASON)} }}],"
    " marks: { 'MOX-PT-G7728': [{ kind: 'warn', text: '24 V DC supply', title: 'supply' }] } });\n"
    "draw('p-e.1.part_id', { label: 'Part for L2 switch', value: 'RST2228-L2',"
    " text: 'Siemens RST-2228', list: L2 });\n"
)


def _run(tmp_path: Path, steps: str) -> Any:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    picker = (UI_DIR / "picker.js").read_text(encoding="utf-8")  # plan Q184: its own file
    library = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    cat = library[
        library.index("  const ACRONYMS = ") : library.index("  /* ---------- the Devices")
    ]
    search = library[
        library.index("  /* ---------- Part search") : library.index("  /* ---------- the filters")
    ]
    script = tmp_path / "picker.js"
    script.write_text(
        _PAGE
        + _STEPS
        + "\n".join((cat, search, picker))
        + "\n"
        + ROW
        + "(async () => {\nconst out = [];\n"
        + steps
        + "\nprocess.stdout.write(JSON.stringify(out), () => process.exit(0));\n"
        + "})().catch((e) => { console.error(e); process.exit(1); });\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_q184_the_picker_loads_from_its_own_file_after_keys_and_before_every_screen() -> None:
    """Parts, the Library, Spares and the panel editor all call App.partField; none of them
    holds it, so no screen depends on another loading first."""
    index = (UI_DIR / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r'<script src="([^"]+)"></script>', index)
    assert scripts.index("picker.js") == scripts.index("keys.js") + 1
    assert all(scripts.index(s) > scripts.index("picker.js") for s in scripts if "screens-" in s)
    for name in ("screens-parts.js", "screens-library.js", "screens-spares.js"):
        assert "App.partField = " not in (UI_DIR / name).read_text(encoding="utf-8"), name
    assert "App.partField = " in (UI_DIR / "picker.js").read_text(encoding="utf-8")


def test_the_field_is_a_button_drawn_as_a_select_named_for_its_part(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        "out.push(App.partField('x', { label: 'Part for KVM', value: '' }));"
        "out.push(draw('y', { label: 'Part for L1 switch', value: '',"
        " none: { text: 'The sizing picks the switch' } }));",
    )

    assert 'aria-haspopup="listbox"' in out[0]
    assert 'aria-expanded="false"' in out[0]
    assert 'aria-label="Part for KVM: Pick a part"' in out[0]
    assert "is-empty" in out[0]
    assert "<span>The sizing picks the switch</span>" in out[1]


def test_the_popover_lists_every_offered_part_current_first_with_the_rule_line(
    tmp_path: Path,
) -> None:
    (s,) = _run(tmp_path, "open('p-e.1.part_id'); out.push(state());")

    assert s["names"] == [
        "Siemens RST-2228",
        "Moxa PT-G7728",
        "Moxa EDS-24",
        "Show 1 part not offered for this row",
    ]
    assert "current" in s["list"].split("Moxa PT-G7728")[0]
    assert s["rule"] == 'L2 switches <span class="muted">· 3 parts</span>'
    assert s["lib"] == "psa-devices 1.31.0"
    assert s["live"] == "3 parts"
    assert active_is_first(s)
    # facts on the second line, joined by a middle dot, as the API gave them
    assert "125 V DC · 77 W · 1 U · 20 \u00d7 1G SFP" in s["list"]


def active_is_first(s: dict[str, Any]) -> bool:
    return bool(s["active"] == "pkr-o0")


def test_at_most_two_marks_worst_first_and_the_rest_counted(tmp_path: Path) -> None:
    (s,) = _run(tmp_path, "open('p-e.1.part_id'); out.push(state());")
    moxa = s["list"].split('class="pkr-nm">Moxa PT-G7728')[1].split('class="pkr-nm">')[0]

    assert moxa.index("24 V DC supply") < moxa.index("Assumed power")
    assert 'title="Not on the list, Partial record">+2<' in moxa
    # a part with no mark (a confirmed record) shows none
    rst = s["list"].split('class="pkr-nm">Siemens RST-2228')[1].split('class="pkr-nm">')[0]
    assert "badge" not in rst


def test_every_word_must_match_through_the_librarys_one_search(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        "open('p-e.1.part_id');"
        "type('moxa 24-port'); out.push(state());"
        "type('rst2228'); out.push(state());"
        "type('6gk6222 6ab00'); out.push(state());",
    )

    assert out[0]["names"] == ["Moxa EDS-24"]
    assert out[0]["rule"].endswith("· 1 of 3 parts</span>")
    assert out[1]["names"][0] == "Siemens RST-2228"
    # a search by code says why it found the part
    assert out[2]["names"][0] == "Siemens RST-2228"
    assert "Code 6GK6222-6AB00-5CC0" in out[2]["list"]


def test_show_the_parts_not_offered_each_with_its_reason(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        "open('p-e.1.part_id'); key('End', { ctrl: true }); key('Enter');"
        "out.push(state()); key('End', { ctrl: true }); key('Enter'); out.push(state());",
    )

    shown, hidden = out
    assert shown["open"]
    assert "Not offered for this row" in shown["list"]
    assert L1_REASON in shown["list"]
    assert shown["names"][-1] == "Hide the parts not offered"
    assert "Hide the parts not offered" not in hidden["names"]
    assert L1_REASON not in hidden["list"]


def test_a_search_that_finds_only_parts_not_offered_says_so(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        "open('p-e.1.part_id'); type('level-1'); out.push(state());"
        "click(button('more')); out.push(state()); type('xyz'); out.push(state());",
    )

    assert "No part matches “level-1”." in out[0]["list"]
    assert "1 part that this row does not offer matches." in out[0]["list"]
    assert 'data-pk="more">Show them' in out[0]["list"]
    assert L1_REASON in out[1]["list"]
    assert "Check the spelling, or search by make, model, ordering code" in out[2]["list"]


def test_chips_narrow_across_groups_add_within_and_hide_when_they_cannot_narrow(
    tmp_path: Path,
) -> None:
    out = _run(
        tmp_path,
        "open('p-e.1.part_id'); out.push(state());"
        "click(chip('125 V DC', 'Supply')); out.push(state());"
        "click(chip('100M MM', 'Ports')); out.push(state());"
        "click(chip('1G SFP', 'Ports')); out.push(state());",
    )

    first, supply, mm, both = out
    assert 'role="toolbar"' in first["chips"]
    assert 'data-chip="1G SFP"' in first["chips"]  # 2 of 3 have it
    assert 'data-chip="125 V DC"' in first["chips"]
    assert first["chips"].count('tabindex="0"') == 1  # one tab stop
    assert supply["names"][:2] == ["Siemens RST-2228", "Moxa EDS-24"]
    assert mm["names"][:1] == ["Moxa EDS-24"]  # 125 V DC and 100M MM
    assert both["names"][:2] == [
        "Siemens RST-2228",
        "Moxa EDS-24",
    ]  # 1G SFP or 100M MM, at 125 V DC
    assert 'aria-pressed="true"' in both["chips"]


def test_the_keys_move_pick_and_close(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        "open('p-e.1.part_id'); key('ArrowDown'); out.push(state().active);"
        "key('PageDown'); out.push(state().active); key('Home', { ctrl: true });"
        "out.push(state().active); key('ArrowUp'); out.push(state().active);"
        "key('ArrowDown'); const e = key('Enter'); await tick();"
        "out.push([els['p-e.1.part_id'].value, changes, active && active.id, pop.removed]);"
        "open('p-e.1.part_id'); const esc = key('Escape');"
        "out.push([esc.stopped, pop.removed, active && active.id, changes.length]);",
    )

    assert out[:4] == ["pkr-o1", "pkr-o3", "pkr-o0", "pkr-o0"]
    value, changes, focus, closed = out[4]
    assert value == "MOX-PT-G7728"
    assert changes == [["p-e.1.part_id", "MOX-PT-G7728", "change"]]
    assert focus == "p-e.1.part_id"
    assert closed
    stopped, closed, focus, n = out[5]
    assert stopped  # a dialog the picker is in stays open
    assert closed
    assert focus == "p-e.1.part_id"
    assert n == 1  # nothing picked


def test_a_click_picks_the_part_under_the_pointer(tmp_path: Path) -> None:
    out = _run(
        tmp_path, "open('p-e.1.part_id'); click(option(2)); out.push([changes, pop.removed]);"
    )

    assert out[0] == [[["p-e.1.part_id", "MOX-EDS-24", "change"]], True]


def test_a_first_option_without_a_part_comes_first(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        "draw('s', { label: 'Part for L1 switch', value: '', list: L2,"
        " none: { text: 'The sizing picks the switch', help: 'The engine picks it.' } });"
        "open('s'); out.push(state()); key('Enter'); out.push([els.s.value, changes]);",
    )

    assert out[0]["names"][0] == "The sizing picks the switch"
    assert out[1] == ["", [["s", "", "change"]]]


def test_a_list_read_from_the_api_says_it_is_reading_first(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        "let done; draw('lm', { label: 'Part', value: '',"
        " load: () => new Promise((r) => { done = r; }) });"
        "open('lm'); out.push(state());"
        "done({ rule: 'Any library part', library: { name: 'psa-devices', version: '1.31.0' },"
        " parts: [P.rst, P.l1] }); await tick(); out.push(state());",
    )

    assert "Reading the parts…" in out[0]["list"]
    assert out[1]["names"] == ["Siemens RST-2228", "Siemens RST-2228"]
    assert "RST2228-L1" in out[1]["list"]  # two parts share a make and model: their ids show
    assert out[1]["rule"].startswith("Any library part")
    assert out[1]["lib"] == "psa-devices 1.31.0"


# ---------- plan M183: a substation's own parts as ordered, in a group of their own ----------

ORDERED_STEPS = (
    "const RST_GW = { ...P.rst, part_id: 'RST2228-L2+l2', row: 'L2 switch',"
    " ordering_code: 'RST-X1', facts: ['Part number RST-X1', ...P.rst.facts] };"
    "const THEIRS = { rule: 'The parts as ordered on Parts, and any library part',"
    " library: { name: 'psa-devices', version: '1.31.0' }, parts: [P.rst, P.moxa],"
    " ordered: [RST_GW] };"
    "draw('ph', { label: 'Device to add', value: '', load: () => Promise.resolve(THEIRS) });"
    "open('ph'); await tick();"
)


def test_m183_the_parts_as_ordered_come_first_under_their_own_heading(tmp_path: Path) -> None:
    (s,) = _run(tmp_path, ORDERED_STEPS + "out.push(state());")

    assert s["names"] == ["L2 switch: Siemens RST-2228", "Siemens RST-2228", "Moxa PT-G7728"]
    heads = re.findall(r'<div class="pkr-group" role="presentation">([^<]*)<', s["list"])
    assert heads == ["As ordered on Parts ", "Library parts "]
    first, rest = s["list"].split("Library parts", 1)
    assert "As ordered on Parts" in first
    assert "RST2228-L2+l2" not in rest
    assert "Part number RST-X1 · 125 V DC · 77 W" in first  # what the row changed, first
    assert s["rule"].startswith("The parts as ordered on Parts, and any library part")
    assert s["rule"].endswith("· 3 parts</span>")
    assert s["live"] == "3 parts"
    assert active_is_first(s)


def test_m183_a_part_as_ordered_is_picked_with_its_rows_name(tmp_path: Path) -> None:
    out = _run(
        tmp_path,
        ORDERED_STEPS + "key('Enter'); out.push([changes, els.ph.value,"
        " els.ph.firstElementChild.textContent]);",
    )

    assert out[0] == [
        [["ph", "RST2228-L2+l2", "change"]],
        "RST2228-L2+l2",
        "L2 switch: Siemens RST-2228",
    ]


def test_m183_a_search_by_the_rows_part_number_finds_only_its_part(tmp_path: Path) -> None:
    (s,) = _run(tmp_path, ORDERED_STEPS + "type('rst-x1'); out.push(state());")

    assert s["names"] == ["L2 switch: Siemens RST-2228"]
    assert "Library parts" not in s["list"]
    # its facts show the part number, so no "Code RST-X1" line repeats what was found
    assert "Part number RST-X1" in s["list"]
    assert "Code RST-X1" not in s["list"]


def test_m183_a_list_without_parts_as_ordered_has_no_heading(tmp_path: Path) -> None:
    (s,) = _run(
        tmp_path,
        "draw('lm', { label: 'Part', value: '', load: () => Promise.resolve({ rule: 'Any library"
        " part', library: { name: 'psa-devices', version: '1.31.0' }, parts: [P.rst, P.moxa],"
        " ordered: [] }) }); open('lm'); await tick(); out.push(state());",
    )

    assert s["names"] == ["Siemens RST-2228", "Moxa PT-G7728"]
    assert "pkr-group" not in s["list"]


def test_m183_the_two_loaders_read_their_own_endpoints(tmp_path: Path) -> None:
    """App.allParts stays every library part; App.substationParts adds the parts as ordered."""
    out = _run(
        tmp_path,
        "const calls = []; globalThis.Bridge = { call: (...a) => { calls.push(a);"
        " return Promise.resolve(null); } };"
        "S.project = { file: 'C:/p/project.yaml' }; S.sub = 'gis01';"
        "App.allParts(); App.substationParts(); out.push(calls);",
    )

    assert out[0] == [
        ["part_picker", "C:/p/project.yaml", "gis01"],
        ["substation_part_picker", "C:/p/project.yaml", "gis01"],
    ]
