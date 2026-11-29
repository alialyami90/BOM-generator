"""The desktop app's UI files: complete, offline and in step with the M9 design (ADR 0011, 0015)."""

import ast
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from bomgen.app.api import Api
from bomgen.app.window import INDEX, UI_DIR
from bomgen.models.substation import Tagging

REPO = Path(__file__).parents[3]
DESIGN = REPO / "docs" / "ui"
UI_FILES = sorted(p for p in UI_DIR.rglob("*") if p.is_file())
TEXT_FILES = [p for p in UI_FILES if p.suffix in {".html", ".css", ".js"}]
# Fetches a resource from the network: an attribute, a CSS url() or @import, or fetch().
REMOTE = re.compile(
    r"""(?:src|href)\s*=\s*["']?(?:https?:)?//|url\(\s*["']?(?:https?:)?//|@import|fetch\(""",
    re.IGNORECASE,
)


def index_references() -> list[str]:
    html = INDEX.read_text(encoding="utf-8")
    return re.findall(r"""(?:src|href)="([^"#][^"]*)\"""", html)


def test_index_loads_only_files_that_exist_in_the_ui_folder() -> None:
    references = index_references()

    assert references
    for reference in references:
        assert (UI_DIR / reference).is_file(), reference


def test_every_script_in_the_ui_folder_is_loaded() -> None:
    scripts = {p.name for p in UI_DIR.glob("*.js")}

    assert scripts == {r for r in index_references() if r.endswith(".js")}


@pytest.mark.parametrize("path", TEXT_FILES, ids=lambda p: p.name)
def test_ui_never_loads_anything_from_the_network(path: Path) -> None:
    assert not REMOTE.findall(path.read_text(encoding="utf-8"))


def test_fonts_come_from_the_ui_folder() -> None:
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    fonts = re.findall(r"""url\("(fonts/[^"]+)"\)""", css)

    assert len(fonts) == 2
    for font in fonts:
        assert (UI_DIR / font).is_file()


def test_tokens_match_the_design() -> None:
    # Regenerate in docs/ui (node docs/ui/tools/build-tokens.mjs), then copy here.
    design = DESIGN / "prototype" / "tokens.css"
    assert (UI_DIR / "tokens.css").read_bytes() == design.read_bytes()


def _m137_tokens(theme: str) -> dict[str, str]:
    """The colour tokens of one theme, by name, from the app's tokens.css."""
    css = (UI_DIR / "tokens.css").read_text(encoding="utf-8")
    start = css.index(
        ':root, :root[data-theme="light"] {' if theme == "light" else ':root[data-theme="dark"] {'
    )
    block = css[start : css.index("\n}", start)]
    return dict(re.findall(r"--([\w-]+): (#[0-9A-Fa-f]{6});", block))


def _m137_contrast(a: str, b: str) -> float:
    """WCAG 2 contrast ratio of two #RRGGBB colours."""

    def luminance(colour: str) -> float:
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_n16_the_unsaved_marker_stands_3_to_1_against_the_page(theme: str) -> None:
    """Gap closure N16 (M137, UI 22): the dot beside an unsaved field is a graphic that carries
    meaning, so it needs 3:1 against what it sits on (WCAG 1.4.11)."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    rule = next(line for line in css.splitlines() if line.startswith(".chg {"))
    token = re.search(r"background: var\(--([\w-]+)\)", rule)
    assert token is not None
    tokens = _m137_tokens(theme)

    grounds = (
        "color-surface",
        "color-surface-sunken",
        "color-surface-band",
        "color-selection",
    )
    for ground in grounds:
        assert _m137_contrast(tokens[token.group(1)], tokens[ground]) >= 3, ground


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_n16_the_primary_button_keeps_4_5_to_1_at_rest_and_on_hover(theme: str) -> None:
    """Gap closure N16 (M137, UI 23): the dark theme's hover colour was too light for the
    button's white text."""
    tokens = _m137_tokens(theme)

    for ground in ("color-action", "color-action-hover"):
        assert _m137_contrast(tokens["color-on-action"], tokens[ground]) >= 4.5, ground


@pytest.mark.parametrize("font", sorted((DESIGN / "fonts").iterdir()), ids=lambda p: p.name)
def test_fonts_and_licences_match_the_design(font: Path) -> None:
    assert (UI_DIR / "fonts" / font.name).read_bytes() == font.read_bytes()


def test_prototype_state_controls_are_not_in_the_app() -> None:
    for path in TEXT_FILES:
        text = path.read_text(encoding="utf-8")
        assert "Prototype states" not in text, path.name
        assert "proto-panel" not in text, path.name


def test_content_security_policy_allows_nothing_from_outside_the_ui_folder() -> None:
    html = INDEX.read_text(encoding="utf-8")
    match = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html)

    assert match
    policy = dict((d.split()[0], d.split()[1:]) for d in match.group(1).split(";") if d.strip())
    assert policy["default-src"] == ["'none'"]
    for directive, sources in policy.items():
        assert all(s.startswith("'") or s == "data:" for s in sources), directive


def bridge_calls() -> list[str]:
    """The first argument of every ``Bridge.call(`` in the screens, as written."""
    calls = []
    for script in sorted(UI_DIR.glob("*.js")):
        if script.name == "bridge.js":
            continue
        for match in re.finditer(r"Bridge\.call\(([^,)]*)", script.read_text(encoding="utf-8")):
            calls.append(match.group(1))
    return calls


def test_the_window_works_below_1280_by_720() -> None:
    """Gap closure G7 (M112): a 1366 x 768 screen at 125 % is about 1093 x 560, and a
    1920 x 1080 one at 175 % about 1097 x 560. The page lays out down to a floor below that,
    its areas scroll inside the window, and below the floor the window itself scrolls, so no
    control is cut off with no way to reach it."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    body = css[css.index("\nbody {") : css.index("}", css.index("\nbody {"))]
    width = re.search(r"min-width: (\d+)px", body)
    height = re.search(r"min-height: (\d+)px", body)
    assert width is not None
    assert height is not None
    assert int(width.group(1)) <= 1024
    assert int(height.group(1)) <= 540
    html = css[css.index("\nhtml {") : css.index("}", css.index("\nhtml {"))]
    assert "overflow: auto" in html  # below the floor the window scrolls, nothing is clipped
    assert "grid-template-columns: minmax(0, 1fr);" in body  # the rows shrink with the window
    assert ".content { overflow: auto;" in css  # the page area scrolls inside the window
    path = css[css.index(".status-path {") : css.index("}", css.index(".status-path {"))]
    assert "text-overflow: ellipsis" in path  # one line, however long the path
    assert "white-space: nowrap" in path
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert ui.count('class="status-path') == 2  # the substation file and the project folder
    assert "overflow-y: auto" in css[css.index("\n.nav {") : css.index("}", css.index("\n.nav {"))]


def test_every_endpoint_the_screens_call_exists() -> None:
    calls = bridge_calls()
    names = {name for call in calls for name in re.findall(r"'([^']*)'", call)}

    assert calls
    # a name held in a variable could not be checked here
    assert [
        c for c in calls if not re.fullmatch(r"\s*(?:\w+\s*\?\s*)?'\w+'(?:\s*:\s*'\w+')?\s*", c)
    ] == []
    missing = sorted(n for n in names if n.startswith("_") or not callable(getattr(Api, n, None)))
    assert missing == []


LOOSE = UI_DIR / "screens-loose.js"


def test_no_side_stripe_markers_in_the_styles() -> None:
    # A coloured inset or left border wider than a hairline is below the design's craft floor.
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert not re.search(r"inset\s+[2-9]px\s+0\s+0|border-left:\s*[2-9]px", css)


def test_loose_quantity_copy_promises_only_what_the_model_takes() -> None:
    js = LOOSE.read_text(encoding="utf-8")
    assert "with a unit" not in js
    assert js.count("A whole number, or 1 Lot.") >= 2  # both add dialogs
    assert "Quantity is a whole number, or 1 Lot." in js  # the table foot


def test_loose_leave_dialog_offers_keep_discard_and_save() -> None:
    js = LOOSE.read_text(encoding="utf-8")
    for label in (">Keep editing<", ">Discard changes<", "Save and leave<"):
        assert label in js
    assert "Discard and leave" not in js


def test_library_pending_bar_says_nothing_is_applied_yet() -> None:
    js = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "not applied yet. Projects keep using" in js
    assert "Review and apply…" in js
    assert ">Keep editing<" in js


def test_a_local_library_version_reads_as_applied_local_edits() -> None:
    js = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    assert "local edits of" in js
    assert "applied " in js
    assert "badge('info', 'Local')" in js


def test_the_device_editor_edits_every_list_the_model_has() -> None:
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    for key in ("ports:", "children:", "terminals:", "loose_items:"):
        assert key in edit
    assert "can't be edited here yet" not in edit


def test_n19_the_librarys_part_fields_are_the_one_part_picker() -> None:
    """Plan N19, Q153 (4) (a): Start from, Parts it brings and Housekeeping open the picker
    over every part of the library with the pending changes (M178)."""
    library = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    edit = LIBEDIT.read_text(encoding="utf-8")
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")

    assert html.index("picker.js") < html.index("screens-library.js")
    assert "App.libraryParts = () => Bridge.call('library_part_picker');" in library
    assert "App.partField(id, { ...cfg, text: say(cfg.value), load: App.libraryParts," in library
    # Start from: a blank device first, as the select had it
    assert "App.libraryPartField('ad-from', { label: 'Start from', value: from," in edit
    assert "none: { text: 'A blank device' }" in edit
    assert "select('ad-from'" not in edit
    # Parts it brings: each row's part
    assert "kind === 'part' ? App.libraryPartField(id, { label: `${label}, row ${i + 1}`" in edit
    assert " list=\"dl-parts\"' : ''" not in edit
    # Housekeeping: None only for a role a brand set may leave empty
    assert "App.libraryPartField(`cat-${i}-part_id`, { label: `Part for " in library
    assert "none: OPTIONAL.includes(r.role) ? { text: 'None' } : null" in library
    assert 'id="cat-${i}-part_id"' not in library


def test_m184_successor_is_the_one_part_picker_with_none_first() -> None:
    """Q194, M178's open end: Successor was the last text field with the parts datalist."""
    edit = LIBEDIT.read_text(encoding="utf-8")

    assert (
        "else if (kind === 'part') html = App.libraryPartField(id, { label, value: v == null ?"
        " '' : String(v), none: { text: 'None' }," in edit
    )
    assert "dl-parts" not in edit
    # its refusals stay: a part of the library, not the part itself, only for an obsolete part
    assert "v === ED.key ? 'A part cannot be its own successor.'" in edit
    assert "`There is no part ${v} in the library.`" in edit
    assert "'Only an obsolete part names a successor." in edit


def test_m184_in_use_reads_the_where_used_scan_once_per_visit() -> None:
    """editing.md "Device editor", plan N19: the banner and the delete warning read the
    Library's Where used scan of every project Home lists, not the open substation."""
    edit = LIBEDIT.read_text(encoding="utf-8")
    library = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")

    assert "App.partUsage = usage;" in library
    load = edit[
        edit.index("  function loadDevice(") : edit.index("  /* The value as it now stands")
    ]
    assert "App.partUsage();" in load
    assert "library_part_users" not in load
    assert "users:" not in edit
    # Use this instead still lists the open substation's equipment rows
    assert "Bridge.call('library_part_users', from, S.project.file, S.sub)" in edit
    assert 'data-action="de-where"' in edit
    assert "ACTIONS['de-where'] = (el) => App.showWhereUsed(el.dataset.id);" in edit
    assert "Fixed once created: projects refer to it." in edit


def _in_use_js(call: str, tmp_path: Path, state: str = "loaded") -> Any:
    """Runs `call` against the device editor's In use words (screens-libedit.js) in node, over
    the Where used scan of the example project, a second project that uses the same parts and
    a third whose project file does not load; SEL-2241 comes with SEL-2240."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    usage = _example_usage(tmp_path)
    [example] = usage["projects"]
    other = {**example, "name": "Training", "file": "C:/t/project.yaml", "folder": "C:/t"}
    broken = {**other, "name": "Broken", "file": "C:/b/project.yaml", "substations": []}
    broken["problem"] = "Its project file has errors, so its substations were not read."
    usage["projects"] += [other, broken]
    js = LIBEDIT.read_text(encoding="utf-8")
    block = js[
        js.index("  /* ---------- In use (") : js.index("  /* ---------- Sources (ADR 0037)")
    ]
    script = tmp_path / "in-use.js"
    script.write_text(
        "const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')"
        ".replace(/\"/g, '&quot;');\n"
        "const banner = (k, t) => `<banner ${k}>${t}</banner>`;\n"
        "const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;\n"
        f"const USE = {{ state: {json.dumps(state)}, data: {json.dumps(usage)},"
        " failed: 'No access.' };\n"
        "const App = { partUsage: () => USE }, ACTIONS = {};\n"
        "const ED = { reply: { brought_by: [] } };\n"
        "const brought = (id, f) => { ED.reply.brought_by = id === 'SEL-2241' ? ['SEL-2240'] : [];"
        " return f(id); };\n"
        f"{block}\n"
        f"process.stdout.write(JSON.stringify({call}), () => process.exit(0));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


UNREAD = "1 project could not be read, so it is not counted."
AFTER = (
    "A project that uses it reports an error once it records the new version, until another"
    " part is picked."
)


def test_m184_the_in_use_banner_counts_every_project_home_lists(tmp_path: Path) -> None:
    out = _in_use_js(
        "{ used: brought('RST2228-L1-24MM', usesText), child: brought('SEL-2241', usesText),"
        " none: brought('NOPE-1', usesText) }",
        tmp_path,
    )

    assert out["used"] == f"Used in <b>2 substations</b> of 2 projects. {UNREAD}"
    assert out["child"] == (
        "No project uses this part directly. In the library it comes with"
        f' <span class="mono">SEL-2240</span>. {UNREAD}'
    )
    assert out["none"] == ""  # no banner for a part nothing uses


def test_m184_the_delete_warning_names_each_place_in_every_project(tmp_path: Path) -> None:
    out = _in_use_js(
        "{ used: brought('RST2228-L1-24MM', deleteUses), none: brought('NOPE-1', deleteUses) }",
        tmp_path,
    )
    [sub] = _example_usage(tmp_path / "again")["projects"][0]["substations"]
    places = "; ".join(x["text"] for x in sub["uses"]["RST2228-L1-24MM"])
    project = "JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS"

    used = out["used"]
    assert used.startswith("<banner bad><b>It is still used.</b> Used in <b>2 substations</b>")
    assert f"<li><b>{project}</b> \u00b7 GIS Substation: {places}</li>" in used
    assert f"<li><b>Training</b> \u00b7 GIS Substation: {places}</li>" in used
    assert (
        f"{UNREAD} After you apply this change, a project that records the new version reports"
        " an error until another part is picked.</p></banner>" in used
    )
    assert out["none"] == (
        f'<p class="muted small">No project on this PC uses this part. {UNREAD} {AFTER}</p>'
    )


def test_m184_the_delete_warning_while_the_scan_reads_and_when_it_failed(tmp_path: Path) -> None:
    loading = _in_use_js("deleteUses('NOPE-1')", tmp_path, "loading")
    failed = _in_use_js("deleteUses('NOPE-1')", tmp_path / "f", "failed")

    assert loading == (
        '<p class="muted small" role="status" aria-busy="true">Reading where it is used\u2026</p>'
    )
    assert failed == (
        '<p class="muted small">Where it is used is not known: the projects could not be read.'
        f" No access. {AFTER}</p>"
    )


def test_m81_function_tags_are_edited_and_searched() -> None:
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    library = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    picker = (UI_DIR / "picker.js").read_text(encoding="utf-8")  # plan Q184: the picker's file
    assert "['tags', 'Function tags', 'tags'" in edit
    assert "if (kind === 'tags') return [t.split" in edit  # none is an empty list, not null
    assert (
        "...(p.tags || [])].map(norm).join('|')" in library
    )  # plan N2: one search with the picker
    assert "App.partFind(q, o)" in picker  # plan N19: the picker calls the Library's one search


def test_adr_0042_the_device_editor_edits_the_operating_temperature_as_two_ends() -> None:
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "['operating_temp_c__min', 'Lowest operating temperature', 'snum'" in edit
    assert "['operating_temp_c__max', 'Highest operating temperature', 'snum'" in edit
    # both ends are checked and saved as the one model field
    assert "Bridge.call('check_library_field', id, top, r)" in edit
    assert "...draft.filter(([k]) => !isRec(k) && !isEnd(k)), ...ranges" in edit
    assert "const RANGES = { operating_temp_c: 'Operating temperature' }" in edit


LIBEDIT = UI_DIR / "screens-libedit.js"


def _libedit_run(steps: str, tmp_path: Path) -> Any:
    """Runs the device editor's field table, its N12 rules and `parse` in node, over a stand-in
    `ED`; ``steps`` is JavaScript that sets ``ED.reply.device`` and ``ED.draft`` and ends with
    ``out(value)``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = LIBEDIT.read_text(encoding="utf-8")
    table = js[js.index("  const ED = {") : js.index("  function loadDevice(")]
    parse = js[js.index("  function parse(") : js.index("  function control(")]
    script = tmp_path / "libedit.js"
    script.write_text(
        "const current = (k) => ED.reply.device[k] ?? null;\n"
        "const value = (k) => (k in ED.draft ? ED.draft[k] : current(k));\n"
        f"{table}\n{parse}\n"
        "ED.reply = { device: {} };\n"
        "const SEVEN = ['input_v_min', 'input_v_max', 'inrush_ms', 'tag_pattern', 'media',"
        " 'length_m', 'note'];\n"
        "const seen = () => FIELDS.filter((f) => SEVEN.includes(f[0]) && shown(f))"
        ".map((f) => f[0]);\n"
        "const out = (v) => process.stdout.write(JSON.stringify(v), () => process.exit(0));\n"
        f"{steps}\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def test_n12_the_editor_places_the_seven_fields_beside_their_neighbours() -> None:
    """editing.md "the seven fields of plan N12": each row's place."""
    edit = LIBEDIT.read_text(encoding="utf-8")

    def order(*keys: str) -> list[int]:
        return [edit.index(f"['{key}', ") for key in keys]

    electrical = order(
        "power_supplies", "input_v_min", "input_v_max", "unit_power_w", "inrush_a", "inrush_ms"
    )
    assert electrical == sorted(electrical)
    assert order("inrush_ms", "load_type") == sorted(order("inrush_ms", "load_type"))
    identity = order("purdue_level", "tag_pattern", "state", "successor", "note")
    assert identity == sorted(identity)
    assert edit.index("['note', ") < edit.index("electrical: ['Electrical'")
    ports = order("height_u", "cores", "media", "length_m")
    assert ports == sorted(ports)
    for row in (
        "['input_v_min', 'Lowest input voltage', 'pos', ",
        "['input_v_max', 'Highest input voltage', 'pos', ",
        "['inrush_ms', 'Inrush duration', 'pos', ",
        "['tag_pattern', 'Tag pattern', 'mono', ",
        "['media', 'Cable media', 'choice', ",
        "['length_m', 'Cable length', 'pos', ",
        "['note', 'Note on the last change', 'prose', ",
    ):
        assert row in edit
    for words in (
        "{ ph: 'e.g. 88', bad: 'Enter a number above 0, for example 88.', when: 'supply' }",
        "{ ph: 'e.g. 300', bad: 'Enter a number above 0, for example 300.', when: 'supply' }",
        "{ ph: 'e.g. 3.6', bad: 'Enter a number above 0, for example 3.6.', when: 'supply' }",
        "{ ph: 'e.g. 2', bad: 'Enter a length in metres above 0, for example 2.', when: 'cable' }",
        "{ ph: 'e.g. {prefix}-MONITOR' }",
        "{ ph: 'e.g. Waiting for the datasheet of the 125 V version' }",
        "Its source is asked under Sources.",
        "Shortest inrush that sizes an MCB",
        "Leave empty to build the tag from the tag type.",
        "standard cord lengths in Settings \u203a Design basis",
        "Shown in Review beside the date and who.",
        "MM: 'MM (multi-mode fibre)', SM: 'SM (single-mode fibre)', RJ45: 'RJ45 (copper)'",
        "A cord is suggested only when both are given.",
        '`<p class="muted small lib-note-tight">Last changed',
    ):
        assert words in edit, words


def test_n12_the_description_help_names_the_placeholders_the_model_takes() -> None:
    """editing.md N12: the description's help named {side}, which the model refuses."""
    edit = LIBEDIT.read_text(encoding="utf-8")

    assert "{side}" not in edit
    assert (
        'Placeholders in braces are filled in by the engine: <span class="mono">{lan}</span>, '
        '<span class="mono">{level}</span> and <span class="mono">{purpose}</span>.' in edit
    )


def test_n12_a_field_shows_when_it_applies_to_the_part_or_holds_a_value(tmp_path: Path) -> None:
    """Question M140-9 (a), Ali 2026-11-29: by the supply type or the Cable category, or a
    value the part already holds, so a figure that came in by CSV is never hidden."""
    shown = _libedit_run(
        "const of = (device, draft = {}) => { ED.reply.device = device; ED.draft = draft;"
        " return seen(); };\n"
        "out({ dc: of({ category: 'rtac', supply_type: 'VDC' }),"
        " ac: of({ category: 'monitor', supply_type: 'VAC' }),"
        " cable: of({ category: 'cable' }),"
        " sfp: of({ category: 'sfp' }),"
        " sfpWithLength: of({ category: 'sfp', length_m: 2 }),"
        " cordEmptied: of({ category: 'sfp', length_m: 2 }, { length_m: null }),"
        " supplyPicked: of({ category: 'sfp' }, { supply_type: 'VAC' }),"
        " cableWithInrush: of({ category: 'cable', inrush_ms: 3.6 }) });",
        tmp_path,
    )

    supply = ["input_v_min", "input_v_max", "inrush_ms"]
    always = ["tag_pattern", "note"]
    assert sorted(shown["dc"]) == sorted(shown["ac"]) == sorted(supply + always)
    assert sorted(shown["cable"]) == sorted(["media", "length_m", *always])
    assert sorted(shown["sfp"]) == sorted(always)
    assert sorted(shown["sfpWithLength"]) == sorted(["media", "length_m", *always])
    assert sorted(shown["cordEmptied"]) == sorted(["media", "length_m", *always])
    assert sorted(shown["supplyPicked"]) == sorted(supply + always)
    assert sorted(shown["cableWithInrush"]) == sorted(["inrush_ms", "media", "length_m", *always])


def test_n12_a_figure_field_refuses_text_in_its_own_words_and_sends_0_to_the_model(
    tmp_path: Path,
) -> None:
    parsed = _libedit_run(
        "const bad = 'Enter a number above 0, for example 88.';\n"
        "out(['88', '12.5', '0', '-1', 'abc', ''].map((t) => parse('pos', t, bad)));",
        tmp_path,
    )

    bad = "Enter a number above 0, for example 88."
    assert parsed == [
        [88, None],
        [12.5, None],
        [0, None],  # the model refuses it, in the field's words (library_edit.in_words)
        ["-1", bad],
        ["abc", bad],
        [None, None],
    ]


def test_n12_the_input_range_is_checked_on_the_form_under_the_end_just_left(
    tmp_path: Path,
) -> None:
    """The model checks one end against the other as saved, so the form checks the pair."""
    errors = _libedit_run(
        "ED.reply.device = { supply_type: 'VDC', input_v_min: 88, input_v_max: 300 };\n"
        "const step = (key, v) => { ED.draft[key] = v; ED.left = key; rangeRule();"
        " return { ...ED.errors }; };\n"
        "ED.draft = {}; ED.errors = {};\n"
        "out([step('input_v_max', 50), step('input_v_min', 40), step('input_v_min', 'x')]);",
        tmp_path,
    )

    pair = "The lowest input voltage must not be above the highest."
    assert errors[0] == {"input_v_max": pair}
    assert errors[1] == {}
    assert errors[2] == {}


def test_n12_review_names_the_seven_fields_with_their_units(tmp_path: Path) -> None:
    lines = _libedit_run(
        "out([['input_v_max', '300'], ['input_v_min', '88'], ['inrush_ms', '3.6'],"
        " ['length_m', '2'], ['media', 'SM'], ['tag_pattern', '{prefix}-HWIO'],"
        " ['note', 'x']].map(([k, v]) => `${labelOf(k)}: ${withUnit(k, v)}`));",
        tmp_path,
    )

    assert lines == [
        "Highest input voltage: 300 V",
        "Lowest input voltage: 88 V",
        "Inrush duration: 3.6 ms",
        "Cable length: 2 m",
        "Cable media: SM",
        "Tag pattern: {prefix}-HWIO",
        "Note on the last change: x",
    ]


def test_the_device_editor_has_a_datasheet_tab_on_the_record() -> None:
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "datasheet: ['Datasheet'" in edit
    assert "Bridge.call('set_library_record_fields'" in edit
    assert "Bridge.call('check_library_record'" in edit


def test_csv_import_screen_loads_before_the_editor_so_the_pending_bar_wraps_it() -> None:
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    assert html.index("screens-libcsv.js") < html.index("screens-libedit.js")
    js = (UI_DIR / "screens-libcsv.js").read_text(encoding="utf-8")
    assert "Bridge.call('preview_library_csv'" in js
    assert "Bridge.call('add_library_csv'" in js
    assert "goes to pending changes, not straight into the library" in js


def test_alternatives_compare_with_a_signed_delta_chip_not_colour_alone() -> None:
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "alternatives: ['Alternatives'" in edit
    assert "Bridge.call('library_alternatives'" in edit
    assert "`${v > 0 ? '+' : '\u2212'}" in edit
    assert 'data-action="add-alternative"' in edit


def test_project_creation_is_live_and_deleting_a_project_asks_for_its_name() -> None:
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "later()" not in js
    for name in ("create_project", "create_substation", "rename_project", "rename_substation"):
        assert f"Bridge.call('{name}'" in js
    assert "field(`Type ${esc(p.name)} to confirm`" in js  # polish-v07 N17.3


def test_n8_new_substation_is_two_steps_and_asks_for_the_design_basis() -> None:
    """Plan N8 (M163), docs/ui/editing.md "New substation: two steps" and components.md
    "Two-step dialog": the name first; a copy or a template is created from step 1; a blank
    one goes on to its design basis, each value filled in and marked Assumed."""
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert "Bridge.call('new_substation_basis', p.file)" in js
    assert "Bridge.call('check_new_substation_basis', NS.values)" in js
    assert js.index("field('Name', input('ns-name'") < js.index("field('Start from'")
    assert 'const stepTag = (n) => ` <span class="step">Step ${n} of 2</span>`;' in js
    assert "data-action=\"${blank ? 'ns-next' : 'ns-create-copy'}\">${blank ? 'Next'" in js
    assert '<button class="btn btn--ghost foot-left" data-action="ns-back">' in js
    assert "Enter a name, for example GIS Substation 04." in js
    assert "${esc(NS.name)}: design basis${stepTag(2)}" in js
    assert "badge('warn', 'Assumed', 'warn')" in js
    assert 'id="ns-say" aria-live="polite"' in js
    assert 'data-action="ns-confirm-all"' in js
    assert "and ${one ? 'stays' : 'stay'} marked until you confirm" in js
    assert "$('#overlay').dataset.typed = '1';" in js  # step 2 never closes on a click beside it
    assert "design ${left === 1 ? 'value is' : 'values are'} assumed: confirm" in js
    # plan Q135 (1) (a): the enclosure and the documents left the dialog
    assert "ns-enc-" not in js
    assert "ns-doc-" not in js
    assert "Both are marked Assumed: change them on a panel's Enclosure tab" in js
    for rule in (".dialog h2 .step {", ".dialog .foot .foot-left {", ".field > .label-row {"):
        assert rule in css
    assert ".field > label .ns-mark" not in css  # the mark is beside the label, not in it
    # the old step's grids went with it
    assert ".pr-enc-grid" not in css
    assert ".pr-doc-grid" not in css
    # the mark is the label's sibling, and its badge describes the field
    assert "App.assumedRow(field(NS_BASIS.find(([x]) => x === k)[1], ctl," in js
    assert "nsAssumed(k) ? `ns-m-${k}` : ''" in js


def test_project_overview_edits_client_logo_defaults_and_brands_in_the_app() -> None:
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "cannot be edited in the app yet" not in js
    for name in ("set_project_field", "check_project_field", "set_project_logo"):
        assert f"Bridge.call('{name}'" in js
    assert "Same as the AC branches" in js  # mcb_dc, ADR 0023


def test_parts_edits_the_network_inputs_with_a_setup_card_for_a_new_substation() -> None:
    js = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    for name in ("set_substation_field", "check_substation_field", "start_parts"):
        assert f"Bridge.call('{name}'" in js
    assert "function setupCard(p, rows)" in js
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".setup li.done svg" in css


def _m176_setup_steps(tmp_path: Path, confirm: list[str] | None) -> list[str]:
    """The Parts setup card's steps of a new blank substation whose DC voltage is assumed
    (plan N8): each step's title, text and action as one line; ``confirm`` confirms values
    first, None draws the example's gis01, which never had an assumed value."""
    api, project = _m141_example(tmp_path)
    setup = {
        "cabinet_name": "SCADA Cabinet {n}",
        "design_basis": {"dc_voltage_v": "125", "ac_voltage_v": "230"},
        "confirmed": ["ac_voltage_v"],
    }
    made: Any = api.create_substation(project, "GIS 02", None, setup)["data"]
    if confirm:
        api.confirm_design_basis(project, made["id"], confirm)
    page: Any = api.parts_page(project, made["id"])["data"]
    if confirm is None:  # the example's own basis, with its equipment taken away
        example: Any = api.parts_page(project, "gis01")["data"]
        page = example | {"equipment": []}
    scripts = (
        "picker.js",
        "screens-substation.js",
        "screens-parts.js",
        "drag.js",
        "screens-panels.js",
    )
    html = _m141_run(tmp_path, scripts, {"parts_page": page}, "out(await visit('#/parts'));")
    card = html[html.index('class="setup pp-setup"') : html.index("</ol>")]
    steps = []
    for li in card.split("<li")[1:]:
        state, body = re.match(r' class="([^"]*)">(.*)', li, re.S).groups()  # type: ignore[union-attr]
        words = [w.strip() for w in re.split(r"<[^>]+>", body) if w.strip()]
        steps.append(f"{state or 'todo'}: {' | '.join(words)}")
    return steps


def test_n8_the_parts_setup_card_asks_to_confirm_the_assumed_design_basis(tmp_path: Path) -> None:
    """editing.md "New substation: two steps" and states.md 6.5: the card's third step says what
    is assumed and where it came from, and leads to Settings, Design basis."""
    steps = _m176_setup_steps(tmp_path, [])

    assert len(steps) == 4
    assert steps[2] == (
        "todo: Confirm the design basis | 1 value is assumed. It was filled in with the "
        "standard values. Confirm it or change it. | Open Design basis"
    )
    assert steps[3].endswith("Look at the panels | Check the layout, then run Checks and build.")


def test_n8_the_design_basis_step_is_done_once_nothing_is_assumed(tmp_path: Path) -> None:
    steps = _m176_setup_steps(tmp_path, ["dc_voltage_v"])

    assert steps[2] == (
        "done: Confirm the design basis | Every value was confirmed. Checks compares "
        "the parts with them."
    )


def test_n8_a_substation_that_assumed_nothing_has_no_design_basis_step(tmp_path: Path) -> None:
    steps = _m176_setup_steps(tmp_path, None)

    assert [s for s in steps if "design basis" in s] == []
    assert len(steps) == 3


def test_equipment_rows_are_edited_on_parts_and_removing_one_offers_undo() -> None:
    js = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    for name in ("add_equipment", "remove_equipment", "move_equipment"):
        assert f"Bridge.call('{name}'" in js
    assert "toast(removed(label, n), 'trash', () =>" in js
    assert "`Removed ${name}${n ? ` and its ${plural(n, 'unsaved change')}` : ''}." in js


def test_substation_settings_are_edited_through_the_shared_draft_form() -> None:
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "function draftForm(o)" in ui
    js = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert "App.draftForm({" in js
    assert "Editing substations in the app is not available yet" not in js
    assert "Reset all to defaults" in js


def test_g2_settings_shows_the_failure_block_when_the_substation_cannot_be_read(
    tmp_path: Path,
) -> None:
    """Plan G2: the lede no longer holds the error, and no muted line stays for good."""
    snaps = _failed_load(
        tmp_path,
        ("screens-substation.js",),
        "#/settings",
        {"parts_page": [INTERNAL]},
        ("open", "retry"),
    )
    block = _shows_the_block(snaps, "parts_page", "Could not read the substation")
    assert 'href="#/checks">Open Checks</a>' in block
    assert "Reading substation.yaml" not in snaps["open"]["html"]


def test_the_document_register_is_edited_with_confirm_add_and_remove_with_undo() -> None:
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    for name in ("confirm_project_field", "add_document", "remove_document", "restore_document"):
        assert f"Bridge.call('{name}'" in js
    assert "Pick another document there first." in js


def test_use_this_instead_hands_the_part_to_parts_as_an_unsaved_edit() -> None:
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "ACTIONS['use-instead']" in edit
    assert "pins stay put" in edit
    assert "Review and save it on Parts." in edit
    assert "App.useButton(id, r.part_id)" in (UI_DIR / "screens-library.js").read_text("utf-8")
    assert "App.holdParts = " in (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")


def test_overview_and_parts_use_the_shared_draft_form() -> None:
    for name in ("screens-projects.js", "screens-substation.js", "screens-parts.js"):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        assert "function toModel(" not in js  # one reader of typed values, in ui.js
    assert "const PO = App.draftForm({" in (UI_DIR / "screens-projects.js").read_text("utf-8")
    assert "const PF = App.draftForm({" in (UI_DIR / "screens-parts.js").read_text("utf-8")


def test_deleting_a_device_not_applied_yet_drops_it_from_the_pending_changes() -> None:
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "data-new=\"${isNew ? 1 : ''}\"" in edit
    assert "It is not in the library yet, so it goes at once" in edit
    assert "dropped from the pending changes" in edit


def test_loose_material_follows_the_design_review_notes() -> None:
    loose = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")
    assert "App.fixLine('lm-first-bad', bad)" in loose  # the count moves focus to the first one
    assert "Not fed: a free-text item has no library part" in loose
    assert "part_id: 'Part', fed_from: 'Fed from', children: 'Comes with'" in loose
    assert "toast(`Saved ${plural(n, 'change')}`" in loose
    assert "Saved substation.yaml" not in loose
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "fixLine(`${o.prefix}first-bad`, bad)" in ui


# -- v0.2 polish (docs/ui/polish-v02.md) -------------------------------------------------------


def test_g2_loose_material_shows_the_failure_block_when_its_list_cannot_be_read(
    tmp_path: Path,
) -> None:
    """Plan G2."""
    snaps = _failed_load(
        tmp_path,
        ("screens-loose.js",),
        "#/loose",
        {"loose_material": [INTERNAL]},
        ("open", "retry"),
    )
    block = _shows_the_block(snaps, "loose_material", "Could not read the loose material")
    assert 'href="#/checks">Open Checks</a>' in block


_M144_PANELS = [
    {"id": "psa1", "name": "PSA Cabinet - 001", "sheet": "1", "generated": False},
    {"id": "ws", "name": "WS Console", "sheet": "10", "generated": False},
]
_M144_PAGE: dict[str, Any] = {
    "ok": True,
    "data": {
        "reason": None,
        "sheet_name": "Loose Material",
        "title": "Loose Material",
        "host_panel": "ws",
        "host_options": _M144_PANELS,
        "fed_options": _M144_PANELS,
        "parts": [
            {"part_id": "NAP-K55", "make": "Ultraview", "model": "NAP-K55", "category": "hmi"},
            {"part_id": "LPA37-696", "make": "Ultraview", "model": "LPA37-696", "category": "hmi"},
            {"part_id": "SEL-C662", "make": "SEL", "model": "C662", "category": "serial_cable"},
        ],
        "items": [
            {
                "part_id": "NAP-K55",
                "make": "Ultraview",
                "model": "NAP-K55",
                "qty": 1,
                "tag": "Annunciator",
                "children": ["LPA37-696"],
                "fed_from": "psa9",
            },
            {
                "part_id": "SEL-C662",
                "make": "SEL",
                "model": "C662",
                "qty": 2,
                "fed_from": "psa1",
                "cable": {"from_tag": "A", "to_tag": "B", "length_m": None},
            },
            {"description": "Cable ties", "qty": "1 Lot"},
        ],
    },
}


def _m144_rows(tmp_path: Path) -> list[str]:
    """The Loose material table's body rows, drawn by the real screen in node."""
    snaps = _failed_load(
        tmp_path, ("screens-loose.js",), "#/loose", {"loose_material": [_M144_PAGE]}
    )
    body = snaps["open"]["html"].split("<tbody>")[1].split("</tbody>")[0]
    return ["<tr>" + row for row in body.split("<tr>")[1:]]


def test_n11_46_a_loose_library_row_leads_with_make_and_model(tmp_path: Path) -> None:
    """polish-v07 N11.46 (M144): make and model first, the part id muted under it; the parts an
    item comes with and the Remove button are named the same way."""
    first, cable, free = _m144_rows(tmp_path)

    assert (
        '<span class="lm-part">Ultraview NAP-K55</span>'
        '<span class="cell-sub"><span class="mono">NAP-K55</span>'
        " \N{MIDDLE DOT} comes with Ultraview LPA37-696</span>" in first
    )
    assert 'aria-label="Remove Ultraview NAP-K55"' in first
    assert (
        '<span class="lm-part">SEL C662</span>'
        '<span class="cell-sub"><span class="mono">SEL-C662</span></span>' in cable
    )
    assert 'aria-label="Remove Cable ties"' in free


def test_n11_46_loose_messages_and_lists_name_a_part_by_make_and_model() -> None:
    js = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")

    assert "toast(`Removed ${nameOf(r.item) || r.item.description || 'the item'}`" in js
    assert "r.item.part_id || r.item.description" not in js
    # the rows and Suggest cables: the name first, the id under it (the library dialog is the
    # one part picker since M187)
    assert js.count('<span class="lm-part">${esc(nameOf(') == 2
    assert 'value="${esc(p.part_id)}"><span><span class="mono">' not in js
    assert "${esc(r.part_id || r.description)}" not in js


def test_n11_47_a_row_fed_from_a_panel_the_substation_lacks_says_so(tmp_path: Path) -> None:
    """polish-v07 N11.47 (M144): the stale value stays selectable, marked, and the cell is
    flagged; a row fed from a real panel is not."""
    first, cable, _free = _m144_rows(tmp_path)

    assert '<option value="psa9" selected>psa9 (no such panel)</option>' in first
    assert 'id="lm-fed-0" aria-invalid="true"' in first
    assert "(no such panel)" not in cable
    assert 'id="lm-fed-1"  data-dirty' in cable


def test_n17_5_loose_placeholders_are_an_instruction_or_an_example(tmp_path: Path) -> None:
    """polish-v07 N17.5 (M144)."""
    first, cable, _free = _m144_rows(tmp_path)

    assert 'placeholder="e.g. HMI-01"' in cable
    assert 'placeholder="Not printed"' in first
    assert 'placeholder="Length in m"' in cable
    assert 'placeholder="m"' not in cable
    assert "Designation on the sheet" not in cable


def test_l1_23_the_loose_material_screen_has_no_inline_style() -> None:
    """polish-v07 L1.23 (M144): its 16 style attributes are classes, each of them styled."""
    js = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")

    assert "style=" not in js
    used = {
        name
        for attr in re.findall(r'class="([^"]*)"', js)
        for name in re.findall(r"lm-[a-z0-9-]+", attr)  # also inside a template's quotes
    }
    assert len(used) >= 8
    for name in sorted(used):
        assert re.search(rf"\.{name}[ ,{{:]", css), name


def _ui_scripts() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in UI_DIR.glob("*.js")}


def test_unsaved_edits_use_the_changed_marker_not_the_revision_yellow() -> None:
    """polish-v02 item 1; components.md "Changed marker"."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert '<span class="chg" aria-hidden="true"></span><span class="sr-only">changed</span>' in ui
    assert ".field.changed" not in css
    assert "td.is-changed" in css
    assert ".table td.changed { background: var(--color-highlight-yellow)" in css  # Preview only
    for name, js in _ui_scripts().items():
        if name == "screens-preview.js":
            continue
        assert 'class="changed"' not in js, name
        assert "field changed" not in js, name


def test_every_number_input_is_right_aligned() -> None:
    """polish-v02 item 5."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".input--num { font-variant-numeric: tabular-nums; text-align: right; }" in css


def test_the_save_bar_fix_sentence_is_one_control() -> None:
    """polish-v02 item 6; components.md "Save bar"."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "const fixLine = (action, bad) =>" in ui
    assert "fixing</b> before you can save.</span></button>" in ui
    for name in ("screens-loose.js", "screens-libedit.js"):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        assert "fixLine(" in js, name
        assert "fixing</b></button> before you can save." not in js, name


def _redraw_run(steps: str, tmp_path: Path) -> Any:
    """Runs ui.js's "focus across a redraw" block in node on a stand-in page: ``holdFocus``,
    ``giveFocus`` and ``renderSoon`` with the page-wide pointer listeners. ``steps`` is
    JavaScript; ``renders`` counts the redraws, ``tick()`` runs the timers that are due,
    ``fire(type)`` sends a pointer event, and it ends with ``out(value)``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    start = js.index("  /* ---------- focus across a redraw")
    source = js[start : js.index("  function renderMain()", start)]
    script = tmp_path / "redraw.js"
    script.write_text(
        "let renders = 0, timers = [], active = null;\n"
        "const listeners = {}, byId = {};\n"
        "const render = () => { renders += 1; };\n"
        "const setTimeout = (f, ms) => { timers.push({ f, ms }); };\n"
        "const tick = (ms = 0) => { const due = timers.filter((t) => t.ms <= ms);\n"
        "  timers = timers.filter((t) => t.ms > ms); due.forEach((t) => t.f()); };\n"
        "const document = {\n"
        "  get activeElement() { return active; },\n"
        "  getElementById: (id) => byId[id] || null,\n"
        "  addEventListener: (type, f) => (listeners[type] ||= []).push(f),\n"
        "};\n"
        "const field = (id, more = {}) => ({ id, value: '', defaultValue: '', disabled: false,\n"
        "  selectionStart: 0, selectionEnd: 0, calls: [],\n"
        "  focus() { this.calls.push('focus'); active = this; },\n"
        "  setSelectionRange(a, b) { this.calls.push(`caret ${a}-${b}`); }, ...more });\n"
        "const main = { contains: (el) => !!el && !el.outside };\n"
        f"{source}\n"
        "const fire = (type) => (listeners[type] || []).forEach((f) => f({ type }));\n"
        "const out = (value) => console.log(JSON.stringify(value));\n"
        f"{steps}\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


def test_a_redraw_keeps_the_focused_field_its_caret_and_text_not_yet_committed(
    tmp_path: Path,
) -> None:
    """Gap closure G5 (M110): a redraw replaces the page's elements; the field the focus is
    in gets it back, with the caret where it was and the text typed since the field was drawn,
    so a field check that answers late changes no other field."""
    steps = (
        "active = field('st-b', { value: '12', defaultValue: '1', selectionStart: 2,\n"
        "  selectionEnd: 2 });\n"
        "const held = holdFocus(main);\n"
        "byId['st-b'] = field('st-b', { value: '1', defaultValue: '1' }); active = null;\n"
        "giveFocus(main, held);\n"
        "out([byId['st-b'].value, byId['st-b'].calls, active === byId['st-b']]);"
    )
    assert _redraw_run(steps, tmp_path) == ["12", ["focus", "caret 2-2"], True]


def test_a_redraw_does_not_put_stale_text_back_into_an_untouched_field(tmp_path: Path) -> None:
    """Gap closure G5 (M110): only text typed since the field was drawn is carried over; a
    field the focus merely sits in takes the value the redraw gives it (a reload from disk)."""
    steps = (
        "active = field('st-a', { value: 'old', defaultValue: 'old' });\n"
        "const held = holdFocus(main);\n"
        "byId['st-a'] = field('st-a', { value: 'new', defaultValue: 'new' }); active = null;\n"
        "giveFocus(main, held);\n"
        "out([byId['st-a'].value, active === byId['st-a']]);"
    )
    assert _redraw_run(steps, tmp_path) == ["new", True]


def test_a_redraw_leaves_the_focus_alone_when_it_cannot_be_given_back(tmp_path: Path) -> None:
    """Gap closure G5 (M110): no focus is forced on a field that is gone or disabled, on a
    control outside the page (the rail, a dialog), or on one with no id."""
    steps = (
        "const tries = [];\n"
        "active = field('gone'); let held = holdFocus(main); active = null;\n"
        "giveFocus(main, held); tries.push(active === null);\n"
        "active = field('off'); held = holdFocus(main);\n"
        "byId.off = field('off', { disabled: true }); active = null;\n"
        "giveFocus(main, held); tries.push(active === null);\n"
        "active = field('rail', { outside: true }); tries.push(holdFocus(main) === null);\n"
        "active = field(''); tries.push(holdFocus(main) === null);\n"
        "out(tries);"
    )
    assert _redraw_run(steps, tmp_path) == [True, True, True, True]


def test_a_change_does_not_redraw_in_the_middle_of_the_gesture_that_caused_it(
    tmp_path: Path,
) -> None:
    """Gap closure G5 (M110): the redraw after a change waits until Tab has moved the focus
    and, when a click caused the change, until the pointer is up, so the button under the
    pointer is still there for its click. It never waits for a release that does not come."""
    steps = (
        "renderSoon(); const atOnce = renders; tick(); const afterTab = renders;\n"
        "fire('pointerdown'); renderSoon(); tick(); const held = renders;\n"
        "fire('pointerup'); const onUp = renders; tick(); const afterClick = renders;\n"
        "fire('pointerdown'); renderSoon(); tick(); tick(400);\n"
        "out([atOnce, afterTab, held, onUp, afterClick, renders]);"
    )
    assert _redraw_run(steps, tmp_path) == [0, 1, 1, 1, 2, 3]


def test_the_page_redraw_and_the_draft_form_use_the_focus_keeping_redraw() -> None:
    """Gap closure G5 (M110): the page's redraw holds the focus around the swap, before a
    "Go to the field" focus; a drafted field's change and its late check redraw through
    ``renderSoon``, never straight from the change event."""
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    main = js[js.index("  function renderMain()") : js.index("  function render() {")]
    assert main.index("holdFocus(m)") < main.index("m.innerHTML = ") < main.index("giveFocus(m, ")
    assert main.index("giveFocus(m, ") < main.index("if (fixing)")
    end = js.index("    ACTIONS[o.prefix + 'first-bad']")
    form = js[js.index("  function draftForm(o) {") : end]
    assert form.count("renderSoon();") == 2
    assert "queueMicrotask(render)" not in form
    assert "render();" not in form.replace("renderSoon();", "")


def test_a_route_change_closes_an_open_dialog() -> None:
    """polish-v02 item 15."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "closeDialog(); render(); $('#main').scrollTop = 0;" in ui


def test_a_new_list_row_is_checked_once_it_is_filled_or_on_save() -> None:
    """polish-v02 item 2; editing.md "Validation"."""
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "const unfinished = (r) => Object.values(r).some((v) => v === '');" in edit
    assert "rows.filter((r) => !unfinished(r))" in edit
    assert "function checkUnfinished()" in edit
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".section > .err" in css


def test_choices_show_labels_not_enum_values() -> None:
    """polish-v02 item 3."""
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "const choiceName = (key, c) =>" in edit
    assert "serial_port: 'Serial port'" in edit or "catName(c.toLowerCase())" in edit
    assert "(choices[col] || []).map((c) => [c, choiceName(col, c)])" in edit
    assert "choices.map((c) => [c, choiceName(key, c)])" in edit


def test_the_datasheet_height_is_named_apart_and_power_input_is_a_textarea() -> None:
    """polish-v02 item 8."""
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "['rec__datasheet__height_u', 'Height in the datasheet', 'int', " in edit
    assert "The layout uses Ports and mounting \u203a Height." in edit
    assert "['rec__datasheet__power__input', 'Power input', 'area', " in edit


def test_row_delete_buttons_share_one_style() -> None:
    """polish-v02 item 14: muted, danger on hover."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".btn--del { color: var(--color-text-muted); }" in css
    for name in (
        "screens-libedit.js",
        "screens-parts.js",
        "screens-loose.js",
        "screens-projects.js",
    ):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        assert "btn--del" in js, name


def test_parts_rows_keep_to_their_column_and_a_part_change_says_what_was_cleared() -> None:
    """components.md "Parts and Device preview"; decision 1 of the M23 plan."""
    js = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".net-grid > * { min-width: 0; }" in css
    assert "Bridge.call('set_equipment_part'" in js
    assert "was' : 'were'} cleared, so the BOM prints the library's code." in js


def test_settings_names_the_resolved_brand_and_the_register_key() -> None:
    """polish-v02 items 7, 9 and 13."""
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert "'Same as AC branches'" in sub
    assert '<div class="form form--2 mt-3">${KINDS.map(' in sub
    assert "`Same as the project (${from})`" in sub
    assert "const docOpts = (p) => p.documents.map((d) => [d.key, docName(d)]);" in sub  # N11.20
    # M37 (audit APP-22) puts "Default" back on unchanged rows, as screens.md "Settings" shows.
    # ... and "From the design basis" on one the design basis feeds (plan M52b).
    assert "=== 'design_basis' ? 'From the design basis' : 'Default'}</span>`}</td></tr>`" in sub


def test_settings_has_the_design_basis_tab_after_general() -> None:
    """Plan M52b: the design basis tab, its fields written under design_basis; polish-v07
    L1.18 puts it second, after General, which the page opens on."""
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert "const tabsSettings = [['general', 'General'], ['basis', 'Design basis']," in sub
    assert "dc_voltage_v: [['design_basis', 'dc_voltage_v'], 'num']" in sub
    assert "[['design_basis', 'tagging', 'first_numbers', l], 'int']" in sub
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "if (kind === 'list') return [t.split(/[\\s,]+/).filter(Boolean), null];" in ui


# -- M141: polish-v07, the rows of setup-design-basis (Settings, Project, Home) -----------------

_M141_DRIVER = r"""
App.S.backend = 'yes';
App.S.project = { id: 'demo', file: 'C:/p/project.yaml', real: true, name: 'Demo', client: '',
  path: 'C:/p', logo: '', status: 'ok', statusText: '', documents: [], defaults: [], raw: null,
  library: { name: 'psa-devices', builtWith: '1.0.0', active: '1.0.0' }, brands: {},
  register: [], layoutAssumed: {}, vendorLists: [], makes: [], problems: [], backups: [],
  substations: [{ id: 'gis01', name: 'GIS 01', file: 'gis01/substation.yaml', panels: 2 }] };
App.S.sub = 'gis01';
if (!App.SCREENS.home) App.SCREENS.home = () => '<div class="page"><h1>Home</h1></div>';
const tick = async () => {
  for (let i = 0; i < 10; i++) await new Promise((r) => setTimeout(r, 0));
};
const main = () => T.els.main.innerHTML, overlay = () => T.els.overlay.innerHTML;
const visit = async (hash) => {
  location.hash = hash; (T.winL.hashchange || []).forEach((f) => f()); await tick(); return main();
};
const act = async (name, data = {}) => {
  App.ACTIONS[name]({ dataset: data }, null); await tick();
};
const change = async (id, value) => {
  const target = { id, value, type: 'text', dataset: {}, closest: () => null };
  (T.docL.change || []).forEach((f) => f({ target })); await tick();
};
const key = (k, target) => (T.docL.keydown || []).forEach((f) => f({ key: k, target,
  preventDefault() {} }));
// leave once the answer is written: a pipe takes 64 KB at a time on Linux
const out = (v) => { process.stdout.write(JSON.stringify(v) + '\n', () => process.exit(0)); };
"""


def _m141_run(tmp_path: Path, scripts: tuple[str, ...], replies: dict[str, Any], steps: str) -> Any:
    """Runs bridge.js, icons.js, ui.js and `scripts` in node on the stand-in page of G2, each
    endpoint answering its data in `replies`; `steps` is the body of an async function with
    `visit(hash)`, `act(action, dataset)`, `change(id, value)`, `key(key, target)`, `main()`,
    `overlay()`, `T` (focus, toasts, calls) and `out(value)`."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    names = ("bridge.js", "icons.js", "ui.js", *scripts)
    sources = "\n".join((UI_DIR / n).read_text(encoding="utf-8") for n in names)
    envelopes = {name: {"ok": True, "data": data} for name, data in replies.items()}
    script = tmp_path / "m141.js"
    script.write_text(
        _FAKE_DOM
        + f"const REPLIES = {json.dumps(envelopes)};\n"
        + "globalThis.pywebview = { api: new Proxy({}, { get: (_, name) => () => {\n"
        + "  T.calls.push(name); return Promise.resolve(REPLIES[name] || { ok: true, data: null });"
        + " } }) };\n"
        + sources
        + _M141_DRIVER
        + "(async () => {\n"
        + steps
        + "\n})().catch((e) => { console.error(e); process.exit(1); });\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def _m141_example(tmp_path: Path, *broken: tuple[str, str]) -> tuple[Api, str]:
    """The bridge over a copy of the example project, and that copy's project.yaml. Each
    (old, new) pair is replaced in its substation.yaml, and ("+", text) adds text at its end."""
    root = tmp_path / "workspace" / "p"
    shutil.copytree(REPO / "examples", root)
    file = root / "substations" / "gis01" / "substation.yaml"
    text = file.read_text(encoding="utf-8")
    for old, new in broken:
        text = text + new if old == "+" else text.replace(old, new)
    file.write_text(text, encoding="utf-8")
    api = Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )
    return api, str(root / "project.yaml")


def _m141_parts_page(tmp_path: Path, *broken: tuple[str, str]) -> dict[str, Any]:
    """The example's substation page as Settings loads it."""
    api, project = _m141_example(tmp_path, *broken)
    page = api.parts_page(project, "gis01")["data"]
    assert isinstance(page, dict)
    return page


def _m141_settings(tmp_path: Path, page: dict[str, Any], *routes: str) -> list[str]:
    """Settings drawn on `page`, once per route."""
    visits = ", ".join(f"await visit({json.dumps(r)})" for r in routes)
    html: list[str] = _m141_run(
        tmp_path, ("screens-substation.js",), {"parts_page": page}, f"out([{visits}]);"
    )
    return html


def _m141_banner(html: str) -> str:
    start = html.index('<div class="banner banner--bad"')
    return html[start : html.index("Open checks</a>", start)]


def test_l1_18_settings_opens_on_general_with_the_design_basis_second(tmp_path: Path) -> None:
    (html,) = _m141_settings(tmp_path, _m141_parts_page(tmp_path), "#/settings")

    tabs = re.findall(r'<button role="tab" id="tab-settings-(\w+)"[^>]*aria-selected="(\w+)"', html)
    assert tabs == [
        ("general", "true"),
        ("basis", "false"),
        ("documents", "false"),
        ("output", "false"),
        ("constants", "false"),
        ("yaml", "false"),
    ]


def test_l1_18_the_design_basis_tab_reads_notes_first_and_the_tags_last(tmp_path: Path) -> None:
    """The lede, Notes, voltage, time sync, scope, vendor list, Spare parts, Cord lengths, then
    Device tags and Nameplate text, which change least."""
    (html,) = _m141_settings(tmp_path, _m141_parts_page(tmp_path), "#/settings/basis")

    marks = [
        '<p class="lede muted lede-block"',
        'id="st-db_notes"',
        'id="st-db_dc_voltage_v"',
        'id="st-db_ac_voltage_v"',
        'id="st-db_time_sync"',
        'id="st-db_purdue_scope"',
        'id="st-db_vendor_list"',
        'id="db-spares"',
        "<h3>Cord lengths</h3>",
        "<h3>Device tags</h3>",
        "<h3>Nameplate text</h3>",
    ]
    at = [html.index(m) for m in marks]
    assert at == sorted(at)


def test_n8_settings_marks_each_assumed_value_and_confirm_is_a_change_to_save(
    tmp_path: Path,
) -> None:
    """Plan N8 (M163), components.md "Assumed mark": the banner with Confirm all, the badge
    and a Confirm button per value; Confirm turns the mark into Confirmed with the Changed
    marker, and Save writes the confirmation, after which the marks are gone."""
    page = _m141_parts_page(tmp_path)
    page["design_basis"] |= {
        "assumed": ["dc_voltage_v", "time_sync"],
        "filled_in": "filled in from GIS 01",
    }
    done = json.loads(json.dumps(page))
    done["design_basis"] |= {"assumed": [], "filled_in": "filled in from GIS 01"}
    steps = (
        "const first = await visit('#/settings/basis');\n"
        "await act('st-db-confirm', { k: 'dc_voltage_v' }); const second = main();\n"
        "App.network = { reload() {} }; T.calls.length = 0;\n"
        "await act('st-save'); out([first, second, T.calls.slice(), main()]);"
    )
    replies = {"parts_page": page, "confirm_design_basis": done}
    scripts = ("screens-projects.js", "screens-substation.js")  # App.assumedRow is in the first
    first, second, calls, saved = _m141_run(tmp_path, scripts, replies, steps)

    # the mark is the label's sibling on its row: the label names the field alone, and the
    # badge describes the field (M163 review)
    assert (
        '<div class="label-row"><label for="st-db_dc_voltage_v">DC supply voltage, V</label>'
        '<span class="ns-mark"><span id="st-db_dc_voltage_v-assumed">' in first
    )
    assert 'aria-describedby="st-db_dc_voltage_v-assumed st-db_dc_voltage_v-help"' in first
    assert '<select aria-describedby="st-db_time_sync-assumed" class="select' in first
    assert not re.search(r"<label[^>]*>(?:(?!</label>).)*<button", first, re.S)

    assert (
        "<b>2 values are assumed.</b> They were filled in from GIS 01 when this substation was "
        "created. Confirm each one, or change it. Checks warns until none is left." in first
    )
    assert 'data-action="st-db-confirm-all">Confirm all</button>' in first
    assert first.count("Assumed</span>") == 2
    assert 'aria-label="Confirm DC supply voltage">Confirm</button>' in first
    assert 'aria-label="Confirm Time synchronisation">Confirm</button>' in first
    assert first.index("<b>2 values are assumed.</b>") < first.index('<p class="lede muted')
    assert "<b>1 value is assumed.</b> It was filled in from GIS 01" in second
    row = '<div class="label-row"><label for="st-db_dc_voltage_v">'
    assert f'<div class="field is-changed">{row}' in second
    assert '<span class="muted small">Confirmed</span>' in second
    assert "confirm_design_basis" in calls
    assert "assumed.</b>" not in saved
    assert "Assumed</span>" not in saved


def test_n17_2_settings_placeholders_say_default_before_the_value(tmp_path: Path) -> None:
    """N17.1's rule: a stand-in starts with a word; "Not stated" is a word already."""
    page = _m141_parts_page(tmp_path)
    basis, constants = _m141_settings(tmp_path, page, "#/settings/basis", "#/settings/constants")

    shown = set(re.findall(r'placeholder="([^"]*)"', basis + constants))
    assert {
        *("Default A,B", "Default 1", "Default 11", "Default {tag}", "Default 0"),
        *("Default 2", "Default 5", "Not stated"),  # the cord lengths; external has none
        *("Default 125", "Default 230", "Default 25", "Default 140"),  # the constants
    } <= shown
    assert not [p for p in shown if re.fullmatch(r"[\d.]+|[A-Z,]+|\{tag\}", p)], shown


def test_n11_19_design_constants_show_the_label_alone_and_an_unknown_one_says_so(
    tmp_path: Path,
) -> None:
    page = _m141_parts_page(tmp_path)
    page["constants"].append({"key": "new_constant", "value": 1, "default": 1, "changed": False})

    (html,) = _m141_settings(tmp_path, page, "#/settings/constants")

    assert "<td>Minimum main MCB<" in html
    assert ">min_main_mcb_a<" not in html
    assert "<td>Unknown constant<" in html
    assert ">new_constant<" not in html


def test_n11_20_the_register_selects_name_a_document_by_number_then_title(
    tmp_path: Path,
) -> None:
    """The value written stays the key; the key shows only when number and title are empty."""
    page = _m141_parts_page(tmp_path)
    page["documents"][1]["title"] = "Power sheet"
    page["documents"][2]["doc_no"] = ""

    documents, output = _m141_settings(tmp_path, page, "#/settings/documents", "#/settings/output")

    for html in (documents, output):
        options = re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)</option>', html)
        assert ("gis01-bom", "VD-EL0009-861GISPSA-001") in options
        assert ("gis01-power", "VD-EL0009-861GISPSA-002 · Power sheet") in options
        assert ("gis01-heat", "gis01-heat") in options


def test_n11_21_no_file_name_gives_the_main_document_as_typed_and_what_to_do(
    tmp_path: Path,
) -> None:
    """A document the register lacks has no number or title: its name as typed, in quotes
    (states.md section 7, "the value as typed")."""
    page = _m141_parts_page(tmp_path)
    page["output"] |= {"document": "gis01-old", "entry": None, "result": None}

    (html,) = _m141_settings(tmp_path, page, "#/settings/output")

    assert (
        '<b>No file name.</b> The main document is "gis01-old", which is not in the register.'
        " Pick another."
    ) in html
    assert '<span class="mono">gis01-old' not in html


def test_n11_22_a_problem_on_settings_reads_its_place_label_and_message(tmp_path: Path) -> None:
    """L1.10: one line, the first problem in words, then the fixButtons pair; Checks lists
    them all. No file:line, no key, where a label names the field."""
    page = _m141_parts_page(tmp_path, ("ied_count: 40", "ied_count: lots"))
    (first,) = [p for p in page["problems"] if p["location"] == "network.ied_count"]
    page["problems"] = [first, *(p for p in page["problems"] if p is not first)]

    (html,) = _m141_settings(tmp_path, page, "#/settings")

    banner = _m141_banner(html)
    count = len(page["problems"])
    assert f"<b>{count} error{'s' if count > 1 else ''} in this substation's files.</b>" in banner
    assert "Parts · Field IEDs: " in banner
    named = 'aria-label="Go to the field: Field IEDs, Parts">Go to the field</button>'
    assert f'data-action="fix-first" {named}' in banner  # the name is polish-v07 C10 (M145)
    assert "<ul" not in banner
    for technical in ("substation.yaml:", "network.ied_count", 'class="mono small"'):
        assert technical not in banner, technical


def test_n11_22_a_mistyped_key_on_settings_keeps_its_key_its_file_and_its_line(
    tmp_path: Path,
) -> None:
    page = _m141_parts_page(tmp_path, ("+", "not_a_field: 1\n"))
    (problem,) = page["problems"]

    (html,) = _m141_settings(tmp_path, page, "#/settings")

    banner = _m141_banner(html)
    assert f"substation.yaml, line {problem['line']}: not_a_field: " in banner
    line = f"substation.yaml, line {problem['line']}"
    assert f'aria-label="Show the line: {line}">Show the line</button>' in banner


def test_the_register_rows_are_two_lines() -> None:
    """polish-v02 item 10."""
    proj = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert 'after: `<span class="cell-sub mono">${esc(d.key)}</span>`' not in proj
    assert "The issue date${assumed === 1 ? '' : 's'} of ${count(assumed, 'document')}" in proj
    assert "(u.startsWith(own) ? u.slice(own.length) : u)" in proj  # M150: by its name


def test_loose_material_wording_from_the_146_review() -> None:
    """polish-v02 item 12."""
    loose = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")
    assert "Quantity is a whole number, or 1 Lot." in loose
    assert "An item that needs power must be added to the library first." in loose
    assert "Add the part to the library to get them." not in loose


def test_the_project_path_stays_on_one_line() -> None:
    """polish-v02 item 16."""
    proj = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert '<span class="mono one-line" title="${esc(p.path)}">' in proj
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".page-head-main { min-width: 0; flex: 1 1 0; }" in css


def test_the_save_bar_meets_the_window_bottom() -> None:
    """Screen check of #206: no empty band under the bar at the end of a page."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    page_rule = ".page:has(> .savebar) { padding-bottom: 0; display: flex; flex-direction: column;"
    assert f"{page_rule} min-height: 100%; }}" in css
    assert ".page > .savebar { margin-top: auto; }" in css  # short pages too (#207)


def test_ids_in_a_sub_line_never_break_and_tab_panels_keep_their_offset() -> None:
    """#207 re-check nits: "ext-fw" broke at its hyphen; the device editor panel sat
    16px lower once the page became a flex column (margins no longer collapse)."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".table .cell-sub .mono { white-space: nowrap; }" in css
    libedit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert '<div role="tabpanel" aria-labelledby="tab-devEdit-${t}">' in libedit


def test_the_app_ships_none_of_the_prototypes_illustrative_data() -> None:
    """Audit 2026-10-30, finding 1: the installed app must never show the design prototype's
    example substation as if it were real. The data and the stub stay in docs/ui/prototype."""
    names = {p.name for p in UI_DIR.glob("*.js")}
    assert names.isdisjoint({"data.js", "engine-stub.js"})
    for path in TEXT_FILES:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\bDB\.", text), path.name
        assert not re.search(r"\bEngine\.", text), path.name
        assert "psa-devices 1.17.0" not in text, path.name


def test_without_its_bridge_the_app_says_so_instead_of_showing_example_pages() -> None:
    """The same finding: a missing bridge is reported as an error, never papered over."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "S.backend === 'no'" in ui
    assert "could not reach its engine" in ui
    app = (UI_DIR / "app.js").read_text(encoding="utf-8")
    assert "err.kind === 'no_backend'" in app


# -- G2: a failed load is never a dead end (components.md "Failure block") ----------------------

# A stand-in for the page's DOM, enough for ui.js: elements are found by id in the HTML #main
# holds, and each focus() is recorded by the element's id ("h1" for the page heading).
_FAKE_DOM = r"""
globalThis.window = globalThis;
const T = { docL: {}, winL: {}, focused: [], toasts: [], calls: [], copied: [], active: null,
  els: {} };
const fakeNode = (id) => ({ id, innerHTML: '', textContent: '', dataset: {}, style: {},
  inert: false, scrollTop: 0, tabIndex: 0, classList: { toggle() {}, add() {}, remove() {} },
  setAttribute(k, v) { this[k] = v; }, addEventListener() {}, remove() {},
  appendChild(c) {
    if (c.id) T.els[c.id] = c;
    if (this.id === 'toasts') T.toasts.push(c.innerHTML);
    return c;
  },
  querySelector: () => fakeNode(''), querySelectorAll: () => [], contains: (x) => !!(x && x.inMain),
  matches: () => false, getBoundingClientRect: () => ({ left: 0, right: 0 }),
  scrollIntoView() {}, focus() {} });
['bar', 'nav', 'status', 'main', 'overlay', 'toasts'].forEach((id) => {
  T.els[id] = fakeNode(id);
});
const focusable = (id) => ({ id, inMain: true, tabIndex: 0, scrollIntoView() {},
  focus() { T.focused.push(id); T.active = this; } });
const find = (sel) => {
  const html = T.els.main.innerHTML;
  if (sel === '#main h1') return html.includes('<h1') ? (T.h1 ||= focusable('h1')) : null;
  const m = /^#([\w-]+)$/.exec(sel);
  if (!m) return null;
  if (T.els[m[1]]) return T.els[m[1]];
  return html.includes(`id="${m[1]}"`) ? focusable(m[1]) : null;
};
globalThis.document = { addEventListener: (t, f) => (T.docL[t] ||= []).push(f),
  querySelector: find, querySelectorAll: () => [], getElementById: (id) => find('#' + id),
  get activeElement() { return T.active; }, body: fakeNode('body'),
  documentElement: fakeNode('html'), createElement: () => fakeNode(''), execCommand() {},
  title: '' };
globalThis.addEventListener = (t, f) => (T.winL[t] ||= []).push(f);
globalThis.location = { hash: '#/home', replace(h) { this.hash = h; } };
globalThis.history = { replaceState() {} };
globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { clipboard: {
  writeText: (t) => { T.copied.push(t); return Promise.resolve(); } } } });
"""

# Drives the page: each step records #main's HTML and what it focused, announced, toasted,
# called and copied.
_DRIVER = r"""
App.S.backend = 'yes';
App.S.project = { file: 'C:/p/project.yaml', real: true, name: 'Demo', path: 'C:/p', status: 'ok',
  statusText: '',
  substations: [{ id: 'gis01', name: 'GIS 01', file: 'gis01/substation.yaml', panels: 2 }] };
App.S.sub = 'gis01';
if (!App.SCREENS.home) App.SCREENS.home = () => '<div class="page"><h1>Home</h1></div>';
const snaps = [];
const tick = async () => {
  for (let i = 0; i < 10; i++) await new Promise((r) => setTimeout(r, 0));
};
const snap = (step) => snaps.push({ step, html: T.els.main.innerHTML, focus: T.focused.splice(0),
  live: (T.els['failure-live'] || {}).textContent || '', toasts: T.toasts.splice(0),
  calls: T.calls.splice(0), copied: T.copied.splice(0), hash: location.hash,
  nav: T.els.nav.innerHTML, status: T.els.status.innerHTML });
const visit = (hash) => { location.hash = hash; (T.winL.hashchange || []).forEach((f) => f()); };
const STEPS = {
  open: async () => { visit(ROUTE); snap('loading'); await tick(); snap('open'); },
  retry: async () => {
    App.ACTIONS['failure-retry'](); snap('retrying'); await tick(); snap('retried');
  },
  leave: async () => { visit('#/home'); await tick(); snap('left'); },
  copy: async () => { App.ACTIONS['failure-copy'](); await tick(); snap('copy'); },
  go: async () => { App.ACTIONS['failure-go'](); await tick(); snap('go'); },
  // plan G9: any endpoint, as a screen's save calls it; real time passing; the window losing and
  // getting back the focus
  call: async (name) => { await Bridge.call(name).catch(() => {}); await tick(); snap('call'); },
  wait: async (ms) => { await new Promise((r) => setTimeout(r, +ms)); await tick(); snap('wait'); },
  blur: async () => { (T.winL.blur || []).forEach((f) => f()); await tick(); snap('blur'); },
  focus: async () => { (T.winL.focus || []).forEach((f) => f()); await tick(); snap('focus'); },
  draft: async (n) => {  // n unsaved changes in a draft form on the page
    T.draft ||= App.draftForm({ prefix: 'g9-', screen: App.route().a, file: 'substation.yaml',
      label: 'Save', spec: (k) => [[k], 'text'], saved: () => '',
      check: () => Promise.resolve(null), write: () => Promise.resolve(null), done() {} });
    T.draft.reset(); for (let i = 0; i < +n; i++) T.draft.set('k' + i, 'v');
    App.renderStatus(); await tick(); snap('draft');
  },
};
(async () => {
  for (const s of STEP_LIST) { const [k, arg] = s.split(':'); await STEPS[k](arg); }
  // leave once the answer is written: a pipe takes 64 KB at a time on Linux
  process.stdout.write(JSON.stringify(snaps) + '\n', () => process.exit(0));
})();
"""


def _failed_load(
    tmp_path: Path,
    scripts: tuple[str, ...],
    route: str,
    replies: dict[str, list[dict[str, Any]]],
    steps: tuple[str, ...] = ("open",),
) -> dict[str, dict[str, Any]]:
    """Runs bridge.js, icons.js, ui.js and a page's `scripts` in node, with each endpoint
    answering the envelopes in `replies` in turn (the last one repeats; one with a `delay`
    answers that many ms later). Returns a snapshot per step, by name: `loading` and `open` for
    "open", `retrying` and `retried` for "retry"; "call:<endpoint>", "wait:<ms>", "blur" and
    "focus" snap as `call`, `wait`, `blur` and `focus`."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    sources = [(UI_DIR / n).read_text(encoding="utf-8") for n in ("bridge.js", "icons.js", "ui.js")]
    sources += [(UI_DIR / n).read_text(encoding="utf-8") for n in scripts]
    script = tmp_path / "failed-load.js"
    script.write_text(
        _FAKE_DOM
        + f"const REPLIES = {json.dumps(replies)};\n"
        + "globalThis.pywebview = { api: new Proxy({}, { get: (_, name) => () => {\n"
        + "  T.calls.push(name); const r = REPLIES[name] || [{ ok: true, data: null }];\n"
        + "  const e = r.length > 1 ? r.shift() : r[0];\n"
        + "  return e.delay ? new Promise((ok) => setTimeout(() => ok(e), e.delay))"
        + " : Promise.resolve(e); } }) };\n"
        + "\n".join(sources)
        + f"\nconst ROUTE = {json.dumps(route)}, STEP_LIST = {json.dumps(list(steps))};\n"
        + _DRIVER,
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    snaps: list[dict[str, Any]] = json.loads(run.stdout)
    named: dict[str, dict[str, Any]] = {}
    for s in snaps:
        named.setdefault(s["step"], s)  # the first visit's, for a step that repeats
        named[s["step"] + "-last"] = s
    return named


INTERNAL: dict[str, Any] = {
    "ok": False,
    "error": {"kind": "internal", "message": "KeyError: 'psa9'"},
}
IO_ERROR: dict[str, Any] = {
    "ok": False,
    "error": {
        "kind": "io",
        "message": "[Errno 13] Permission denied: 'C:/p/gis01/substation.yaml'",
    },
}
LOCATED: dict[str, Any] = {
    "ok": False,
    "error": {
        "kind": "project_invalid",
        "message": "substation.yaml:12 design_basis.dc_voltage_v: must be above 0",
        "problems": [
            {
                "level": "error",
                "file": "C:/p/gis01/substation.yaml",
                "line": 12,
                "location": "design_basis.dc_voltage_v",
                "message": "Design basis: the DC supply voltage is 0 V. Enter the battery voltage.",
            }
        ],
    },
}
CHECKS_PAGE: dict[str, Any] = {
    "ok": True,
    "data": {
        "problems": [],
        "engine": {"run": True, "items": [], "failed": False},
        "unused": [],
        "readiness": {
            "state": "ready",
            "counts": {"errors": 0, "failed": 0, "warnings": 0, "skipped": 0},
        },
    },
}
# plan G9: the shell reads the file stamps after a call and runs the checks itself
SHELL_CALLS = {"file_stamps", "run_checks"}


def _page_calls(calls: list[str], endpoint: str) -> list[str]:
    """The calls a page made: the shell's own background calls left out."""
    return [c for c in calls if c == endpoint or c not in SHELL_CALLS]


def _block(html: str) -> str:
    """The failure block's HTML, from its opening tag to the end of its actions."""
    start = html.index('<div class="failure"')
    return html[start : html.index("</div></div>", start) + len("</div></div>")]


def _shows_the_block(snaps: dict[str, dict[str, Any]], endpoint: str, title: str) -> str:
    """Plan G2: the page shows the block when its endpoint fails, and Retry calls it again."""
    assert 'class="failure"' not in snaps["loading"]["html"]  # Loading is the page's own line
    assert _page_calls(snaps["open"]["calls"], endpoint) == [endpoint]  # once (Build: plan G9)
    block = _block(snaps["open"]["html"])
    assert '<h2 class="failure-title" id="failure-title"><svg class="i ' in block
    assert f"<span>{title}</span></h2>" in block
    assert 'class="failure"' in snaps["retrying"]["html"]  # the block stays while it retries
    assert _page_calls(snaps["retried"]["calls"], endpoint) == [endpoint]
    return block


def test_g2_a_failed_load_shows_the_block_with_retry_first_and_no_technical_text(
    tmp_path: Path,
) -> None:
    """components.md "Failure block": the message is the fixed sentence for an internal
    error; the kind and the exception text never reach the screen, not even in a toast."""
    snaps = _failed_load(
        tmp_path, ("screens-substation.js",), "#/settings", {"parts_page": [INTERNAL]}
    )
    block = _block(snaps["open"]["html"])
    assert block.startswith('<div class="failure" id="failure" role="alert" tabindex="-1">')
    assert (
        "Something went wrong inside the app while reading the substation. Nothing was changed."
        " Try again, and if it happens again copy the details and send them to the person who"
        " supports this app."
    ) in block
    assert 'class="btn btn--primary" id="failure-retry" data-action="failure-retry"' in block
    assert '<a class="btn btn--secondary" href="#/checks">Open Checks</a>' in block
    assert 'class="btn btn--ghost" id="failure-copy" data-action="failure-copy"' in block
    assert block.index("failure-retry") < block.index("Open Checks") < block.index("Copy details")
    assert "failure-go" not in block
    for technical in ("KeyError", "psa9", "internal"):
        assert technical not in snaps["open"]["html"], technical
    assert snaps["open"]["toasts"] == []


def test_g2_a_file_that_cannot_be_read_says_so_without_its_name(tmp_path: Path) -> None:
    snaps = _failed_load(
        tmp_path, ("screens-substation.js",), "#/settings", {"parts_page": [IO_ERROR]}
    )
    block = _block(snaps["open"]["html"])
    assert (
        "A file could not be read while reading the substation. Nothing was changed."
        " Check that the project folder is still there, then try again."
    ) in block
    assert 'class="btn btn--primary" id="failure-retry"' in block
    for technical in ("Errno", "substation.yaml", "Permission denied"):
        assert technical not in snaps["open"]["html"], technical


def test_g2_a_failure_caused_by_an_input_leads_to_its_field_before_retry(tmp_path: Path) -> None:
    """C7: Retry cannot fix an input, so Go to the field is the primary action, found by
    whereToFix as on Checks. The message is the problem's, never its file or key."""
    snaps = _failed_load(
        tmp_path,
        ("screens-substation.js",),
        "#/settings",
        {"parts_page": [LOCATED]},
        ("open", "go"),
    )
    block = _block(snaps["open"]["html"])
    assert (
        '<button class="btn btn--primary" id="failure-go" data-action="failure-go"'
        ' aria-describedby="failure-msg">Go to the field</button>'
    ) in block
    assert 'class="btn btn--secondary" id="failure-retry"' in block
    assert block.index("failure-go") < block.index("failure-retry")
    assert (
        '<p class="failure-msg" id="failure-msg">Design basis: the DC supply voltage is 0 V.'
        " Enter the battery voltage.</p>"
    ) in block
    for technical in ("dc_voltage_v", "substation.yaml", "project_invalid", ":12"):
        assert technical not in snaps["open"]["html"], technical
    assert snaps["go"]["hash"] == "#/settings/basis"


def test_g2_copy_details_copies_the_technical_text_and_says_copied(tmp_path: Path) -> None:
    snaps = _failed_load(
        tmp_path,
        ("screens-substation.js",),
        "#/settings",
        {"parts_page": [LOCATED]},
        ("open", "copy"),
    )
    [details] = snaps["copy"]["copied"]
    assert details.startswith("Could not read the substation\n")
    assert "kind: project_invalid" in details
    assert "substation.yaml:12 design_basis.dc_voltage_v: must be above 0" in details
    assert "C:/p/gis01/substation.yaml:12 design_basis.dc_voltage_v: Design basis:" in details
    assert any("<span>Copied</span>" in t for t in snaps["copy"]["toasts"])


_M133_LOCATED: dict[str, Any] = {
    "ok": False,
    "error": {
        "kind": "project_invalid",
        "message": "The project cannot be read: project.yaml:3 libary: unknown key",
        "problems": [
            {
                "level": "error",
                "file": "C:/p/project.yaml",
                "line": 3,
                "location": "libary",
                "message": "This setting is not known. Check the spelling.",
                "label": None,
                "where": "project.yaml, line 3",
                "panel_name": None,
            },
            {
                "level": "error",
                "file": "C:/p/gis01/panels/psa1.yaml",
                "line": 55,
                "location": "options.main_mcb_override_a",
                "message": "The main MCB is set to 7 A, but the MCB set has only 6, 10 and 16 A.",
                "label": "Main MCB rating",
                "where": "PSA Cabinet - 001",
                "panel_name": "PSA Cabinet - 001",
            },
        ],
    },
}


def test_q140_the_failure_block_goes_to_the_first_located_problem_named_in_words(
    tmp_path: Path,
) -> None:
    """Plan Q140 (1), polish-v07 C10: the API now sends the located problems; Go to the
    field's accessible name says where; an unknown key is named as written, with its file."""
    snaps = _failed_load(
        tmp_path, ("screens-substation.js",), "#/settings", {"parts_page": [_M133_LOCATED]}
    )
    block = _block(snaps["open"]["html"])
    assert (
        '<button class="btn btn--primary" id="failure-go" data-action="failure-go"'
        ' aria-label="Open the project: project.yaml, line 3" aria-describedby="failure-msg">'
        "Open the project</button>"
    ) in block
    assert "libary: This setting is not known. Check the spelling." in block  # its key as written
    for technical in ("project_invalid", "C:/p"):
        assert technical not in snaps["open"]["html"], technical


def test_n11_16_copy_details_carries_the_exception_text_the_message_leaves_out(
    tmp_path: Path,
) -> None:
    internal = {
        "ok": False,
        "error": {
            "kind": "internal",
            "message": "Something went wrong.",
            "details": "KeyError: 'psa9'",
        },
    }
    snaps = _failed_load(
        tmp_path,
        ("screens-substation.js",),
        "#/settings",
        {"parts_page": [internal]},
        ("open", "copy"),
    )
    [details] = snaps["copy"]["copied"]
    assert "details: KeyError: 'psa9'" in details
    assert "psa9" not in snaps["open"]["html"]


def test_g2_the_block_takes_the_focus_when_the_page_was_just_opened(tmp_path: Path) -> None:
    snaps = _failed_load(
        tmp_path, ("screens-substation.js",), "#/settings", {"parts_page": [INTERNAL]}
    )
    assert snaps["open"]["focus"] == ["failure"]


def test_g2_retrying_keeps_the_block_and_failing_again_returns_the_focus_to_retry(
    tmp_path: Path,
) -> None:
    """The states Retrying and Failed again: the button is busy, the block stays, and a polite
    live region says what happened. The block never counts attempts."""
    snaps = _failed_load(
        tmp_path,
        ("screens-substation.js",),
        "#/settings",
        {"parts_page": [INTERNAL, IO_ERROR]},
        ("open", "retry"),
    )
    busy = _block(snaps["retrying"]["html"])
    assert (
        '<button class="btn btn--primary" id="failure-retry" data-action="failure-retry"'
        ' aria-busy="true" aria-disabled="true"><span class="spinner"></span>Trying again…</button>'
    ) in busy
    assert "Something went wrong inside the app" in busy  # the message stays while it retries
    assert 'role="alert"' not in busy  # each redraw inserts the block again; it is announced once
    # the redraw first gives the focus back where it was (G5), then the block moves it to Retry
    assert snaps["retrying"]["focus"][-1] == "failure-retry"
    assert snaps["retrying"]["live"] == "Trying again."
    again = _block(snaps["retried"]["html"])
    assert "A file could not be read while reading the substation." in again
    assert 'aria-busy="true"' not in again
    assert snaps["retried"]["focus"][-1] == "failure-retry"
    assert snaps["retried"]["live"] == "Still could not read the substation."
    assert snaps["retried"]["toasts"] == []


def test_g2_once_recovered_the_page_replaces_the_block_and_focus_goes_to_its_heading(
    tmp_path: Path,
) -> None:
    snaps = _failed_load(
        tmp_path,
        ("screens-verify.js",),
        "#/checks",
        {"run_checks": [INTERNAL, CHECKS_PAGE]},
        ("open", "retry"),
    )
    assert 'class="failure"' not in snaps["retried"]["html"]
    assert "<h1>Checks</h1>" in snaps["retried"]["html"]
    assert snaps["retried"]["focus"] == ["h1"]
    assert all("Checks finished" not in t for t in snaps["retried"]["toasts"])


def test_g2_leaving_the_page_and_coming_back_loads_again(tmp_path: Path) -> None:
    """The block is never remembered across visits: coming back shows Loading, then asks."""
    snaps = _failed_load(
        tmp_path,
        ("screens-substation.js",),
        "#/settings",
        {"parts_page": [INTERNAL, IO_ERROR]},
        ("open", "leave", "open"),
    )
    back = snaps["loading-last"]
    assert _page_calls(snaps["open-last"]["calls"], "parts_page") == ["parts_page"]
    assert 'class="failure"' not in back["html"]
    assert "A file could not be read" in _block(snaps["open-last"]["html"])


# -- G9: readiness on the rail and the status bar (docs/ui/states.md 4, 5.2, 5.3) ---------------


def _g9_checks(state: str, delay: int = 0, **counts: int) -> dict[str, Any]:
    """A run_checks reply whose engine readiness is `state` with `counts`."""
    zero = {"errors": 0, "failed": 0, "warnings": 0, "skipped": 0}
    data = {**CHECKS_PAGE["data"], "readiness": {"state": state, "counts": {**zero, **counts}}}
    return {"ok": True, "data": data, **({"delay": delay} if delay else {})}


def _g9_icon(name: str) -> str:
    """The drawing of icon `name`, to tell which icon a tail carries."""
    icons = (UI_DIR / "icons.js").read_text(encoding="utf-8")
    found = re.search(rf"^  {name}: '([^']*)'", icons, re.M)
    assert found, name
    return found.group(1)


def _g9_tail(nav: str, href: str) -> dict[str, str]:
    """A rail item's tail: its words, class, tooltip, the item's accessible name and HTML."""
    item = re.search(rf'<a href="{href}"([^>]*)>(.*?)</a>', nav, re.S)
    assert item, href
    name = re.search(r'aria-label="([^"]*)"', item.group(1))
    tail = re.search(r'<span class="tail([^"]*)"(?: title="([^"]*)")?>(.*)</span>$', item.group(2))
    if tail is None:
        return {"text": "", "cls": "", "tip": "", "name": "", "html": ""}
    return {
        "text": re.sub(r"<[^>]+>", "", tail.group(3)),
        "cls": tail.group(1).strip(),
        "tip": tail.group(2) or "",
        "name": name.group(1) if name else "",
        "html": tail.group(3),
    }


def _g9_status(status: str) -> dict[str, str]:
    """The status bar's Checks button: its words, accessible name, tooltip and HTML."""
    link = re.search(r'<a class="status-checks" href="#/checks"([^>]*)>(.*?)</a>', status, re.S)
    if link is None:
        return {"text": "", "name": "", "tip": "", "html": ""}
    name = re.search(r'aria-label="([^"]*)"', link.group(1))
    tip = re.search(r'title="([^"]*)"', link.group(1))
    return {
        "text": re.sub(r"<[^>]+>", "", link.group(2)),
        "name": name.group(1) if name else "",
        "tip": tip.group(1) if tip else "",
        "html": link.group(2),
    }


def _g9_shell(tmp_path: Path, replies: dict[str, Any], steps: tuple[str, ...]) -> Any:
    """Opens the substation on Home (no Checks page loaded) and runs `steps`."""
    return _failed_load(tmp_path, (), "#/home", replies, ("open", *steps))


STAMPS_1 = {"ok": True, "data": {"gis01/substation.yaml": 1}}
STAMPS_2 = {"ok": True, "data": {"gis01/substation.yaml": 2}}


def test_g9_before_the_first_run_the_rail_and_status_bar_say_not_checked(tmp_path: Path) -> None:
    """States.md 4: the checks run once the substation opens. Not checked until they answer,
    Checking… once the run lasts 300 ms, then the engine's word."""
    snaps = _g9_shell(
        tmp_path,
        {"run_checks": [_g9_checks("ready", delay=1000)]},
        ("wait:400", "wait:900"),
    )
    first, slow, done = snaps["loading"], snaps["wait"], snaps["wait-last"]
    assert "run_checks" in snaps["open"]["calls"]  # at once, without opening Checks
    assert _g9_tail(snaps["open"]["nav"], "#/build")["text"] == "Not checked"  # not answered yet
    assert _g9_tail(first["nav"], "#/checks")["text"] == "Not checked"
    assert _g9_icon("help") in _g9_tail(first["nav"], "#/checks")["html"]
    assert _g9_tail(first["nav"], "#/build")["text"] == "Not checked"
    assert _g9_status(first["status"])["text"] == "Not checked"
    assert _g9_status(first["status"])["name"] == "Checks: Not checked. Open Checks."
    assert _g9_tail(slow["nav"], "#/checks")["text"] == "Checking…"
    assert _g9_tail(slow["nav"], "#/build")["text"] == "Checking…"
    assert '<span class="spinner"' in _g9_tail(slow["nav"], "#/build")["html"]
    assert _g9_status(slow["status"])["text"] == "Checking…"
    assert '<span class="spinner"' in _g9_status(slow["status"])["html"]
    assert _g9_tail(done["nav"], "#/checks")["text"] == "Passed"
    assert _g9_tail(done["nav"], "#/build") | {"html": ""} == {
        "text": "Ready",
        "cls": "ok tail--wrap",
        "tip": "Ready",
        "name": "Build: Ready",
        "html": "",
    }
    assert _g9_status(done["status"])["text"] == "Ready"
    assert done["html"] == '<div class="page"><h1>Home</h1></div>'  # the page is not redrawn


@pytest.mark.parametrize(
    "endpoint",
    [
        "set_equipment_part",  # Parts
        "set_substation_field",  # Settings, Spares, the Build switches
        "set_project_field",  # Project
        "set_layout_overrides",  # Panels
        "set_panel_field",  # the panel editor
        "set_loose_item",  # Loose material
    ],
)
def test_g9_a_save_on_any_screen_updates_the_rail_and_status_bar_without_opening_checks(
    tmp_path: Path, endpoint: str
) -> None:
    """Decision D1 (a): a save is a call after which the files changed; the shell then runs the
    checks again. Only the rail and the status bar change (conflict C8)."""
    snaps = _g9_shell(
        tmp_path,
        {
            "file_stamps": [STAMPS_1, STAMPS_2],
            "run_checks": [
                _g9_checks("ready"),
                _g9_checks("blocked", errors=2, failed=3, warnings=4),
            ],
        },
        (f"call:{endpoint}",),
    )
    assert _g9_tail(snaps["open"]["nav"], "#/build")["text"] == "Ready"
    saved = snaps["call"]
    assert "run_checks" in saved["calls"]
    build, checks = _g9_tail(saved["nav"], "#/build"), _g9_tail(saved["nav"], "#/checks")
    assert (build["text"], build["cls"]) == ("Blocked", "bad tail--wrap")
    assert build["name"] == "Build: Blocked, 2 errors, 3 failed, 4 warnings"
    assert (checks["text"], checks["cls"]) == ("2 errors", "bad")
    assert (
        checks["tip"] == checks["name"].removeprefix("Checks: ") == "2 errors, 3 failed, 4 warnings"
    )
    assert _g9_icon("error") in checks["html"]
    status = _g9_status(saved["status"])
    assert status["text"] == "2 errors · 3 failed · 4 warnings"
    assert status["name"] == "Checks: 2 errors, 3 failed, 4 warnings. Open Checks."
    assert _g9_icon("error") in status["html"]
    assert saved["html"] == '<div class="page"><h1>Home</h1></div>'


def test_g9_a_call_that_writes_nothing_leaves_the_readiness(tmp_path: Path) -> None:
    """A field check (an unsaved draft) changes no file, so the checks do not run again."""
    snaps = _g9_shell(
        tmp_path,
        {"file_stamps": [STAMPS_1], "run_checks": [_g9_checks("ready"), _g9_checks("blocked")]},
        ("call:check_substation_field",),
    )
    assert snaps["call"]["calls"] == ["check_substation_field", "file_stamps"]
    assert _g9_tail(snaps["call"]["nav"], "#/build")["text"] == "Ready"


def test_g9_an_unsaved_draft_says_the_checks_ran_on_the_saved_files(tmp_path: Path) -> None:
    snaps = _g9_shell(
        tmp_path, {"run_checks": [_g9_checks("ready", warnings=2)]}, ("draft:2", "draft:1")
    )
    two, one = snaps["draft"], snaps["draft-last"]
    assert _g9_status(two["status"])["text"] == "Ready · 2 warnings"
    assert _g9_status(two["status"])["tip"] == (
        "These checks ran on the saved files. 2 changes are not saved."
    )
    assert _g9_status(one["status"])["tip"] == (
        "These checks ran on the saved files. 1 change is not saved."
    )
    assert "run_checks" not in two["calls"]
    assert _g9_status(snaps["open"]["status"])["tip"] == ""


def test_g9_a_failed_run_reads_checks_could_not_run_and_drops_the_old_counts(
    tmp_path: Path,
) -> None:
    snaps = _g9_shell(
        tmp_path,
        {
            "file_stamps": [STAMPS_1, STAMPS_2],
            "run_checks": [_g9_checks("do_not_issue", failed=3), INTERNAL],
        },
        ("call:set_substation_field",),
    )
    assert _g9_tail(snaps["open"]["nav"], "#/checks")["text"] == "3 failed"
    failed = snaps["call"]
    build, checks = _g9_tail(failed["nav"], "#/build"), _g9_tail(failed["nav"], "#/checks")
    assert (build["text"], build["cls"]) == ("Checks could not run", "bad tail--wrap")
    assert (checks["text"], checks["cls"]) == ("Could not run", "bad")
    assert _g9_status(failed["status"])["text"] == "Checks could not run"
    assert "3 failed" not in failed["nav"] + failed["status"]
    assert "KeyError" not in failed["nav"] + failed["status"] + "".join(failed["toasts"])


def test_g9_a_change_on_disk_reads_not_checked_until_the_checks_ran_again(tmp_path: Path) -> None:
    """States.md 4: the files changed behind the app; Not checked, with its tooltip, until
    the run that follows has answered."""
    snaps = _g9_shell(
        tmp_path,
        {
            "file_stamps": [STAMPS_1, STAMPS_1, STAMPS_2],
            "run_checks": [_g9_checks("ready"), _g9_checks("blocked", delay=1000, errors=1)],
        },
        ("blur", "focus", "wait:1200"),
    )
    moved = _g9_tail(snaps["focus"]["nav"], "#/build")
    assert moved["text"] == "Not checked"
    assert moved["tip"] == "The files changed. The checks run again."
    assert moved["name"] == "Build: Not checked. The files changed. The checks run again."
    assert _g9_status(snaps["focus"]["status"])["tip"] == "The files changed. The checks run again."
    assert _g9_tail(snaps["wait"]["nav"], "#/build")["text"] == "Blocked"
    assert _g9_tail(snaps["wait"]["nav"], "#/build")["tip"] == "Blocked, 1 error"


def test_g9_a_skipped_check_reads_partly_checked_never_ready(tmp_path: Path) -> None:
    """Plan G13 adds `skipped`; the shell shows the engine's word and the count."""
    snaps = _g9_shell(tmp_path, {"run_checks": [_g9_checks("partly_checked", skipped=5)]}, ())
    nav = snaps["open"]["nav"]
    assert _g9_tail(nav, "#/build")["text"] == "Partly checked"
    assert _g9_icon("info") in _g9_tail(nav, "#/build")["html"]
    assert _g9_tail(nav, "#/checks")["text"] == "5 skipped"
    assert _g9_status(snaps["open"]["status"])["text"] == "5 skipped"
    assert "Ready" not in nav + snaps["open"]["status"]


def test_g9_no_substation_no_checks_button() -> None:
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    status = ui[ui.index("  function renderStatus() {") : ui.index("  /* No bridge:")]
    assert "ns ? `${saveState()}" in status
    assert status.count("checksButton()") == 1  # only on the substation's line


def test_g9_the_rail_never_says_clear_or_failed() -> None:
    """States.md 3: the rail's old words are gone; "Ready" only as section 4 defines it."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "Clear`" not in ui
    assert "}Failed`" not in ui
    assert "S.verify" not in ui
    for name in ("screens-verify.js",):
        assert "S.verify" not in (UI_DIR / name).read_text(encoding="utf-8"), name


def test_g9_the_status_bar_button_uses_tokens_and_no_small_text() -> None:
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    rule = next(line for line in css.splitlines() if line.startswith(".status .status-checks {"))
    assert "min-height: 24px;" in rule
    assert "font-size: 12px;" in rule
    assert "white-space: nowrap;" in rule
    assert "#" not in rule  # colours are tokens
    assert ".nav .tail.tail--wrap { white-space: normal;" in css
    # the rail item line this item changed keeps no inline style (gap closure rule 5)
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    item = ui[ui.index("  function navItem(") : ui.index("  function renderNav()")]
    assert 'style="' not in item
    assert '.nav a[aria-disabled="true"] { opacity: .45; pointer-events: none; }' in css


def test_g2_the_offline_engine_page_keeps_its_own_page() -> None:
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    offline = ui[ui.index("  const noBackend = ") : ui.index("  function renderMain()")]
    assert "could not reach its engine" in offline
    assert "failure" not in offline


def test_g2_the_block_is_styled_with_the_danger_tokens_and_no_small_text() -> None:
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    rules = "\n".join(line for line in css.splitlines() if line.startswith(".failure"))
    assert (
        ".failure { max-width: 640px; display: flex; flex-direction: column;"
        " gap: var(--space-3); padding: var(--space-4); background: var(--color-danger-soft);"
        " border: 1px solid var(--color-danger); border-radius: var(--radius-sm); }"
    ) in rules
    assert ".failure-title > svg { color: var(--color-danger-text); }" in rules
    assert "font-size: var(--type-heading-size)" in rules  # 15 px
    assert ".failure-msg { max-width: 70ch; }" in rules
    assert not re.search(r"font-size:\s*(?:[0-9]|1[01])(?:\.\d+)?px", rules)
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    block = ui[ui.index("  function failure(o) {") : ui.index("  function settleFailure()")]
    assert "style=" not in block


def test_the_deprecated_minimum_branch_mcb_is_shown_read_only_with_why() -> None:
    """Audit 2026-10-30, finding 3: ADR 0019 point 4 deprecates ``min_branch_mcb_a``; it no
    longer sets a rating, so the editor must not invite an engineer to type one."""
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    row = re.search(r"\['min_branch_mcb_a', '([^']*)', '(\w+)', '([^']*)'", edit)
    assert row
    assert row.group(2) == "fixed"
    assert "no longer" in row.group(3)
    assert "rated power and the inrush current" in row.group(3)


def test_n11_17_the_library_says_why_the_minimum_branch_mcb_is_deprecated_without_an_adr() -> None:
    """Polish row N11.17: the sentence stands without the ADR number."""
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    row = re.search(r"\['min_branch_mcb_a', '([^']*)', '(\w+)', '([^']*)'", edit)
    assert row
    assert row.group(3).endswith("sized from the rated power and the inrush current.")
    library = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    assert "(the library's ${esc(d.mcb)} is deprecated)" in library
    assert "ADR 0019" not in edit + library


def test_c15_the_health_tab_says_the_library_check_could_not_run() -> None:
    """Polish row C15, in the words of states.md section 3: *Checks could not run*."""
    library = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    assert "<b>The library check could not run.</b> ${esc(HEALTH.failed)}" in library
    assert "could not be checked" not in library


def test_l1_24_the_library_screens_have_no_inline_style() -> None:
    """polish-v07 L1.24 (M149): the 114 style attributes of the three Library screens are
    classes of their own section, each of them styled."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    section = css[css.index("its CSV import (polish-v07 L1.24)") :]
    for name in ("screens-library.js", "screens-libedit.js", "screens-libcsv.js"):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        assert "style=" not in js, name
        used = {
            cls
            for attr in re.findall(r'class="([^"]*)"', js)
            for cls in re.findall(r"\blib-[a-z0-9-]+", attr)  # also inside a template's quotes
        }
        assert used, name
        for cls in used:
            assert re.search(rf"\.{re.escape(cls)}\b[^-]", section), (name, cls)


def test_n13_add_a_device_says_the_new_part_is_a_draft() -> None:
    """Plan N13: a part added in the Library starts as a draft, and the toast says so."""
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert (
        "toast(`${id} added to pending changes as a draft. It joins the library when you apply"
        " them.`, 'plus')" in edit
    )


def test_the_panels_board_drags_with_pointer_events_not_html5_drag_and_drop() -> None:
    """M19: HTML5 drag-and-drop does not reach the board in the installed app (WebView2), so the
    board drags with pointer events and pointer capture, and a cancel or lost capture ends it.
    M24 moved the pointer handling into drag.js, shared with Device preview."""
    js = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    js += (UI_DIR / "drag.js").read_text(encoding="utf-8")
    for html5 in ("draggable", "dragstart", "dragover", "dataTransfer"):
        assert html5 not in js, html5
    for event in ("pointerdown", "pointermove", "pointerup", "pointercancel", "lostpointercapture"):
        assert f"'{event}'" in js, event
    assert "setPointerCapture" in js
    assert "elementFromPoint" in js
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert re.search(r"\.eu\.is-movable \{[^}]*touch-action: none", css)  # one rack (N9)
    assert re.search(r"body\.is-dragging-dev[^{]*\{[^}]*user-select: none", css)


def test_a_hand_written_board_offers_to_lay_out_panels_after_a_confirm_that_names_the_copies() -> (
    None
):
    """M19: the read-only board's banner has "Lay out panels from the equipment", which asks
    first and says where the hand-written files are copied; editing.md describes it."""
    js = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    assert "Lay out panels from the equipment" in js
    assert "Bridge.call('generate_panels'" in js
    assert "panels/hand-written-" in js
    assert 'data-action="pv-generate-go"' in js
    editing = (DESIGN / "editing.md").read_text(encoding="utf-8")
    assert "Lay out panels from the equipment" in editing


# -- Parts (plan M23; docs/ui/screens.md "Parts") ---------------------------------------------

PARTS = UI_DIR / "screens-parts.js"
PICKER = UI_DIR / "picker.js"  # plan Q184: the one part picker, in screens-parts.js until M183


def test_parts_replaces_network_and_network_redirects() -> None:
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "navItem('#/parts', 'parts', 'Parts'" in ui
    assert "'#/network'" not in ui
    assert "if (a === 'network') { location.replace('#/parts'); return; }" in ui
    assert "SCREENS.network" not in (UI_DIR / "screens-substation.js").read_text("utf-8")
    assert "SCREENS.parts = " in PARTS.read_text(encoding="utf-8")


def test_parts_offers_no_override_controls_on_a_sized_row_without_a_part() -> None:
    js = PARTS.read_text(encoding="utf-8")
    strip = js[js.index("function strip(r)") :]
    assert strip.index("if (!r.part_id) return") < strip.index('data-action="pp-edit"')
    assert "'Pick the switch to change its data.'" in strip


def test_generate_preview_is_disabled_while_parts_has_changes() -> None:
    js = PARTS.read_text(encoding="utf-8")
    assert (
        'PF.dirty() ? `<button class="btn btn--secondary" disabled title="Save your changes first."'
        in js
    )
    assert "href=\"#/device-preview\">${icon('elevation')}Show panel layout</a>" in js


def test_an_empty_category_shows_a_line_not_an_empty_dropdown() -> None:
    """Decision 5 of the M23 plan: the library has no KVM or console parts yet."""
    js = PARTS.read_text(encoding="utf-8")
    assert "The library has no ${esc(label)} parts yet." in js
    assert "if (!opts.length && !r.part_id) return emptyLine(" in js
    assert "${n ? '' : `disabled title=\"The library has no ${esc(c.label)} parts yet.\"`}" in js


def test_time_accessories_on_parts_write_loose_material_items() -> None:
    """Decision 2 of the M23 plan."""
    js = PARTS.read_text(encoding="utf-8")
    for name in ("add_loose_item", "remove_loose_item", "set_loose_item"):
        assert f"Bridge.call('{name}'" in js
    assert "To add accessories, set the loose material's host panel first." in js


def _parts_accessories_html(row: dict[str, Any], page: dict[str, Any], tmp_path: Path) -> str:
    """Draws a Parts row's accessory lines in node: `accessories(p, r)` of screens-parts.js."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = PARTS.read_text(encoding="utf-8")
    names = js[js.index("  const TIER = ") : js.index("  /* Every part field on Parts is the one")]
    draw = js[js.index("  const accName = ") : js.index("  /* M59: purpose")]
    # plan N19: the accessory to add is the one part picker's field (picker.js, plan Q184), its
    # list Parts' own
    picker = PICKER.read_text(encoding="utf-8")
    lists = js[js.index("  /* A Parts list for a field") : js.index("  /* ---------- a new")]
    script = tmp_path / "parts-accessories.js"
    script.write_text(
        'const icon = (n) => `<i data-icon="${n}"></i>`, PF = { dirty: () => false };\n'
        "const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')"
        ".replace(/\"/g, '&quot;');\n"
        "const document = { addEventListener: () => {} };\n"
        "const window = { addEventListener: () => {} };\n"
        "const ACTIONS = {}, App = { esc, ACTIONS, S: {} }, UI = { acc: '' };\n"
        f"{names}\n{picker}\n{lists}\n{draw}\n"
        f"console.log(JSON.stringify(accessories({json.dumps(page)}, {json.dumps(row)})));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)  # type: ignore[no-any-return]


def test_time_accessories_on_parts_are_named_by_make_and_model_and_the_id_is_the_value(
    tmp_path: Path,
) -> None:
    """polish-v07 N11.34: "Comes with", "Accessory", the add list and Remove name the part."""
    named = {
        "ACC-1": {"part_id": "ACC-1", "make": "Acme", "model": "Antenna 5"},
        "ACC-2": {"part_id": "ACC-2", "make": "Acme", "model": "Cable 25 m"},
    }
    clock = {"part_id": "CLK-1", "make": "Acme", "model": "Clock 9"}
    row = {
        "part_id": "CLK-1",
        "category": "gps_clock",
        "accessories": {
            "library": [{"part_id": "ACC-1", "qty": 1}],
            "added": [{"index": 0, "part_id": "ACC-2", "item": {"part_id": "ACC-2", "qty": 2}}],
            "parts": ["ACC-1", "ACC-2"],
            "host_panel": "ws",
            "names": named,
        },
    }
    page = {"parts": {"options": {"gps_clock": [clock]}}}

    html = _parts_accessories_html(row, page, tmp_path)

    assert "Comes with Acme Clock 9: Acme Antenna 5 \u00d7 1." in html
    assert "Accessory Acme Cable 25 m" in html
    assert 'aria-label="Quantity of Acme Cable 25 m"' in html
    assert 'aria-label="Remove Acme Cable 25 m"' in html
    # plan N19: the part field holds the first accessory, named by make and model
    assert 'id="pp-acc-part" value="ACC-1"' in html
    assert 'aria-label="Accessory to add: Acme Antenna 5"' in html
    assert re.findall(r"ACC-\d", html) == ["ACC-1"]  # the field's value only
    js = PARTS.read_text(encoding="utf-8")
    assert "toast(`Added ${accName(gps.accessories, part)} to loose material`, 'check')" in js
    assert "toast(`Removed ${accName(gps.accessories, item.part_id)}`, 'trash'," in js


def test_a_parts_row_is_titled_by_its_label_without_its_row_id() -> None:
    """polish-v07 N11.32: the API numbers rows that share a label (test_app_parts_api)."""
    js = PARTS.read_text(encoding="utf-8")
    row = js[
        js.index("  function partRow(p, r, last) {") : js.index("  /* A Parts list for a field")
    ]
    assert "r.id" not in row
    assert "<span class=\"sr-only\">changed, </span>' : ''}${esc(r.label)}</span>" in row


def test_a_part_change_and_a_proposal_name_the_part_by_make_and_model() -> None:
    """polish-v07 N11.33 and N11.35: the toasts, the propose dialog and Add a device."""
    js = PARTS.read_text(encoding="utf-8")
    assert (
        "cleared = `Changed to ${rowPart(sub().page(), { ...rowAt(path[1]), part_id: value })}."
        in js
    )
    assert "title: `Propose ${esc(name)}'s value for the library`" in js
    assert "`Every project on the library uses ${esc(name)}; once the library change" in js
    assert "toast(`Proposed for ${rowPart(sub().page(), r)}, pending in the library`" in js
    assert (
        "toast(`Added ${nameOf(c.choices.find((o) => o.part_id === part) || { part_id: part })}."
        in js
    )
    for raw in ("Changed to ${value}", "Proposed for ${r.part_id}", "toast(`Added ${row.id}`"):
        assert raw not in js


def test_parts_placeholders_say_automatic_e_g_and_length_in_m() -> None:
    """polish-v07 N17.4: a placeholder is an example or a hint; "Required" is help text."""
    js = PARTS.read_text(encoding="utf-8")
    assert "(r) => (r.tags.length ? `Automatic: ${r.tags.join(', ')}` : 'Automatic')" in js
    assert "cell(i, 'ports', { placeholder: 'e.g. 1x100M MM' })" in js
    assert "placeholder: f === 'cable_length_m' ? 'Length in m' : ''" in js
    assert "placeholder: unset ? 'Required' : ''" not in js
    assert "'Required. Never listed in the BOM. Only used to size the L1 switches." in js


def test_ied_and_external_link_rows_are_removed_with_the_muted_row_delete_button() -> None:
    """polish-v07 L1.2: style A of the row delete, as Loose material and Documents have."""
    js = PARTS.read_text(encoding="utf-8")
    for action, name in (
        ("pp-ied-rm", "${esc(r.bay)} ${esc(r.name)}"),
        ("pp-xl-rm", "${esc(r.name)}"),
    ):
        assert (
            f'<button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="{action}"'
            f' data-i="${{i}}" aria-label="Remove {name}"'
        ) in js


def test_the_parts_screen_has_no_inline_style() -> None:
    """polish-v07 L1.29: its 21 inline styles are classes at the end of the Parts styles."""
    js = PARTS.read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    parts_css = css[
        css.index("/* ---------- Parts (M22") : css.index("/* ---------- Device preview")
    ]
    assert 'style="' not in js
    for rule in (
        ".prow-menu { right: 0; top: 34px; }",
        ".prow-add-menu { left: 0; top: 34px; }",
        ".pp-lede { margin: var(--space-1) 0 var(--space-3); }",
        ".pp-spaced { margin-top: var(--space-3); }",
        ".stack.pp-sections { gap: var(--space-6); }",
    ):
        assert rule in parts_css, rule


def test_network_rows_have_a_cable_manager_switch_written_through_its_endpoint() -> None:
    """Ali's change to the M22 design (2026-10-31); components.md "Part row"."""
    js = PARTS.read_text(encoding="utf-8")
    assert "Bridge.call('set_cable_manager'" in js
    assert '<label class="switch prow-cm"' in js
    assert "${r.cable_manager ? " in js  # network rows only


# -- Panel layout (plan M24; docs/ui/screens.md "Panel layout") -------------------------------


def test_board_and_preview_load_the_shared_drag_helper() -> None:
    index = (UI_DIR / "index.html").read_text(encoding="utf-8")
    assert index.index('src="drag.js"') < index.index('src="screens-panels.js"')
    drag = (UI_DIR / "drag.js").read_text(encoding="utf-8")
    for needle in ("setPointerCapture", "lostpointercapture", "pointercancel", "< 4)", "'Escape'"):
        assert needle in drag
    panels = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    assert "App.pointerDrag({ handle: '.board .eu.is-movable[data-uid]'" in panels
    assert "setPointerCapture" not in panels


DEVICE_PREVIEW = UI_DIR / "screens-device-preview.js"


def test_device_preview_draws_only_what_the_engine_gives() -> None:
    """No U, waist or MCB arithmetic in the screen beyond a unit's top U to pixels."""
    js = DEVICE_PREVIEW.read_text(encoding="utf-8")
    assert "Bridge.call('device_preview'" in js
    assert "44.45" not in js  # the waist U comes from the engine (waist_u)
    assert "d.waist_u" in js
    assert "rating_a" in js  # MCBs as the engine sized them
    assert "at_minimum" in js
    assert "Bridge.call('check_layout'" in js
    assert "App.pointerDrag({" in js
    # the writes are the rack's, shared with the board (plan N9): a pin is written at its U
    assert "App.rack.pin(SC, " in js
    rack = (UI_DIR / "drag.js").read_text(encoding="utf-8")
    assert "Bridge.call('pin_layout'" in rack
    assert "Bridge.call('set_layout_overrides'" in rack
    assert "Bridge.call('rack_steps'" in rack


def test_device_preview_rail_item_follows_parts() -> None:
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    parts = ui.index("navItem('#/parts'")
    preview = ui.index("navItem('#/device-preview', 'elevation', 'Panel layout'")
    assert parts < preview < ui.index("navItem('#/panels'")
    assert "off || noParts()" in ui
    index = (UI_DIR / "index.html").read_text(encoding="utf-8")
    assert index.index('src="drag.js"') < index.index('src="screens-device-preview.js"')


def test_n10_parts_rows_have_no_20_row_strip_every_row_is_a_summary() -> None:
    """components.md "Part row", state 20 or more rows: no special case since plan N10."""
    js = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    assert "rows.length >= 20" not in js
    assert "pp-expand" not in js
    assert "UI.expanded" not in js
    assert "plural(ov, 'override')" in js  # "1 U · 15 W · 125 V DC · 2 overrides"


def test_n19_every_part_field_on_parts_is_the_one_part_picker() -> None:
    """components.md "Part picker"; Q153 (4) (a): a short list uses the picker too, and the
    list scrolls with no cut-off (plan M168)."""
    js = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    picker = PICKER.read_text(encoding="utf-8")
    assert "opts.length > 12" not in js
    assert "found.slice(0, 8)" not in js + picker  # the 8-match cap goes: the list scrolls
    assert 'role="combobox"' in picker
    assert 'role="listbox"' in picker
    assert '<select class="select prow-part' not in js
    assert "No device matches." not in js + picker
    assert "Check the spelling, or search by make, model, ordering code or a figure" in picker
    # the pick goes through the same change handlers as the select it replaced
    assert "b.dispatchEvent(new Event('change', { bubbles: true }))" in picker


def test_device_preview_shows_the_ac_branch_mcb_like_any_other() -> None:
    """ADR 0025: AC units have their own branch MCB, so no AC-only dash."""
    js = (UI_DIR / "screens-device-preview.js").read_text(encoding="utf-8")
    assert "AC devices have no branch MCB" not in js


def _layout_page(generated: bool, issues: list[dict[str, object]]) -> dict[str, object]:
    """A device_preview reply with two empty panels, as the bridge returns it."""
    panel: dict[str, object] = {
        "used_u": 20,
        "overflow_u": 0,
        "base_frame_mm": None,
        "units": [],
        "blocks": [],
    }
    return {
        "problems": [],
        "reason": None,
        "generated": generated,
        "panel_files": 2,
        "overrides": [],
        "removed": [],
        "waist_u": 15,
        "waist_height_mm": 1000,
        "rack_start_mm": 100,
        "capacity_u": 32,
        "enclosure_u": 42,
        "panels": [
            panel | {"panel_id": "psa1", "name": "PSA Cabinet - 001", "number": 1, "side": "a"},
            panel | {"panel_id": "psa2", "name": "PSA Cabinet - 002", "number": 2, "side": "b"},
        ],
        "issues": issues,
    }


def _layout_screen(page: dict[str, object], tmp_path: Path, steps: str = "") -> str:
    """Draws the Panel layout screen in node for one device_preview reply; ``steps`` is
    JavaScript run once the reply is in, before the screen is drawn."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = tmp_path / "layout.js"
    script.write_text(
        "const document = { addEventListener: () => {} }, SCREENS = {}, ACTIONS = {};\n"
        'const icon = (n) => `<svg data-icon="${n}"></svg>`;\n'
        "const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')"
        ".replace(/\"/g, '&quot;');\n"
        "const S = { backend: 'yes', project: { file: 'p.yaml', real: true }, sub: 'gis01' };\n"
        "const App = { esc, S, ACTIONS, SCREENS, toast: () => {}, go: () => {},\n"
        "  $: () => null, $$: () => [], onDiskChange: () => {}, pointerDrag: () => {},\n"
        "  fixButtons: () => '', render: () => {}, network: { reload: () => {} },\n"
        "  route: () => ({ a: 'device-preview' }),\n"
        "  banner: (k, html, act) =>\n"
        "    `<div class=\"banner banner--${k}\">${html}${act || ''}</div>`,\n"
        "  pageHead: (t, lede, act) => `<h1>${t}</h1><p>${lede}</p>${act || ''}` };\n"
        f"const Bridge = {{ call: () => Promise.resolve({json.dumps(page)}) }};\n"
        f"{(UI_DIR / 'drag.js').read_text(encoding='utf-8')}\n"  # the rack (plan N9)
        f"{DEVICE_PREVIEW.read_text(encoding='utf-8')}\n"
        "const CSS = { escape: (s) => s };\n"
        "SCREENS['device-preview']();\n"
        f"setTimeout(() => {{ {steps}\n"
        "console.log(JSON.stringify(SCREENS['device-preview']())); }, 0);\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)  # type: ignore[no-any-return]


OVERFLOW: dict[str, object] = {
    "severity": "error",
    "kind": "capacity",
    "message": "panel 1 needs 35 U and has 32 U",
    "panel": 1,
}
WARNING: dict[str, object] = {
    "severity": "warning",
    "kind": "check",
    "message": "L1 switch: SEL SEL-2730M takes 7.05 A",
    "device": "l1",
}


def test_g17_the_layout_box_is_titled_if_the_panels_were_laid_out_automatically(
    tmp_path: Path,
) -> None:
    """states.md 6.4: a bordered section with an h2, not a banner, not an alert."""
    html = _layout_screen(_layout_page(False, [OVERFLOW, WARNING]), tmp_path)
    box = html[html.index('<section class="dp-trial"') : html.index("</section>")]
    assert 'aria-labelledby="dp-trial-title"' in box
    assert '<h2 id="dp-trial-title">If the panels were laid out automatically</h2>' in box
    assert (
        '<p class="dp-trial-lede">A trial layout built from Parts, not your panels.'
        " The Checks screen covers the panels as they are saved.</p>"
    ) in box
    for absent in ("banner", 'role="alert"', "the checks", "check report", 'error"></svg>'):
        assert absent not in box, absent
    for absent in ("banner--bad", "banner--warn", "from the checks"):
        assert absent not in html, absent


def test_g17_the_box_rows_read_would_be_an_error_and_would_be_a_warning(
    tmp_path: Path,
) -> None:
    """states.md 6.4: the info icon, no colour, the engine's sentence, then Go to the row."""
    html = _layout_screen(_layout_page(False, [OVERFLOW, WARNING]), tmp_path)
    box = html[html.index('<section class="dp-trial"') : html.index("</section>")]
    rows = re.findall(r"<li>(.*?)</li>", box)
    assert len(rows) == 2
    assert rows[0].startswith('<svg data-icon="info"></svg><span>Would be an error: Panel 1')
    assert "needs 35 U and has 32 U.</span>" in rows[0]
    assert rows[1].startswith(
        '<svg data-icon="info"></svg><span>Would be a warning: L1 switch: SEL SEL-2730M'
    )
    assert 'data-action="dp-goto" data-device="l1">Go to the row</button>' in rows[1]


def test_g17_with_generated_panels_the_box_says_checks_lists_what_the_layout_writes(
    tmp_path: Path,
) -> None:
    html = _layout_screen(_layout_page(True, [WARNING]), tmp_path)
    assert (
        '<p class="dp-trial-lede">A trial layout built from Parts, not your panels.'
        " The panels are generated from Parts, so Checks lists what the layout would write.</p>"
    ) in html


def test_g17_no_box_when_the_trial_layout_has_no_problems(tmp_path: Path) -> None:
    html = _layout_screen(_layout_page(False, []), tmp_path)
    assert "dp-trial" not in html
    assert "problem" not in html


def test_g17_panel_headers_read_n_problems_see_above_or_no_problems(tmp_path: Path) -> None:
    """states.md 6.4 and 8: the second line keeps the frames aligned."""
    html = _layout_screen(_layout_page(False, [OVERFLOW, WARNING]), tmp_path)
    first, second = html.split('data-panel="1"')[1].split('data-panel="2"')
    assert '<svg data-icon="info"></svg>1 problem, see above' in first
    assert '<span class="muted">No problems</span>' in second
    assert "No errors" not in html
    assert "error, see above" not in html


def test_g17_the_box_feeds_nothing_into_the_rail_or_the_status_bar() -> None:
    """states.md 6.4: no count outside the layout screen comes from the trial layout."""
    for name in ("ui.js", "app.js", "screens-verify.js", "screens-projects.js"):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        assert "App.devicePreview" not in js, name
        assert "Bridge.call('device_preview'" not in js, name


def test_g2_panel_layout_shows_the_failure_block_when_the_layout_cannot_be_drawn(
    tmp_path: Path,
) -> None:
    """Plan G2: the busy line no longer stays for good after a failed call."""
    snaps = _failed_load(
        tmp_path,
        ("drag.js", "screens-device-preview.js"),
        "#/device-preview",
        {"device_preview": [INTERNAL]},
        ("open", "retry"),
    )
    block = _shows_the_block(snaps, "device_preview", "Could not draw the panel layout")
    assert 'href="#/checks">Open Checks</a>' in block
    assert 'aria-busy="true">Laying out' not in snaps["open"]["html"]


def test_g2_an_expected_no_keeps_its_own_banner_not_the_failure_block(tmp_path: Path) -> None:
    """components.md "Failure block": "No panel layout: 2 errors block it" is an answer, not
    a failed call."""
    page = _layout_page(False, []) | {"reason": "2 errors block it"}
    snaps = _failed_load(
        tmp_path,
        ("drag.js", "screens-device-preview.js"),
        "#/device-preview",
        {"device_preview": [{"ok": True, "data": page}]},
    )
    html = snaps["open"]["html"]
    assert "<b>No panel layout.</b> 2 errors block it. Checks lists them." in html
    assert 'class="failure"' not in html


def test_g17_the_trial_box_is_a_hairline_section_on_surface() -> None:
    """states.md 6.4: surface, hairline border, 4 px radius, no fill colour; text 12 px or more."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    box = re.search(r"^\.dp-trial \{([^}]*)\}", css, re.MULTILINE)
    assert box is not None
    rule = box.group(1)
    assert "background: var(--color-surface);" in rule
    assert "border: var(--border-hairline) solid var(--color-border);" in rule
    assert "border-radius: var(--radius-md);" in rule
    assert "danger" not in rule
    assert "warning" not in rule


def test_g17_the_screens_are_named_panel_layout_and_workbook_preview() -> None:
    """states.md 8: the rail, titles, buttons and links; routes and icons keep their names."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "navItem('#/device-preview', 'elevation', 'Panel layout'," in ui
    assert "navItem('#/preview', 'preview', 'Workbook preview'," in ui
    layout = DEVICE_PREVIEW.read_text(encoding="utf-8")
    assert "pageHead('Panel layout'," in layout
    assert "Laying out the panels…" in layout
    assert "<b>No panel layout.</b>" in layout
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert preview.count("pageHead('Workbook preview'") == 4
    assert "<b>No workbook preview.</b>" in preview
    editor = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "${icon('preview')}Show in Workbook preview</a>" in editor
    assert "where you place them on Panel layout or the board." in editor
    assert 'href="#/device-preview">Open Panel layout</a>' in editor
    assert "Move or pin them on Panel layout or the board." in editor
    assert "${icon('elevation')}Show on Panel layout</button>" in editor
    parts = PARTS.read_text(encoding="utf-8")
    assert parts.count("${icon('elevation')}Show panel layout</") == 2
    assert '<a href="#/preview">See it in Workbook preview</a>' in LOOSE.read_text(encoding="utf-8")
    old = ("Device preview", "Generate preview", "Preview BOM", "Nothing to preview", "'Preview'")
    for path in (UI_DIR / n for n in ("ui.js", "screens-device-preview.js", "screens-preview.js")):
        text = path.read_text(encoding="utf-8")
        assert [o for o in old if o in text] == [], path.name
    for text in (editor, LOOSE.read_text(encoding="utf-8")):
        assert "Device preview" not in text
        assert "See it in Preview<" not in text
    assert "Generate preview" not in parts


def test_g17_the_readmes_use_the_new_screen_names() -> None:
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "Checks, Workbook preview and Build show" in readme
    assert "Workbook preview tab" in readme
    assert "the Panel layout page draws" in readme
    assert "Device preview" not in readme
    tests = (REPO / "tests" / "unit" / "README.md").read_text(encoding="utf-8")
    assert "the panel layout: every generated unit" in tests


# Polish v0.7, the panel-layout rows (M132; docs/ui/polish-v07.md)


def _example_layout_replies(tmp_path: Path) -> dict[str, Any]:
    """The bridge's real reply for the example substation's board."""
    root = tmp_path / "workspace" / "p"
    shutil.copytree(REPO / "examples", root)
    api = Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )
    project = str(root / "project.yaml")
    return {
        "substation_layout": api.substation_layout(project, "gis01")["data"],
    }


def _board_run(replies: dict[str, Any], steps: str, tmp_path: Path) -> Any:
    """Runs screens-panels.js in node on ``replies`` (by bridge method) and the stand-ins it
    needs; ``steps`` is JavaScript run once the layout is in. ``board()`` draws the Panels
    screen, ``card()`` the Result card, ``dialogs`` holds each dialog opened, ``toasts``
    each toast's arguments, ``focused`` each selector given the focus and ``keys`` the
    document's keydown listeners, and it ends with ``out(value)``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = tmp_path / "board.js"
    script.write_text(
        "const keys = [], toasts = [], focused = [];\n"
        "const fields = {}, opened = [], els = {}, calls = [];\n"
        "const document = { addEventListener: (t, f) => { if (t === 'keydown') keys.push(f); },\n"
        "  querySelector: () => null, getElementById: () => null,\n"
        "  querySelectorAll: () => [] }, SCREENS = {}, ACTIONS = {}, dialogs = [];\n"
        "const CSS = { escape: (s) => s };\n"
        'const icon = (n) => `<svg data-icon="${n}"></svg>`;\n'
        "const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')"
        ".replace(/\"/g, '&quot;');\n"
        "const S = { backend: 'yes', project: { file: 'p.yaml', real: true }, sub: 'gis01',\n"
        "  tab: {} };\n"
        "const App = { esc, S, ACTIONS, SCREENS, toast: (...a) => toasts.push(a), go: () => {},\n"
        "  $: (q) => els[q]\n"
        "    || (q.startsWith('#overlay') ? null : { focus: () => focused.push(q) }),\n"
        "  onDiskChange: () => {},\n"
        "  pointerDrag: () => {},\n"
        "  fixButtons: () => '', render: () => {}, route: () => ({ a: 'panels' }),\n"
        "  curSub: () => null, devicePreview: { reload: () => {} }, closeDialog: () => {},\n"
        '  badge: (k, t) => `<span class="badge">${t}</span>`,\n'
        "  tabs: () => '<div role=\"tablist\"></div>',\n"
        "  field: (label, control, help) =>\n"
        "    `<label>${label}</label>${control}<p>${help || ''}</p>`,\n"
        '  input: (id) => `<input id="${id}">`, select: (id) => `<select id="${id}"></select>`,\n'
        "  dialog: (o) => dialogs.push(o),\n"
        # plan N19, M188: the one part picker as picker.js gives it (picker.js has its own tests)
        "  substationParts: () => Promise.resolve({ rule: 'x', parts: [], ordered: [] }),\n"
        "  partField: (id, cfg) => { fields[id] = cfg;\n"
        '    return `<button type="button" class="select partfield" id="${id}">picker</button>`;\n'
        "  },\n"
        "  openPartPicker: (id) => opened.push(id),\n"
        "  banner: (k, html, act) =>\n"
        "    `<div class=\"banner banner--${k}\">${html}${act || ''}</div>`,\n"
        "  pageHead: (t, lede, act) => `<h1>${t}</h1><p>${lede}</p>${act || ''}` };\n"
        f"const replies = {json.dumps(replies)};\n"
        "const Bridge = { call: (m, ...a) => { calls.push([m, ...a]);\n"
        "  return Promise.resolve(replies[m]); } };\n"
        f"{(UI_DIR / 'drag.js').read_text(encoding='utf-8')}\n"  # the rack (plan N9)
        f"{(UI_DIR / 'screens-panels.js').read_text(encoding='utf-8')}\n"
        "const board = () => SCREENS.panels(), card = () => App.network.resultCard();\n"
        "const out = (value) => console.log(JSON.stringify(value));\n"
        "board();\n"
        f"setTimeout(async () => {{ {steps}\n}}, 0);\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def test_n11_36_the_result_card_names_each_switch_by_make_and_model(tmp_path: Path) -> None:
    html = _board_run(_example_layout_replies(tmp_path), "out(card());", tmp_path)
    assert "L1 switch: Siemens RST-2228 (pinned). L2 switch: Siemens RST-2228." in html
    assert "RST2228-L1-24MM" not in html
    assert "L1 model:" not in html


def test_n17_9_the_result_card_says_select_a_count_to_set_your_own(tmp_path: Path) -> None:
    html = _board_run(_example_layout_replies(tmp_path), "out(card());", tmp_path)
    assert "Worked out by the engine. Select a count to set your own." in html
    assert "Click a switch count" not in html


def test_n11_37_board_problems_print_the_layouts_sentence_without_its_key(
    tmp_path: Path,
) -> None:
    html = _board_run(
        _example_layout_replies(tmp_path), "ACTIONS['pv-issues'](); out(board());", tmp_path
    )
    item = re.search(r"<li>(.*?)</li>", html)
    assert item is not None
    assert item.group(1) == (
        "Loose material, item 1 (Ultraview NAP-K55): Fed from is &quot;PSA Cabinet - 003&quot;, "
        "which the layout does not write. Pick one of PSA Cabinet - 001, PSA Cabinet - 002, "
        "WS Console."
    )
    assert "loose_material" not in html


def _m151_layout(reason: str, detail: str | None) -> dict[str, Any]:
    """A ``substation_layout`` reply with no layout, and why."""
    data: dict[str, Any] = {"problems": [], "reason": reason, "detail": detail, "generated": False,
            "reserved_u": None, "plan": None, "panels": [], "issues": [], "overrides": [],
            "removed": [], "list": []}  # fmt: skip
    return {"ok": True, "data": data}


def test_an_engine_stop_on_the_board_says_so_in_words_and_keeps_the_engines_text(
    tmp_path: Path,
) -> None:
    """M151 (Q161): Panels and the Parts page's Result card say the layout stopped, in words,
    with the engine's own text under it (here the count to fix); Panels has Copy details."""
    stopped = _m151_stopped("panel layout")
    detail = "L1 switches per side is set to 2, fewer than the 3 the sizing needs: 40 IED ports"
    snaps = _m151_load(
        tmp_path,
        ("drag.js", "screens-panels.js"),
        "#/panels",
        {"substation_layout": [_m151_layout(stopped, detail)]},
        ("open", "call:act=m151-card", "call:act=pv-layout-copy"),
    )
    html = snaps["open"]["html"]
    card = next(t for t in snaps["call"]["toasts"] if t.startswith("card:"))

    assert f'<b>No layout.</b> {stopped}<div class="small muted">{detail}</div></div>' in html
    assert "The engine stopped" not in html
    assert 'href="#/checks">Open checks</a>' + _M151_COPY.format("pv-layout-copy") in html
    assert (
        f'<p class="muted small pv-mt-2">{stopped}</p><p class="muted small pv-mt-2">{detail}</p>'
        in card
    )
    assert snaps["call-last"]["copied"] == [f"{stopped}\n{detail}"]
    assert any("Copied" in t for t in snaps["call-last"]["toasts"])


def test_the_board_with_input_errors_still_says_how_many_and_offers_no_copy(
    tmp_path: Path,
) -> None:
    reply = _m151_layout("2 errors in the input files", None)
    snaps = _m151_load(
        tmp_path,
        ("drag.js", "screens-panels.js"),
        "#/panels",
        {"substation_layout": [reply]},
        ("open", "call:act=m151-card"),
    )
    card = next(t for t in snaps["call"]["toasts"] if t.startswith("card:"))

    assert "<b>No layout.</b> 2 errors in the input files.</div>" in snaps["open"]["html"]
    assert "pv-layout-copy" not in snaps["open"]["html"]
    assert '<p class="muted small pv-mt-2">2 errors in the input files</p><' in card


def test_n11_37_l1_12_the_board_explains_hand_written_panels_once(tmp_path: Path) -> None:
    html = _board_run(_example_layout_replies(tmp_path), "out(board());", tmp_path)
    assert (
        "<b>Hand-written panels.</b> The board shows what the automatic layout would write. "
        "Build uses your panel files as they are, so the board cannot move, pin or delete "
        "devices."
    ) in html
    assert html.count("Build uses your panel files") == 1
    assert "bomgen layout" not in html
    assert "These panels are hand-written" not in html


def test_m188_add_hand_written_panel_picks_the_first_device_with_the_one_part_picker(
    tmp_path: Path,
) -> None:
    """plan N19, M188: First device is the one part picker on the substation's parts (as
    ordered on Parts first, then the library's, as the select listed them), empty; it waits
    for its field, and the focus starts on the name, the dialog's first field."""
    steps = (
        "ACTIONS['pv-add-panel']();\n"
        "const f = fields['ap-part'];\n"
        "out([dialogs, f.label, f.load === App.substationParts, f.value, opened, focused,\n"
        "  calls.map((c) => c[0])]);"
    )
    shown, label, ordered, value, opened, focused, calls = _board_run(
        _example_layout_replies(tmp_path), steps, tmp_path
    )

    (dialog,) = shown
    body = dialog["body"]
    assert dialog["title"] == "Add a hand-written panel"
    assert "<select" not in body.replace('<select id="ap-kind"></select>', "")
    assert "optgroup" not in body
    assert '<label>First device</label><button type="button" class="select partfield" ' in body
    assert body.index('id="ap-name"') < body.index('id="ap-part"') < body.index('id="ap-err"')
    assert "Add the others on the panel's Devices tab." in body
    assert "Its tag prefix is made from it; you can change it later." in body
    assert (label, ordered, value) == ("First device", True, "")
    assert opened == []  # the picker waits for its field
    assert focused == ["#ap-name"]
    assert "panel_parts" not in calls  # the parts come with the picker


def _m188_add(tmp_path: Path, part: str) -> Any:
    """Add panel on a filled-in dialog whose First device holds ``part``."""
    steps = (
        "ACTIONS['pv-add-panel']();\n"
        "const err = { innerHTML: '' }, at = (v) => ({ value: v, focus: () => {} });\n"
        "Object.assign(els, { '#ap-name': at(' WS 2 '), '#ap-number': at('861-GIS01-WS-0002'),\n"
        f"  '#ap-kind': at('console'), '#ap-err': err, '#ap-part': {{ value: {json.dumps(part)},\n"
        "  focus: () => focused.push('#ap-part') } });\n"
        "const go = { disabled: false };\n"
        "ACTIONS['pv-add-panel-go'](go); await 0; await 0;\n"
        "out([err.innerHTML, go.disabled, focused, calls.filter((c) => c[0] === 'add_panel'),\n"
        "  toasts]);"
    )
    replies = _example_layout_replies(tmp_path) | {"add_panel": {"written": True, "id": "ws2"}}
    return _board_run(replies, steps, tmp_path)


def test_m188_add_panel_with_no_first_device_says_so_and_writes_nothing(
    tmp_path: Path,
) -> None:
    said, disabled, focused, writes, _ = _m188_add(tmp_path, "")

    assert said == '<svg data-icon="error"></svg><span>Pick a part from the library.</span>'
    assert focused[-1] == "#ap-part"
    assert (disabled, writes) == (False, [])


def test_m188_add_panel_writes_the_picked_first_device_as_before(tmp_path: Path) -> None:
    """What the dialog writes stays: ``add_panel`` with the name, number, kind and the
    picked part's id, here a part as ordered on Parts (a row's derived part)."""
    said, disabled, _, writes, toasts = _m188_add(tmp_path, "SEL-3555-GW+gw")

    assert said == ""
    assert writes == [
        ["add_panel", "p.yaml", "gis01", {"name": "WS 2", "cabinet_number": "861-GIS01-WS-0002",
            "kind": "console", "part_id": "SEL-3555-GW+gw"}]
    ]  # fmt: skip
    assert disabled is True
    assert ["Added WS 2"] in toasts


def test_n11_39_l1_9_a_selected_board_unit_shows_its_part_by_name_and_a_check(
    tmp_path: Path,
) -> None:
    steps = "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } }); out(board());"
    html = _board_run(_example_layout_replies(tmp_path), steps, tmp_path)
    bar = html[html.index('<div class="sel-bar">') : html.index('<span class="sp">')]
    # N9: the name, the BOM tag, then the part by make and model, as before
    assert (
        '<b>L1 switch (2 of 3)</b> <span class="mono muted">PSA1-L1-ESW-A12</span> '
        "Siemens RST-2228 · Side A"
    ) in bar
    assert "RST2228" not in bar
    block = html[html.index('data-uid="1:l1#2:A"') :]
    block = block[: block.index("</button>")]
    assert (
        '<span class="eu-sel"><svg data-icon="check"></svg></span>'
        '<span class="eu-name">L1 switch (2 of 3)</span>'
    ) in block
    assert 'title="PSA1-L1-ESW-A12 · Siemens RST-2228"' in block
    first = html[html.index('data-uid="1:l1#1:A"') :]
    assert 'data-icon="check"' not in first[: first.index("data-uid=", 10)]


def test_q135_7_a_tall_unit_prints_its_bom_tag_on_its_second_line() -> None:
    """Was N11.39's make and model on the board's second line: both screens print the tag
    from 2 U (Q135 (7)), and the part by make and model stays in the tooltip and the name."""
    js = (UI_DIR / "drag.js").read_text(encoding="utf-8")
    assert ('u.height_u >= 2 && u.tag ? `<span class="eu-main">${own}<span class="eu-tag"') in js
    assert '<span class="mono">${esc(u.part_id)}</span>' not in js
    assert "dev-part" not in (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")


def test_l1_6_a_drag_on_the_board_says_where_it_drops_in_words() -> None:
    """A caption in a live region above the board; a refused column is hatched, not only red."""
    js = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    assert '<div class="drag-say" id="pv-drag-say" role="status" aria-live="polite"></div>' in js
    assert "drag.why[n] = `A side ${u.side} unit goes in" in js  # M177: words in says.cannot
    assert "App.dragSay('pv-drag-say', '', cancelled ? 'Move cancelled' : '')" in js
    drag = (UI_DIR / "drag.js").read_text(encoding="utf-8")
    assert "App.dragSay = (id, kind, text) =>" in drag
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    # N9: the board's columns are the shared rack's .elev
    assert re.search(r"\n\.elev\.drop-bad \{[^}]*border-style: dashed", css)
    assert re.search(r"\n\.elev\.drop-bad \{[^}]*repeating-linear-gradient", css)


def test_l1_7_a_refused_ghost_on_panel_layout_says_why() -> None:
    js = DEVICE_PREVIEW.read_text(encoding="utf-8")
    assert '<div class="drag-say" id="dp-drag-say" role="status" aria-live="polite"></div>' in js
    assert "Cannot go here: ${esc(why)}" in js  # the ghost; the line is M177's says.cannot
    assert "App.dragSay('dp-drag-say', '', cancelled ? 'Move cancelled' : '')" in js


# N16 (M136): the board's keys are shown and a delete is announced (UI critique 21;
# docs/ui/editing.md "Racks: one component and one key map")

_N16_KBD = '<kbd class="kbd">{}</kbd>'.format
_N16_UP, _N16_DOWN = "\N{UPWARDS ARROW}", "\N{DOWNWARDS ARROW}"
_N16_LEFT, _N16_RIGHT = "\N{LEFTWARDS ARROW}", "\N{RIGHTWARDS ARROW}"
# N9 (M164): one key map, so one keys line on both screens, each with its own id; M177
# (Q186 (1) (a)): the line is the racks' block of the Keys and words dialog, row by row
_N16_RACK_KEYS = (
    '<p class="board-keys" id="{}">Keys: '
    f"{_N16_KBD('Tab')} and {_N16_KBD('Shift+Tab')} visit the units. "
    f"{_N16_KBD('Enter')} or {_N16_KBD('Space')} selects a unit or clears the selection. "
    f"{_N16_KBD('Alt+' + _N16_UP)} or {_N16_KBD('Alt+' + _N16_DOWN)} moves it up or down one "
    "place and pins it. "
    f"{_N16_KBD('Alt+' + _N16_LEFT)} or {_N16_KBD('Alt+' + _N16_RIGHT)} moves it to the panel "
    "or pair before or after and pins it. "
    f"{_N16_KBD('P')} pins it where it is. {_N16_KBD('U')} unpins it. {_N16_KBD('O')} opens its "
    f"row on Parts. {_N16_KBD('Delete')} deletes it from the BOM. {_N16_KBD('Ctrl+Z')} undoes. "
    f"{_N16_KBD('Esc')} cancels a drag or clears the selection.</p>"
)  # M177 review: each row's short `line`; the dialog keeps the full `does`
_N16_BOARD_KEYS = _N16_RACK_KEYS.format("pv-keys")
_N16_LAYOUT_KEYS = _N16_RACK_KEYS.format("dp-keys")


def _n16_board(tmp_path: Path, gone: tuple[str, int], written: bool = True) -> dict[str, Any]:
    """The example's board as generated panels, and the writers' reply to deleting the
    device ``gone`` (device id, unit): the page without it, or a refusal."""
    replies = _example_layout_replies(tmp_path)
    page = replies["substation_layout"] | {"generated": True}
    after = json.loads(json.dumps(page))
    for p in after["panels"]:
        kept = [i for i, u in enumerate(p["units"]) if (u["device"], u["n"]) != gone]
        p["units"] = [p["units"][i] for i in kept]
        p["blocks"] = [  # the rack's unit blocks name the units left by their new index
            b | {"unit": None if b["unit"] is None else kept.index(b["unit"])}
            for b in p["blocks"]
            if b["unit"] is None or b["unit"] in kept
        ]
    reply = (
        {"written": True, "page": after, "issues": []}
        if written
        else {"written": False, "issues": [{"message": "the layout cannot take it"}]}
    )
    return replies | {
        "substation_layout": page,
        "set_layout_overrides": reply,
        "set_layout_removed": reply,
    }


def _n16_key(key: str, ctrl: bool = False) -> str:
    """JavaScript that presses ``key`` with the focus on the page, not on a unit."""
    return (
        f"keys.forEach((f) => f({{ key: '{key}', ctrlKey: {str(ctrl).lower()}, altKey: false,"
        " metaKey: false, target: { closest: () => null }, preventDefault: () => {} }));"
    )


def test_n16_a_selected_unit_shows_the_keys_that_act_on_it(tmp_path: Path) -> None:
    steps = "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } }); out(board());"
    html = _board_run(_n16_board(tmp_path, ("l1", 2)), steps, tmp_path)
    assert _N16_BOARD_KEYS in html
    # beside the selection bar, not in its live region, so a selection does not read it out
    before = html[html.index('<div class="board-bar"') : html.index('id="pv-keys"')]
    assert before.count("<div") == before.count("</div>")
    tag = html[html.rindex("<button", 0, html.index('data-uid="1:l1#2:A"')) :]
    tag = tag[: tag.index(">")]
    assert 'aria-pressed="true"' in tag
    assert 'aria-describedby="rack-tag-1-l1-2-A pv-keys"' in tag  # the tag, then the keys


def test_n16_with_nothing_selected_every_unit_carries_the_keys(tmp_path: Path) -> None:
    html = _board_run(_n16_board(tmp_path, ("l1", 2)), "out(board());", tmp_path)
    assert _N16_BOARD_KEYS in html
    units = re.findall(r'<button class="eu[ "][^>]*>', html)
    assert len(units) == 17
    assert all(re.search(r'aria-describedby="[^"]*pv-keys"', u) for u in units)


def test_n16_a_read_only_board_shows_no_keys(tmp_path: Path) -> None:
    html = _board_run(_example_layout_replies(tmp_path), "out(board());", tmp_path)
    assert "pv-keys" not in html


def test_n16_a_delete_is_announced_with_undo_and_the_focus_goes_to_the_next_unit(
    tmp_path: Path,
) -> None:
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } }); focused.length = 0;\n"
        "ACTIONS['rack-delete'](); await new Promise((r) => setTimeout(r, 0));\n"
        "out({ toasts: toasts.map(([t, i, u]) => [t, i, typeof u]), focused });"
    )
    run = _board_run(_n16_board(tmp_path, ("l1", 2)), steps, tmp_path)
    assert run["toasts"] == [
        [
            "Deleted L1 switch (2 of 3, Siemens RST-2228, both units) from the BOM. "
            "Press Ctrl+Z to undo.",
            "trash",
            "function",
        ]
    ]
    assert run["focused"] == ['[data-uid="1:l1#3:A"]']


def test_n16_deleting_a_panels_last_unit_focuses_the_unit_above(tmp_path: Path) -> None:
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:hwio#1:' } }); focused.length = 0;\n"
        "ACTIONS['rack-delete'](); await new Promise((r) => setTimeout(r, 0));\n"
        "out({ toasts: toasts.map(([t]) => t), focused });"
    )
    run = _board_run(_n16_board(tmp_path, ("hwio", 1)), steps, tmp_path)
    assert run["toasts"] == ["Deleted I/O rack (SEL SEL-2240) from the BOM. Press Ctrl+Z to undo."]
    assert run["focused"] == ['[data-uid="1:gw#1:A"]']


def test_n16_deleting_a_panels_only_unit_focuses_the_panel(tmp_path: Path) -> None:
    replies = _n16_board(tmp_path, ("hwio", 1))
    for page in (replies["substation_layout"], replies["set_layout_removed"]["page"]):
        first = page["panels"][0]
        kept = [i for i, u in enumerate(first["units"]) if u["device"] == "hwio"]
        first["units"] = [first["units"][i] for i in kept]
        first["blocks"] = [b | {"unit": 0} for b in first["blocks"] if b["unit"] in kept]
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:hwio#1:' } }); focused.length = 0;\n"
        "ACTIONS['rack-delete'](); await new Promise((r) => setTimeout(r, 0));\n"
        "out(focused);"
    )
    assert _board_run(replies, steps, tmp_path) == ['.elev[data-panel="1"] .elev-name']


def test_n16_a_refused_delete_keeps_the_focus_on_the_unit(tmp_path: Path) -> None:
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } }); focused.length = 0;\n"
        "ACTIONS['rack-delete'](); await new Promise((r) => setTimeout(r, 0));\n"
        "out({ toasts, focused, html: board() });"
    )
    run = _board_run(_n16_board(tmp_path, ("l1", 2), written=False), steps, tmp_path)
    assert run["toasts"] == []
    assert run["focused"] == ['[data-uid="1:l1#2:A"]']
    assert "<b>Not moved.</b> The layout cannot take it. Nothing was changed." in run["html"]


def test_n16_delete_and_undo_keys_act_only_on_the_board(tmp_path: Path) -> None:
    """A unit selected on the board was deleted by Delete pressed on any other screen."""
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } });\n"
        "App.route = () => ({ a: 'checks' });\n"
        f"{_n16_key('Delete')} {_n16_key('z', ctrl=True)}\n"
        "await new Promise((r) => setTimeout(r, 0)); const away = toasts.length;\n"
        "App.route = () => ({ a: 'panels', b: 'psa1' });\n"
        f"{_n16_key('Delete')}\n"
        "await new Promise((r) => setTimeout(r, 0)); const editor = toasts.length;\n"
        "App.route = () => ({ a: 'panels' });\n"
        f"{_n16_key('Delete')}\n"
        "await new Promise((r) => setTimeout(r, 0));\n"
        "out({ away, editor, board: toasts.map(([t]) => t) });"
    )
    run = _board_run(_n16_board(tmp_path, ("l1", 2)), steps, tmp_path)
    assert run["away"] == 0
    assert run["editor"] == 0
    assert run["board"] == [
        "Deleted L1 switch (2 of 3, Siemens RST-2228, both units) from the BOM. "
        "Press Ctrl+Z to undo."
    ]


def test_n16_panel_layout_shows_the_keys_its_units_take(tmp_path: Path) -> None:
    html = _layout_screen(_layout_with_units(True, _preview_unit()), tmp_path)
    assert _N16_LAYOUT_KEYS in html
    unit = html[html.index('<button class="eu') :]
    # M139: after the tag, which design ruling 4 of M135 makes the unit's description
    assert 'aria-describedby="rack-tag-1-l1-1-a dp-keys"' in unit[: unit.index(">")]
    # N9: the selection bar and the keys are above the racks, as on the board
    assert html.index('class="board-bar"') < html.index('id="dp-keys"')
    assert html.index('id="dp-keys"') < html.index('class="elev-strip"')


def test_n16_a_read_only_panel_layout_shows_no_keys(tmp_path: Path) -> None:
    html = _layout_screen(_layout_with_units(False, _preview_unit()), tmp_path)
    assert "dp-keys" not in html


def test_n16_the_keys_line_is_small_muted_text_with_key_caps() -> None:
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    rule = re.search(r"^\.board-keys \{([^}]*)\}", css, re.MULTILINE)
    assert rule is not None
    assert "font-size: var(--type-small-size);" in rule.group(1)
    assert "color: var(--color-text-muted);" in rule.group(1)


# N9 (M164; docs/ui/editing.md "Racks: one component and one key map"): one rack, one bar and one
# key map on the board and Panel layout. Keys act on the focused unit, else the selected one.

_M164_WRITTEN = {
    "written": True,
    "issues": [],
    "page": {"overrides": [], "removed": [], "panels": []},
}


def _m164_key(key: str, uid: str | None = None, alt: bool = False, ctrl: bool = False) -> str:
    """JavaScript that presses ``key`` with the focus on the unit ``uid``, or on the page."""
    target = f"{{ tagName: 'BUTTON', dataset: {{ uid: '{uid}' }} }}" if uid else "null"
    return (
        f"keys.forEach((f) => f({{ key: '{key}', altKey: {str(alt).lower()}, ctrlKey: "
        f"{str(ctrl).lower()}, metaKey: false, preventDefault: () => {{}}, stopPropagation: () => "
        f"{{}}, target: {{ closest: (q) => (q === '[data-uid]' ? {target} : null) }} }}));\n"
        "await new Promise((r) => setTimeout(r, 0)); await new Promise((r) => setTimeout(r, 0));\n"
    )


def _m164_calls(writes: dict[str, Any]) -> str:
    """JavaScript that records each bridge call and answers the writes with ``writes``."""
    return (
        "const calls = [], went = []; const asked = Bridge.call; App.go = (h) => went.push(h);\n"
        f"const writes = {json.dumps(writes)};\n"
        "Bridge.call = (m, ...a) => { calls.push([m, ...a]);"
        " return m in writes ? Promise.resolve(writes[m]) : asked(m, ...a); };\n"
    )


def _m164_layout_run(page: dict[str, object], steps: str, tmp_path: Path) -> Any:
    """Runs the rack (drag.js) and screens-device-preview.js in node on one device_preview
    reply, as ``_board_run`` does for the board; ``draw()`` draws the screen."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = tmp_path / "layout_run.js"
    script.write_text(
        "const keys = [], toasts = [], focused = [];\n"
        "const document = { addEventListener: (t, f) => { if (t === 'keydown') keys.push(f); },\n"
        "  getElementById: () => null, querySelectorAll: () => [] }, SCREENS = {}, ACTIONS = {};\n"
        "const CSS = { escape: (s) => s };\n"
        'const icon = (n) => `<svg data-icon="${n}"></svg>`;\n'
        "const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')"
        ".replace(/\"/g, '&quot;');\n"
        "const S = { backend: 'yes', project: { file: 'p.yaml', real: true }, sub: 'gis01' };\n"
        "const App = { esc, S, ACTIONS, SCREENS, toast: (...a) => toasts.push(a), go: () => {},\n"
        "  $: (q) => (q.startsWith('#overlay') || q === '#main' ? null\n"
        "    : { focus: () => focused.push(q), scrollIntoView: () => {} }),\n"
        "  $$: () => [], onDiskChange: () => {}, fixButtons: () => '', render: () => {},\n"
        "  network: { reload: () => {} }, route: () => ({ a: 'device-preview' }),\n"
        "  curSub: () => null, dialog: () => {}, closeDialog: () => {},\n"
        "  banner: (k, html, act) =>\n"
        "    `<div class=\"banner banner--${k}\">${html}${act || ''}</div>`,\n"
        "  pageHead: (t, lede, act) => `<h1>${t}</h1><p>${lede}</p>${act || ''}` };\n"
        f"const Bridge = {{ call: () => Promise.resolve({json.dumps(page)}) }};\n"
        f"{(UI_DIR / 'drag.js').read_text(encoding='utf-8')}\n"
        f"{DEVICE_PREVIEW.read_text(encoding='utf-8')}\n"
        "const draw = () => SCREENS['device-preview']();\n"
        "const out = (v) => process.stdout.write(JSON.stringify(v), () => process.exit(0));\n"
        "draw();\n"
        f"setTimeout(async () => {{ {steps}\n}}, 0);\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _m164_board(tmp_path: Path) -> dict[str, Any]:
    replies = _n16_board(tmp_path, ("l1", 2))
    return replies | {"pin_layout": replies["set_layout_overrides"]}


def test_n9_p_pins_the_focused_unit_at_its_panel_and_u(tmp_path: Path) -> None:
    steps = _m164_calls({}) + _m164_key("p", "1:hwio#1:") + "out({ calls, toasts });"
    run = _board_run(_m164_board(tmp_path), steps, tmp_path)
    [(name, _file, _sub, overrides)] = [c for c in run["calls"] if c[0] != "rack_steps"]
    assert name == "pin_layout"  # the bridge writes it at the U the layout gives (Q135 (6))
    assert overrides == [{"device": "hwio", "unit": 1, "side": None, "panel": 1, "top_u": 14}]
    assert run["toasts"][0][:2] == ["Pinned I/O rack to panel 1, U 14", "pin"]


def test_n9_u_unpins_and_a_unit_that_is_not_pinned_says_so(tmp_path: Path) -> None:
    replies = _m164_board(tmp_path)
    page = replies["substation_layout"]
    hwio = next(u for u in page["panels"][0]["units"] if u["device"] == "hwio")
    hwio["pinned"] = True
    page["overrides"] = [{"device": "hwio", "unit": 1, "side": None, "panel": 1, "top_u": 14}]
    steps = (
        _m164_calls({})
        + "const said = []; App.dragSay = (id, k, t) => said.push(t);\n"
        + _m164_key("u", "1:gps#1:")
        + _m164_key("u", "1:hwio#1:")
        + "out({ calls, said, toasts });"
    )
    run = _board_run(replies, steps, tmp_path)
    assert run["said"] == ["Not pinned."]
    assert [c[0] for c in run["calls"]] == ["set_layout_overrides"]
    assert run["calls"][0][3] == []
    assert run["toasts"][0][0] == "Unpinned I/O rack. The layout places it again."


def test_n9_o_opens_the_units_row_on_parts(tmp_path: Path) -> None:
    steps = _m164_calls({}) + _m164_key("o", "1:l1#2:A") + "out(went);"
    assert _board_run(_m164_board(tmp_path), steps, tmp_path) == ["#/parts/l1"]


def test_n9_delete_acts_on_the_focused_unit_not_only_the_selected_one(tmp_path: Path) -> None:
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:gps#1:' } });\n"
        + _m164_calls({})
        + _m164_key("Delete", "1:l1#2:A")
        + "out({ calls, toasts: toasts.map(([t]) => t) });"
    )
    run = _board_run(_m164_board(tmp_path), steps, tmp_path)
    removed = [c[3] for c in run["calls"] if c[0] == "set_layout_removed"]
    assert removed == [[{"device": "l1", "unit": 2}]]
    assert run["toasts"] == [
        "Deleted L1 switch (2 of 3, Siemens RST-2228, both units) from the BOM. "
        "Press Ctrl+Z to undo."
    ]


def test_n9_alt_up_writes_the_place_the_engine_finds(tmp_path: Path) -> None:
    up = [{"pair": "l1", "unit": 2, "panel": [1, 2], "position": None, "top_u": 26}]
    steps = (
        _m164_calls({"rack_steps": {"up": up, "down": None}})
        + _m164_key("ArrowUp", "1:l1#2:A", alt=True)
        + "out({ calls, toasts: toasts.map(([t]) => t) });"
    )
    run = _board_run(_m164_board(tmp_path), steps, tmp_path)
    names = [c[0] for c in run["calls"]]
    assert names[0] == "rack_steps"
    assert run["calls"][0][3] == {"device": "l1", "n": 2, "side": "a"}
    pin = next(c for c in run["calls"] if c[0] == "pin_layout")
    assert pin[3] == up
    assert run["toasts"] == ["Pinned L1 switch (2 of 3, pair) to panels 1 and 2, U 26"]


def test_n9_alt_down_with_no_place_writes_nothing_and_says_so(tmp_path: Path) -> None:
    steps = (
        _m164_calls({"rack_steps": {"up": None, "down": None}})
        + "const said = []; App.dragSay = (id, k, t) => said.push(t);\n"
        + _m164_key("ArrowDown", "1:gps#1:", alt=True)
        + "out({ calls: calls.map((c) => c[0]), said });"
    )
    run = _board_run(_m164_board(tmp_path), steps, tmp_path)
    assert "pin_layout" not in run["calls"]
    assert run["said"] == ["There is no place below it in this panel."]


def test_n9_alt_right_moves_a_pair_to_the_next_pair_at_the_u_the_layout_gives(
    tmp_path: Path,
) -> None:
    steps = _m164_calls({}) + _m164_key("ArrowRight", "1:l1#2:A", alt=True) + "out(toasts);"
    run = _board_run(_m164_board(tmp_path), steps, tmp_path)
    assert run[0][:2] == ["There is no panel after this pair.", "info"]  # the example has one pair


def test_n9_esc_clears_the_selection_and_plain_arrows_are_the_pages(tmp_path: Path) -> None:
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } });\n"
        + _m164_calls({})
        + _m164_key("ArrowUp", "1:l1#2:A")
        + "const still = board().includes('aria-pressed=\"true\"');\n"
        + _m164_key("Escape")
        + "out({ still, after: board().includes('aria-pressed=\"true\"'),"
        " calls: calls.filter((c) => c[0] !== 'rack_steps') });"
    )
    run = _board_run(_m164_board(tmp_path), steps, tmp_path)
    assert run == {"still": True, "after": False, "calls": []}


def test_n9_ctrl_z_undoes_on_either_screen_from_one_history() -> None:
    rack = (UI_DIR / "drag.js").read_text(encoding="utf-8")
    assert "if (R.hist.key !== key()) R.hist = { key: key(), list: [] };" in rack  # per substation
    assert "ACTIONS['pv-undo'] = () => App.rack.undo(SC);" in (
        UI_DIR / "screens-panels.js"
    ).read_text(encoding="utf-8")
    assert 'data-action="rack-undo"' in DEVICE_PREVIEW.read_text(encoding="utf-8")


def test_n9_panel_layout_pins_deletes_and_undoes_with_the_boards_keys(tmp_path: Path) -> None:
    """Q135 (5) (a): Delete is offered on Panel layout with the board's rules; P writes a panel
    and a U; Ctrl+Z writes back what was there before."""
    page = _layout_with_units(True, _preview_unit())
    pin = {"pair": "l1", "unit": 1, "panel": [1, 2], "top_u": 30}
    pinned = page | {"overrides": [pin]}  # the page read again after the pin
    steps = (
        _m164_calls(
            {
                "pin_layout": _M164_WRITTEN,
                "set_layout_overrides": _M164_WRITTEN,
                "set_layout_removed": _M164_WRITTEN,
                "device_preview": pinned,
            }
        )
        + _m164_key("p", "1:l1#1:a")
        + _m164_key("z", ctrl=True)
        + _m164_key("Delete", "1:l1#1:a")
        + "out({ calls: calls.filter((c) => c[0] !== 'device_preview' && c[0] !== 'rack_steps'),"
        " toasts: toasts.map(([t]) => t) });"
    )
    run = _m164_layout_run(page, steps, tmp_path)
    assert [c[0] for c in run["calls"]] == [
        "pin_layout",
        "set_layout_overrides",  # Ctrl+Z
        "set_layout_overrides",  # Delete releases the unit's pin, then deletes it
        "set_layout_removed",
    ]
    assert run["calls"][0][3] == [pin]
    assert run["calls"][1][3] == []  # the overrides before the pin
    assert run["calls"][2][3] == []
    assert run["calls"][3][3] == [{"device": "l1", "unit": 1}]
    assert run["toasts"] == [
        "Pinned L1 switch (pair) to panels 1 and 2, U 30",
        "Change undone",
        "Deleted L1 switch (Siemens RST-2228, both units) from the BOM. Press Ctrl+Z to undo.",
    ]


def test_n9_one_selection_bar_above_the_racks_with_the_designs_actions(tmp_path: Path) -> None:
    page = _layout_with_units(True, _preview_unit())
    steps = (
        _m164_calls({"rack_steps": {"up": [{"device": "x"}], "down": None}})
        + "ACTIONS['dp-sel']({ dataset: { uid: '1:l1#1:a' }, tagName: 'BUTTON' });\n"
        + "draw(); await new Promise((r) => setTimeout(r, 0)); out(draw());"
    )
    html = _m164_layout_run(page, steps, tmp_path)
    bar = html[
        html.index('<div class="sel-bar">') : html.index("</div>", html.index('class="sel-bar"'))
    ]
    assert html.index('class="sel-bar"') < html.index('class="elev-strip"')
    assert (
        '<b>L1 switch</b> <span class="mono muted">PSA1-L1-ESW-A11</span> Siemens RST-2228 · '
        "Side A · PSA Cabinet - 001 · U 29 to 30 · 1 U + 1 U cable manager</span>"
    ) in bar
    actions = re.findall(r'data-action="(rack-[\w-]+)"[^>]*aria-keyshortcuts="([^"]*)"', bar)
    assert actions == [
        ("rack-step", "Alt+ArrowUp"),  # only Up: the engine found no place below
        ("rack-move", "Alt+ArrowLeft Alt+ArrowRight"),
        ("rack-pin", "P"),
        ("rack-open", "O"),
        ("rack-delete", "Delete"),
        ("rack-clear", "Escape"),
    ]
    assert 'data-action="rack-move" data-alone="1"' in bar  # Move this unit only…
    assert ">Delete pair</button>" in bar


def test_n9_with_nothing_selected_the_bar_is_the_one_hint(tmp_path: Path) -> None:
    html = _board_run(_m164_board(tmp_path), "out(board());", tmp_path)
    assert (
        '<span class="muted small">Select a unit to see its tag, drag it to a panel or a '
        "position, or pin it.</span>"
    ) in html  # "Press ? for the keys." joins it with the app's Keys and words (M169)
    layout = _layout_screen(_layout_with_units(True, _preview_unit()), tmp_path)
    assert "Select a unit to see its tag, drag it to a panel or a position, or pin it." in layout
    read_only = _layout_screen(_layout_with_units(False, _preview_unit()), tmp_path)
    assert '<span class="muted small">Select a unit to see its tag.</span>' in read_only


def test_n9_the_racks_keys_join_the_apps_keys_and_words_and_leave_the_question_mark() -> None:
    """M169 builds the dialog that ? opens; the racks register their block when it is there."""
    rack = (UI_DIR / "drag.js").read_text(encoding="utf-8")
    assert "const KEYS = { id: 'racks', title: 'Panels and Panel layout: the racks', route:" in rack
    assert "if (App.registerKeys) App.registerKeys(KEYS);" in rack
    assert "route: ['panels', 'device-preview']" in rack
    assert "'?'" not in rack
    for screen in ("screens-panels.js", "screens-device-preview.js"):
        assert "'?'" not in (UI_DIR / screen).read_text(encoding="utf-8")


def test_m177_the_keys_line_is_built_from_the_registered_block_so_a_key_is_written_once() -> None:
    """Q186 (1) (a): the "Keys:" line above both racks reads the rows the racks register for
    the Keys and words dialog, so the two cannot drift."""
    rack = (UI_DIR / "drag.js").read_text(encoding="utf-8")
    line = rack[rack.index("const keysLine") :]
    line = line[: line.index("\n")]
    assert "KEYS.rows.map(" in line
    assert "r.line" in line  # the row's short form; the dialog shows its `does`
    assert "kbd('" not in line  # no key of its own
    block = rack[
        rack.index("const KEYS = {") : rack.index("if (App.registerKeys) App.registerKeys")
    ]
    rows = re.findall(r"\{ keys: \[[^\]]*\][^\n]*", block)
    assert len(rows) == 10
    assert all("line: '" in r and "does: '" in r for r in rows)


def test_m177_the_drag_line_reads_as_the_design_has_it(tmp_path: Path) -> None:
    """Q179's open end: components.md "Rack", "Drag feedback in words"; the drop names the
    unit, panels and U as the "Pinned …" toast that follows it does."""
    steps = (
        "const p = replies.substation_layout.panels[0];\n"
        "const l1 = p.units.find((x) => x.device === 'l1' && x.n === 2 && x.side === 'A');\n"
        "const hwio = p.units.find((x) => x.device === 'hwio');\n"
        "const w = App.rack.says;\n"
        "out([w.nothing(l1, false), w.nothing(l1, true), w.nothing(hwio, false),"
        " w.checking(3), w.fits(App.rack.moveOf(l1, 1, { top_u: 26 }, false)),"
        " w.fits(App.rack.moveOf(l1, 1, { top_u: 26 }, true)),"
        " w.fits(App.rack.moveOf(l1, 1, { top_u: App.rack.landed([24, 26]) }, false)),"
        " w.fits(App.rack.moveOf(hwio, 1, { position: 2 }, false)),"
        " w.cannot('panel 1 needs 34 U, only 32 U may be used'),"
        " w.cannot('A side A unit goes in an odd panel.'),"
        " w.cannot('PSA Cabinet - 002 cannot take L1 switch (2 of 3)'),"
        " [App.rack.landed([32, 32]), App.rack.landed([]), App.rack.landed([5, null])]]);"
    )
    assert _board_run(_m164_board(tmp_path), steps, tmp_path) == [
        "Drag over a panel to place L1 switch (2 of 3, pair). Esc cancels.",
        "Drag over a panel to place L1 switch (2 of 3, side A). Esc cancels.",
        "Drag over a panel to place I/O rack. Esc cancels.",
        "Checking panel 3…",
        "Drop to pin L1 switch (2 of 3, pair) to panels 1 and 2, U 26.",
        "Drop to pin L1 switch (2 of 3, side A) to panel 1, U 26.",
        "Drop to pin L1 switch (2 of 3, pair) to panels 1 and 2, U 24 and 26.",  # each side
        "Drop to pin I/O rack to panel 1, position 2.",  # no U from the engine
        "Cannot drop here: Panel 1 needs 34 U, only 32 U may be used.",
        "Cannot drop here: a side A unit goes in an odd panel.",  # lower case after the colon
        "Cannot drop here: PSA Cabinet - 002 cannot take L1 switch (2 of 3).",  # a name keeps it
        ["32", None, None],
    ]


def test_m177_both_screens_write_the_drag_line_from_the_rack() -> None:
    board = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    layout = DEVICE_PREVIEW.read_text(encoding="utf-8")
    for js, say in ((board, "pv-drag-say"), (layout, "dp-drag-say")):
        assert f"App.dragSay('{say}', '', drag ? says.nothing(drag.u, drag.alone) : '')" in js
        assert f"App.dragSay('{say}', 'ok', says.fits(" in js
        assert f"App.dragSay('{say}', 'bad', says.cannot(" in js
        assert f"App.dragSay('{say}', '', says.checking(" in js
        assert "Drop in" not in js
    # the board asks the engine for the U its drop would pin, as Panel layout knows it
    assert "Bridge.call('rack_place', S.project.file, S.sub," in board
    assert "App.rack.moveOf(d.u, n, { position: spot }, d.alone)" in board
    assert "d.tops[k] = App.rack.landed(r.tops)" in board


def test_m177_the_move_dialog_shows_the_u_the_unit_takes_in_each_panel(tmp_path: Path) -> None:
    """Q179's open end: editing.md "Racks", the Move… dialog lists each panel with the
    resulting U; the U follows the Position choice."""
    replies = _m164_board(tmp_path)
    numbers = [p["number"] for p in replies["substation_layout"]["panels"]]
    check = {
        "fits": True,
        "issues": [],
        "panels": [{"number": n, "used_u": 20, "capacity_u": 32} for n in numbers],
    }
    steps = (
        "ACTIONS['pv-select-dev']({ dataset: { uid: '1:hwio#1:' } });\n"
        + _m164_calls({"check_layout": check, "rack_place": {"tops": [14]}})
        + f"const lis = {json.dumps(numbers)}.map((n) => {{ const why = {{ textContent: '' }};"
        " return { dataset: { n: String(n) }, why, classList: { toggle: () => {} },"
        " querySelector: (q) => (q === 'button' ? {} : why) }; });\n"
        "document.querySelectorAll = (q) => (q === '.mv-dests li[data-n]' ? lis : []);\n"
        "const tick = async () => { for (let i = 0; i < 4; i++)"
        " await new Promise((r) => setTimeout(r, 0)); };\n"
        "ACTIONS['rack-move'](); await tick();\n"
        "const auto = lis[0].why.textContent;\n"
        "ACTIONS['rack-move-where']({ value: 'top' }); await tick();\n"
        "out({ auto, top: lis[0].why.textContent, asked: calls.filter((c) => c[0] ==="
        " 'rack_place' && c[3].at(-1).panel === 1).map((c) => c[3].at(-1)) });"
    )
    run = _board_run(replies, steps, tmp_path)
    assert run["auto"] == "At U 14 · After: 20 U of 32 U"
    assert run["top"] == "At U 14 · After: 20 U of 32 U"
    assert run["asked"] == [
        {"device": "hwio", "unit": 1, "side": None, "panel": 1},
        {"device": "hwio", "unit": 1, "side": None, "panel": 1, "position": 1},
    ]


def test_n9_one_rack_on_both_screens_with_blocks_from_the_engine(tmp_path: Path) -> None:
    board = _board_run(_m164_board(tmp_path), "out(board());", tmp_path)
    first = board[board.index('<section class="elev" data-panel="1"') :]
    first = first[: first.index("</section>")]
    assert (
        '<div class="plate" style="top:18px;height:18px" title="Blank plate (not in the BOM)"'
        in first
    )
    assert ">9 U free</div>" in first  # the free run under the I/O rack
    assert '<div class="reserve" style="top:576px;height:180px"><span>10 U kept free' in first
    assert '<div class="elev-base" aria-hidden="true">Base frame' in first
    assert '<span class="elev-key">waist 1000 mm</span>' in first
    assert '<div class="elev-waist" style="top:270px" aria-hidden="true"></div>' in first
    assert "grip" not in first  # no grip icon: the grab cursor says it (components.md "Rack")
    assert not re.search(r'class="(dev|bcol|rack)[ "]', first)  # the board's old column is gone


def _preview_unit(**kw: Any) -> dict[str, Any]:
    """One placed unit of a device_preview reply."""
    unit: dict[str, Any] = {
        "device": "l1",
        "role": "l1_switch",
        "tag": "PSA1-L1-ESW-A11",
        "label": "L1 switch",
        "name": "L1 switch",
        "of": 1,
        "part_id": "RST2228-L1-24MM",
        "library_part_id": "RST2228-L1-24MM",
        "part_name": "Siemens RST-2228",
        "n": 1,
        "side": "a",
        "bom_code": "6GK6",
        "has_part_number": True,
        "overridden": [],
        "placed": True,
        "din_rail": False,
        "pinned": False,
        "waist": False,
        "away_from_waist": False,
        "top_u": 30,
        "height_u": 1,
        "cable_manager_u": 1,
        "watts": 15,
        "supply": "125 VDC",
        "ps1": None,
        "ps2": None,
        "strips": [],
    }
    return unit | kw


def _layout_with_units(generated: bool, *units: dict[str, Any]) -> dict[str, object]:
    """Panel 1 with ``units``, each placed as a unit block of the engine's rack (plan N9)."""
    page = _layout_page(generated, [])
    panels: Any = page["panels"]
    blocks = [
        {"kind": "unit", "top_u": u["top_u"], "height_u": u["height_u"] + u["cable_manager_u"],
         "unit": i}
        for i, u in enumerate(units)
        if u["top_u"] is not None
    ]  # fmt: skip
    panels[0] = panels[0] | {"units": list(units), "blocks": blocks}
    return page


def test_n11_39_panel_layouts_part_column_is_make_and_model_with_the_id_under_it(
    tmp_path: Path,
) -> None:
    html = _layout_screen(_layout_with_units(True, _preview_unit()), tmp_path)
    row = html[html.index('<tr data-uid="1:l1#1:a"') :]
    assert (
        '<td class="nowrap">Siemens RST-2228<span class="cell-sub mono">RST2228-L1-24MM</span></td>'
        in row
    )
    # N9: one accessible name on both screens: name, part, side, U, height, marks
    assert (
        'aria-label="L1 switch, Siemens RST-2228, side A, U 29 to 30, 1 U and a 1 U cable manager"'
        in html
    )
    assert 'title="PSA1-L1-ESW-A11 · Siemens RST-2228"' in html


def test_m135_ruling_4_a_tall_block_on_panel_layout_prints_its_tag_under_its_name(
    tmp_path: Path,
) -> None:
    """Was N11.39's make and model under the tag: the name is the row's, the tag the second
    line (components.md "Rack", Unit), and below 2 U the tag is the tile's description."""
    tall = _preview_unit(height_u=3, cable_manager_u=0, top_u=20)
    html = _layout_screen(_layout_with_units(True, tall), tmp_path)
    assert (
        '<span class="eu-main"><span class="eu-name">L1 switch</span>'
        '<span class="eu-tag" id="rack-tag-1-l1-1-a">PSA1-L1-ESW-A11</span></span>'
    ) in html
    short = _layout_screen(_layout_with_units(True, _preview_unit()), tmp_path)
    assert "eu-part" not in short
    assert (
        '<span class="eu-name">L1 switch</span>'
        '<span class="sr-only" id="rack-tag-1-l1-1-a">PSA1-L1-ESW-A11</span>'
    ) in short


def test_l1_9_a_selected_unit_on_panel_layout_carries_the_check_icon(tmp_path: Path) -> None:
    html = _layout_screen(
        _layout_with_units(True, _preview_unit()),
        tmp_path,
        "ACTIONS['dp-sel']({ dataset: { uid: '1:l1#1:a' }, tagName: 'TR' });",
    )
    block = html[html.index('<button class="eu') :]
    block = block[: block.index("</button>")]
    assert 'aria-pressed="true"' in block
    assert (
        '<span class="eu-sel"><svg data-icon="check"></svg></span><span class="eu-name">' in block
    )


# L1.8 (M159, docs/ui/polish-v07.md; components.md "Rack", states of a unit): a selected unit is
# the fill, the action border and the check, never a ring; focus is the ring, 2 px outside the
# tile. The row's 3 px bar waits on the side-stripe rule (test_no_side_stripe_markers_...).


def _m159_declarations(selector: str) -> dict[str, str]:
    """What styles.css declares for ``selector``: every rule whose selector list names it,
    in file order, so a later declaration wins as it does for rules of one specificity."""
    css = re.sub(r"/\*.*?\*/", "", (UI_DIR / "styles.css").read_text(encoding="utf-8"), flags=re.S)
    found: dict[str, str] = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if selector in (s.strip() for s in selectors.split(",")):
            for prop, value in re.findall(r"([\w-]+)\s*:\s*([^;]+)", body):
                found[prop] = value.strip()
    return found


@pytest.mark.parametrize("unit", [".eu"])  # N9: the board's units are the rack's too
def test_l1_8_a_selected_unit_has_no_outline_and_a_focused_one_keeps_its_ring(unit: str) -> None:
    assert ".dev" not in (UI_DIR / "styles.css").read_text(encoding="utf-8")
    selected = _m159_declarations(f"{unit}.is-sel")
    assert "outline" not in selected
    assert "outline-offset" not in selected
    assert "box-shadow" not in selected  # Panel layout's 1 px outer ring is gone too
    assert selected["background"] == "var(--color-action-soft)"
    assert selected["border-color"] == "var(--color-action)"
    focused = _m159_declarations(":focus-visible") | _m159_declarations(f"{unit}:focus-visible")
    assert focused["outline"] == "var(--size-focus-ring) solid var(--color-focus)"
    assert focused["outline-offset"] == "2px"


def test_l1_8_a_focused_unit_draws_its_ring_over_the_units_beside_it() -> None:
    """Units touch (no gap), so a ring 2 px outside lies on the neighbours: the focused unit is
    lifted over them, or the next unit down hides the ring's bottom edge. N9: both screens draw
    the rack's absolute units."""
    layout = _m159_declarations(".eu:focus-visible")
    assert "position" not in layout  # a rack unit stays absolute
    assert int(layout["z-index"]) > int(_m159_declarations(".eu")["z-index"])
    assert int(layout["z-index"]) < int(_m159_declarations(".elev-ghost")["z-index"])


def test_l1_8_the_selected_row_of_the_device_table_is_the_fill_and_focus_the_ring() -> None:
    assert _m159_declarations(".dp-table tbody tr.is-sel td") == {
        "background": "var(--color-action-soft)"
    }
    assert "outline" not in _m159_declarations(".dp-table tbody tr.is-sel")
    focused = _m159_declarations(".dp-table tbody tr:focus-visible")
    assert focused["outline"] == "var(--size-focus-ring) solid var(--color-focus)"


def test_l1_8_a_selected_unit_is_pressed_for_a_screen_reader(tmp_path: Path) -> None:
    steps = "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } }); out(board());"
    html = _board_run(_example_layout_replies(tmp_path), steps, tmp_path)
    for uid, pressed in (("1:l1#2:A", "true"), ("1:l1#1:A", "false")):
        start = html.rindex("<button", 0, html.index(f'data-uid="{uid}"'))
        tag = html[start : html.index(">", start)]
        assert f'aria-pressed="{pressed}"' in tag, uid
        assert (', selected"' in tag) == (pressed == "true"), uid
    layout = _layout_screen(
        _layout_with_units(True, _preview_unit()),
        tmp_path,
        "ACTIONS['dp-sel']({ dataset: { uid: '1:l1#1:a' }, tagName: 'TR' });",
    )
    tag = layout[layout.index('<button class="eu') :]
    assert 'aria-pressed="true"' in tag[: tag.index(">")]


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_l1_8_text_and_marks_on_the_selection_fill_keep_their_contrast(theme: str) -> None:
    tokens = _m137_tokens(theme)
    fill = tokens["color-action-soft"]
    for text in ("color-text", "color-text-muted", "color-danger-text"):
        assert _m137_contrast(tokens[text], fill) >= 4.5, text
    for mark in ("color-action-text", "color-warning"):  # the check, the pin, the flags
        assert _m137_contrast(tokens[mark], fill) >= 3, mark
    assert _m137_contrast(tokens["color-focus"], tokens["color-surface-sunken"]) >= 3


def test_n11_40_l1_12_panel_layouts_banner_links_to_the_board_explanation(
    tmp_path: Path,
) -> None:
    html = _layout_screen(_layout_page(False, []), tmp_path)
    assert (
        '<b><a href="#/panels">Hand-written panels</a>.</b> This shows what the automatic '
        "layout would place. To pin devices here, lay out the panels on Panels."
    ) in html
    assert "bomgen layout" not in html
    assert "Build uses your panel files" not in html


def test_l1_28_the_board_and_panel_layout_keep_inline_styles_only_for_geometry() -> None:
    """Each static style="…" moved into a class; what is left is a size the engine gives."""
    for name in ("screens-panels.js", "screens-device-preview.js", "drag.js"):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        static = [s for s in re.findall(r'style="([^"]*)"', js) if "${" not in s]
        assert static == [], name


def test_l1_1_text_on_the_board_and_the_front_view_is_12_px_or_more() -> None:
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".freeu, .reserve { font-size: var(--type-small-size); }" in css  # N9: one rack
    assert (
        ".eu, .elev-ruler, .elev-base, .elev-ghost, .pin-tag, .eu-cm "
        "{ font-size: var(--type-small-size); }"
    ) in css


def test_preview_shows_the_nameplates_sheet_after_loose_material() -> None:
    """ADR 0026: the Nameplates sheet comes after Loose Material, before the calculations."""
    js = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    loose, plates, power = (js.index(s) for s in ("[LOOSE, ", "[PLATES, ", "['power', 'Power'"))
    assert loose < plates < power
    assert "function nameplatesView(n)" in js
    for head in ("<th>Panel</th>", "<th>Plate text</th>", "<th>Device</th>"):
        assert head in js


# -- M29: unsaved changes and app polish (audit 2026-10-31) --


def test_g2_workbook_preview_shows_the_failure_block_when_the_preview_cannot_be_built(
    tmp_path: Path,
) -> None:
    """Plan G2."""
    snaps = _failed_load(
        tmp_path,
        ("screens-preview.js",),
        "#/preview",
        {"preview_substation": [INTERNAL]},
        ("open", "retry"),
    )
    block = _shows_the_block(snaps, "preview_substation", "Could not build the workbook preview")
    assert 'href="#/checks">Open Checks</a>' in block


# M151 (Q161): an engine stop reads as on Checks and Spares on every page
_M151_DETAIL = "psa1: busbar 'x' is not in the library catalogue"
_M151_MUTED = f'<div class="small muted">{_M151_DETAIL}</div>'
_M151_COPY = '<button class="btn btn--ghost btn--sm" data-action="{}">Copy details</button>'


def _m151_stopped(what: str) -> str:
    return f"The {what} stopped inside the app. Nothing was changed."


def _m151_load(
    tmp_path: Path,
    scripts: tuple[str, ...],
    route: str,
    replies: dict[str, list[dict[str, Any]]],
    steps: tuple[str, ...],
) -> dict[str, dict[str, Any]]:
    """``_m143_load`` with two more actions: ``m151-card`` records the Result card among the
    step's toasts as ``card:<html>``, and ``m151-dialog`` the dialog body that came after
    the dialog opened, as ``body:<html>`` (the stand-in DOM answers ``.dialog``)."""
    shim = tmp_path / "m151-act.js"
    shim.write_text(
        "const m151Nodes = {}, m151Find = document.querySelector;\n"
        "document.querySelector = (s) => (/^[.]dialog( [.]body| [.]foot)?$/.test(s)"
        " ? (m151Nodes[s] ||= fakeNode(s)) : m151Find(s));\n"
        "App.ACTIONS['m151-card'] = () => { T.toasts.push('card:' + App.network.resultCard()); };\n"
        "App.ACTIONS['m151-dialog'] = () => {"
        " T.toasts.push('body:' + m151Nodes['.dialog .body'].innerHTML); };\n",
        encoding="utf-8",
    )
    return _m143_load(tmp_path, (*scripts, str(shim)), route, replies, steps)


def test_an_engine_stop_on_workbook_preview_says_so_in_words_and_keeps_the_engines_text(
    tmp_path: Path,
) -> None:
    """M151 (Q161): the sentence in words, then the engine's own text under it, as it often
    names what to fix; Copy details copies both."""
    stopped = _m151_stopped("workbook preview")
    reply = {"ok": True, "data": {"problems": [], "reason": stopped, "detail": _M151_DETAIL}}
    snaps = _m151_load(
        tmp_path,
        ("screens-preview.js",),
        "#/preview",
        {"preview_substation": [reply]},
        ("open", "call:act=wp-copy"),
    )
    html = snaps["open"]["html"]

    assert f"<b>No workbook preview.</b> {stopped}{_M151_MUTED}</div>" in html
    assert "The engine stopped" not in html
    assert "must be fixed first" not in html
    assert '<a class="btn btn--secondary btn--sm" href="#/checks">Open checks</a>' in html
    assert _M151_COPY.format("wp-copy") in html
    assert snaps["call"]["copied"] == [f"{stopped}\n{_M151_DETAIL}"]
    assert any("Copied" in t for t in snaps["call"]["toasts"])


def test_workbook_preview_with_input_errors_still_says_they_must_be_fixed_first(
    tmp_path: Path,
) -> None:
    problem = {"level": "error", "file": "s.yaml", "location": "x", "message": "m"}
    reply = {"ok": True, "data": {"problems": [problem], "reason": "1 error in the input files",
                                  "detail": None}}  # fmt: skip
    snaps = _failed_load(
        tmp_path, ("screens-preview.js",), "#/preview", {"preview_substation": [reply]}
    )
    html = snaps["open"]["html"]

    assert (
        "<b>No workbook preview.</b> 1 error in the input files must be fixed first.</div>" in html
    )
    assert "wp-copy" not in html


def _m143_row(tag: str, sr: int) -> dict[str, Any]:
    return {"group": "B", "sr": sr, "tag": tag, "tag_rows": 1, "description": "Switch",
            "qty": 1, "make": "Siemens", "model": "RST2228", "ordering_code": "RST2228-L2",
            "hwio": 0, "note": None, "revised": [], "separator_before": False}  # fmt: skip


def _m143_panel(panel_id: str, sheet: str, cabinet: str | None) -> dict[str, Any]:
    rows = [_m143_row(f"{panel_id.upper()}-ESW-A01", 1), _m143_row(f"{panel_id.upper()}-GPS", 2)]
    return {"panel_id": panel_id, "sheet": sheet, "cabinet": cabinet, "title": ["T", "t"],
            "rows": rows, "hwio_total": 0}  # fmt: skip


_M143_PREVIEW: dict[str, Any] = {
    "ok": True,
    "data": {
        "problems": [], "reason": None, "loose": None, "nameplates": None, "summary": None,
        "spares": None, "cables": None, "notes": None, "ied_schedule": None, "history": None,
        "power": None, "heat_dissipation": None, "heat_calculations": None,
        "calc_sheets": {"power": "P", "heat_dissipation": "HD", "heat_calculations": "HC"},
        "panels": [
            _m143_panel("psa1", "1", "PSA Cabinet - 001"),
            _m143_panel("ws", "4", "Workstation console for the operators"),
            _m143_panel("x9", "5", None),
        ],
        "revision_marks": [{"panel_id": "psa1", "tag": "PSA1-GPS", "reason": "New firmware"}],
    },
}  # fmt: skip


def test_n17_13_a_cabinet_sheets_tab_is_its_panels_name(tmp_path: Path) -> None:
    """polish-v07 N17.13: "1 · PSA Cabinet - 001", the sheet number muted, the name cut at 24
    characters with the full name as its title; a sheet with no cabinet keeps "Sheet 5"."""
    snaps = _failed_load(
        tmp_path, ("screens-preview.js",), "#/preview", {"preview_substation": [_M143_PREVIEW]}
    )
    tabs = snaps["open"]["html"].split('role="tablist"')[1].split("</div>")[0]

    assert 'id="tab-preview-psa1" title="PSA Cabinet - 001"' in tabs
    assert (
        '<span class="wp-tab-no">1 ·</span><span class="wp-tab-name">PSA Cabinet - 001</span>'
        in tabs
    )
    assert 'title="Workstation console for the operators"' in tabs
    assert ">Sheet 5</button>" in tabs
    assert "Sheet 1" not in tabs
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert (
        ".wp-tab-no { color: var(--color-text-muted); font-weight: var(--weight-regular); }" in css
    )
    assert (
        ".wp-tab-name { max-width: 24ch; overflow: hidden; text-overflow: ellipsis;"
        " white-space: nowrap; }" in css
    )


def test_l1_21_mark_shows_on_a_rows_hover_or_focus_and_a_marked_row_keeps_its_badge(
    tmp_path: Path,
) -> None:
    snaps = _failed_load(
        tmp_path, ("screens-preview.js",), "#/preview", {"preview_substation": [_M143_PREVIEW]}
    )
    html = snaps["open"]["html"]
    cells = re.findall(r'<td class="wp-mark-cell">(.*?)</td>', html)

    assert len(cells) == 2
    assert '<button class="btn btn--ghost btn--sm wp-mark" data-action="pv-mark"' in cells[0]
    assert 'aria-pressed="false"' in cells[0]
    assert ">Mark</button>" in cells[0]
    assert "badge" not in cells[0]
    assert cells[1].startswith('<span class="badge badge--info">')
    assert "Marked</span>" in cells[1]
    assert 'aria-pressed="true"' in cells[1]
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".wp-mark-cell .wp-mark { opacity: 0; }" in css
    assert (
        ".table tr:hover .wp-mark-cell .wp-mark, .table tr:focus-within .wp-mark-cell .wp-mark"
        " { opacity: 1; }" in css
    )


def test_leaving_a_form_page_with_unsaved_changes_asks_first() -> None:
    """APP-6; editing.md "Leaving with unsaved changes": a link, another substation or project."""
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    form = js[js.index("function draftForm(o)") :]
    for label in (">Keep editing<", ">Discard changes<", "Save and leave<"):
        assert label in form
    assert "Save the changes first?" in form
    # Save and leave is disabled while a field is invalid, and says why
    assert "before you can save." in form
    # the shell holds the route and the substation switch until the dialog answers
    assert "history.replaceState(null, '', was)" in js
    assert "const leaving = (then) =>" in js
    assert "if (leaving(() => switchTo(value))) return;" in js
    # the draft is no longer dropped on a route change
    assert "if (route().a !== o.screen) D.reset()" not in js


def test_the_status_bar_says_unsaved_changes_while_a_save_bar_shows() -> None:
    """APP-6; editing.md "Save bar", components.md "Status bar"."""
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "Unsaved changes</span>" in js
    assert ".status .warn" in (UI_DIR / "styles.css").read_text(encoding="utf-8")


def test_the_first_loose_save_does_not_clear_the_host_it_just_set() -> None:
    """APP-5: add_loose_item sets the host; a host never chosen is not written as null."""
    js = LOOSE.read_text(encoding="utf-8")
    assert "draft.host == null || draft.host === LM.data.host_panel" in js


def test_save_the_parts_also_saves_the_network_inputs() -> None:
    """APP-16: one press saves the picks and the IED count."""
    js = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    start = js[js.index("Bridge.call('start_parts'") :]
    assert "PF.save()" in start[: start.index("}).catch(fail);")]


def test_the_rail_counts_the_panels_from_the_last_layout() -> None:
    """APP-17: the Panels count follows a layout without a reload."""
    assert "App.panelCount = " in (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    assert "App.panelCount()" in (UI_DIR / "ui.js").read_text(encoding="utf-8")


def test_every_engine_check_has_a_name_on_checks_and_build() -> None:
    """APP-13: no raw check ids such as branch_mcb or dc_float."""
    checks = (REPO / "src" / "bomgen" / "checks.py").read_text(encoding="utf-8")
    ids = set(re.findall(r'check="(\w+)"', checks))
    js = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    names = js[js.index("const CHECKS = {") : js.index("};", js.index("const CHECKS = {"))]
    assert ids
    assert [i for i in ids if f"{i}:" not in names] == []
    # Build's list names the device the way the Checks table does (polish-v07 C13)
    assert "i.label || CHECKS[i.check] || i.check, i.label ? '' : i.subject" in js


def _engine_check_ids() -> set[str]:
    """Every check id the engine can write, in any module: the `check=` of a `CheckItem(...)`
    as a string, or as a parameter of a helper whose callers pass the string
    (`_not_above("ac_main", ...)`). A form this cannot read fails here, so a new check
    never slips past by being written another way."""
    ids: set[str] = set()
    for path in sorted((REPO / "src" / "bomgen").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        parent = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        helpers: dict[str, int] = {}  # a helper's name: the position of its `check` parameter
        for call in ast.walk(tree):
            if not (isinstance(call, ast.Call) and getattr(call.func, "id", "") == "CheckItem"):
                continue
            (value,) = [k.value for k in call.keywords if k.arg == "check"]
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                ids.add(value.value)
                continue
            fn: ast.AST = call
            while not isinstance(fn, ast.FunctionDef):
                fn = parent[fn]
            names = [a.arg for a in fn.args.args]
            assert isinstance(value, ast.Name), f"{path.name}: {fn.name}"
            assert value.id in names, f"{path.name}: {fn.name}"
            helpers[fn.name] = names.index(value.id)
        for call in ast.walk(tree):
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
                if call.func.id not in helpers:
                    continue
                arg = call.args[helpers[call.func.id]]
                where = f"{path.name}: {ast.unparse(call)[:60]}"
                assert isinstance(arg, ast.Constant), where
                assert isinstance(arg.value, str), where
                ids.add(arg.value)
    return ids


def test_m182_every_check_the_engine_can_write_has_a_name_on_checks() -> None:
    """Checks and Build show a check by its name in words (docs/ui/states.md section 7),
    never by its id. The older test above sees only `check="..."` in checks.py; this one
    also sees engine/overrides.py and the ids a helper is given (dc_main, ac_main)."""
    ids = _engine_check_ids()
    assert {"override", "dc_main", "ac_main", "design_basis"} <= ids
    js = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    block = js[js.index("const CHECKS = {") : js.index("};", js.index("const CHECKS = {"))]
    named = set(re.findall(r"(\w+): '", block))
    assert sorted(ids - named) == []


def test_device_preview_with_no_panel_files_offers_to_lay_them_out() -> None:
    """APP-15: not called hand-written when there are none."""
    js = (UI_DIR / "screens-device-preview.js").read_text(encoding="utf-8")
    assert "d.panel_files" in js
    assert "No panels laid out yet." in js
    assert "Bridge.call('generate_panels'" in js


def test_add_a_device_and_the_result_card_read_as_english() -> None:
    """APP-18: "3 L1 switches", "Add an RTAC", "Add a KVM", "Add an I/O rack"."""
    panels = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    assert "plural(p.l1_per_side, 'L1 switch')" not in panels
    parts = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    assert "c.label.toLowerCase()" not in parts
    assert "const aName = (label) =>" in parts


def test_project_overview_edits_the_layout_heights_and_marks_them_assumed() -> None:
    """APP-19: waist height and rack start, with the register's Assumed badge and Confirm."""
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "['defaults', 'layout', 'waist_height_mm']" in js
    assert "['defaults', 'layout', 'rack_start_mm']" in js
    assert "p.layoutAssumed" in js
    assert 'data-action="po-confirm"' in js


def _where_to_fix(problems: list[dict[str, object]]) -> list[dict[str, object]]:
    """Runs ui.js's whereToFix on each problem in node, with generated panel n named psa<n>."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    source = js[js.index("  const SETTINGS_TAB") : js.index("  /* A banner's buttons")]
    script = (
        "const App = { generatedPanelId: (n) => 'psa' + n };\n"
        f"{source}\nconsole.log(JSON.stringify({json.dumps(problems)}.map(whereToFix)));"
    )
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)  # type: ignore[no-any-return]


def test_where_to_fix_leads_each_located_problem_to_its_page() -> None:
    """APP-7: one action per problem, labelled with where it goes (the M32 design brief)."""
    sub = "C:\\work\\gis01\\substation.yaml"
    cases: list[tuple[dict[str, object], str, str, str | None]] = [
        (
            {"file": sub, "location": "equipment[4].part_id"},
            "Go to the row",
            "#/parts",
            "p-e.4.part_id",
        ),
        (
            {"file": sub, "location": "network.ied_count"},
            "Go to the field",
            "#/parts",
            "p-n.ied_count",
        ),
        (
            {"file": sub, "location": "spares.port_fraction"},
            "Go to the field",
            "#/parts",
            "p-s.port_fraction",
        ),
        (
            {"file": sub, "location": "generated_panels.options_by_panel[2].aux_socket_a"},
            "Open the panel",
            "#/panels/psa2/options",
            "pe-o.2.aux_socket_a",
        ),
        (
            {"file": sub, "location": "generated_panels.enclosure.h_mm"},
            "Open the panel",
            "#/panels/psa1/enclosure",
            "pe-e.h_mm",
        ),
        (
            {"file": sub, "location": "generated_panels.document"},
            "Open the panel",
            "#/panels/psa1/document",
            "pe-doc",
        ),
        (
            {"file": sub, "location": "generated_panels.cabinet_number"},
            "Open the panel",
            "#/panels/psa1/enclosure",
            "pe-g.cabinet_number",
        ),
        (
            {"file": "/w/gis01/panels/ws.yaml", "location": "devices[0].part_id"},
            "Open the panel",
            "#/panels/ws/devices",
            None,
        ),
        ({"file": sub, "location": "layout.overrides[0]"}, "Open the board", "#/panels", None),
        (
            {"file": sub, "location": "loose_material.items[0].fed_from"},
            "Open loose material",
            "#/loose",
            None,
        ),
        (
            {"file": sub, "location": "constants.t_max_c"},
            "Go to the field",
            "#/settings/constants",
            "st-c_t_max_c",
        ),
        (
            {"file": sub, "location": "output.file_name"},
            "Go to the field",
            "#/settings/output",
            "st-file_name",
        ),
        ({"file": sub, "location": "equipment"}, "Open Parts", "#/parts", None),
        (
            {"file": sub, "location": "something_else", "line": 9},
            "Show the line",
            "#/settings/yaml",
            None,
        ),
        ({"file": "/w/project.yaml", "location": "library"}, "Open the project", "#/project", None),
    ]
    got = _where_to_fix([case[0] for case in cases])
    for (problem, label, hash_, focus), fix in zip(cases, got, strict=True):
        assert (fix["label"], fix["hash"]) == (label, hash_), problem
        assert fix["focus"] == (f'[id="{focus}"]' if focus else None), problem


def test_checks_panels_and_device_preview_use_where_to_fix() -> None:
    """APP-7: Checks' action, and the banner when Panels or Device preview cannot show."""
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "App.whereToFix(p).label" in verify
    assert "App.fix(cache.checks.data.problems[+el.dataset.i])" in verify
    for name in ("screens-panels.js", "screens-device-preview.js"):
        assert "App.fixButtons(d.problems)" in (UI_DIR / name).read_text(encoding="utf-8")


def test_panels_header_has_undo_and_reset_and_rows_open_the_editor() -> None:
    """APP-4 and APP-3: Undo and Reset to automatic stay in the header, disabled with
    nothing to do; list rows and board columns open the panel editor."""
    panels = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    head = panels[panels.index("function headActions(d)") : panels.index("function board(d)")]
    assert 'data-action="pv-undo"' in head
    assert "hist.length && !isBusy() ? '' : 'disabled'" in head  # one history (N9)
    assert 'data-action="pv-reset"' in head
    assert 'href="#/panels/${esc(p.id)}"' in panels
    assert "if (b) return App.panelEditor(b);" in panels
    assert "The panel editor comes with the substation writers." not in panels


def test_g2_panels_shows_the_failure_block_when_the_panels_cannot_be_laid_out(
    tmp_path: Path,
) -> None:
    """Plan G2."""
    snaps = _failed_load(
        tmp_path,
        ("drag.js", "screens-panels.js"),
        "#/panels",
        {"substation_layout": [INTERNAL]},
        ("open", "retry"),
    )
    block = _shows_the_block(snaps, "substation_layout", "Could not lay out the panels")
    assert 'href="#/checks">Open Checks</a>' in block


def test_the_panel_editor_writes_generated_panels_through_the_save_bar() -> None:
    """APP-3: enclosure, document, options (all or one panel) and port plans are drafted and
    saved to substation.yaml; Devices and YAML stay read-only."""
    editor = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "App.draftForm({" in editor
    assert "['generated_panels', 'enclosure', ...f.split('.')]" in editor
    assert "['generated_panels', 'options_by_panel', Number(a), r[0]]" in editor
    assert "['equipment', Number(a), 'port_plan', r[0], Number(r[1]), r[2]]" in editor
    assert "Bridge.call('set_port_plan'" in editor
    assert "Bridge.call('panel_page'" in editor
    assert "Use the shared value" in editor
    assert "Show on Panel layout" in editor
    index = (UI_DIR / "index.html").read_text(encoding="utf-8")
    assert index.index('src="screens-panels.js"') < index.index('src="screens-panel-editor.js"')


def test_hand_written_panels_are_added_edited_and_deleted_in_the_editor() -> None:
    """M32b: Add hand-written panel… asks for the first device; the editor writes the panel's
    own file field by field and the device list as a whole; Delete panel… lists what still
    names the panel and offers Undo."""
    panels = (UI_DIR / "screens-panels.js").read_text(encoding="utf-8")
    assert 'data-action="pv-add-panel"' in panels
    assert "App.partField('ap-part'" in panels
    assert "Bridge.call('add_panel'" in panels
    editor = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "Bridge.call('set_panel_field', S.project.file, S.sub, hPanel" in editor
    assert "Bridge.call('check_panel_field'" in editor
    assert "['devices'], list)" in editor
    assert "Bridge.call('delete_panel'" in editor
    assert "Bridge.call('restore_panel'" in editor
    assert "is still in use" in editor
    assert "Delete the panel instead." in editor  # the last device is not removed


def test_parts_rows_edit_the_l2_link_and_the_rtac_com_ports() -> None:
    """M31: each non-switch row sets its link to the L2 switch; an RTAC row its COM ports."""
    js = PARTS.read_text(encoding="utf-8")
    assert "const LINK = { l2_ports: 'int', l2_speed: 'choice', l2_media: 'choice' };" in js
    assert "if (kind === 'l') return [['equipment', Number(a), b], LINK[b]];" in js
    assert "[['equipment', Number(a), 'port_plan', 'serial_ports'], 'int']" in js
    link = js[js.index("function linkRow(r)") :]
    assert link.index("if (!r.link || !r.part_id) return '';") < link.index("prow-link")
    assert "['10M', '100M', '1G', '10G']" in link
    assert "['MM', 'SM', 'RJ45']" in link
    assert "r.serial_ports == null ? ''" in link  # only an RTAC row has COM ports
    assert "${group('Link to the L2 switch', linkRow(r))}${group('SFPs', sfpRows(r))}" in js
    assert "'eofcl'.includes(k[0])" in js  # the row shows its unsaved mark


def test_settings_yaml_is_checked_by_the_engine_and_applied_to_the_form() -> None:
    """M37 (audit APP-21): components.md "YAML editor"; Apply stays off while an error remains."""
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert "Read-only in the app for now" not in sub
    assert "Bridge.call('check_substation_yaml', S.project.file, S.sub, text, paths)" in sub
    assert "const ready = edited && YT.check && YT.check.text === YT.text && !n;" in sub
    assert "id=\"yt-apply\" ${y.ready ? '' : 'disabled'}>${icon('check')}Apply to form" in sub
    assert "ACTIONS['yt-revert']" in sub
    assert "if (c.other_changes.length) {" in sub  # a change with no Settings field is not applied
    assert "ST.apply(key, typed);" in sub
    assert ".code--edit textarea.src {" in css


def test_library_catalogues_are_edited_as_pending_changes_by_brand() -> None:
    """M36 (APP-20): a catalogue switch, brand tabs, rows in place, Add brand, Make default."""
    js = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    view = js[js.index("function cataloguesView()") :]
    assert "Bridge.call('library_catalogues')" in view
    assert (
        "[['mcb', 'MCBs'], ['aux_contact', 'Aux contacts'], ['terminal_blocks', 'Terminal blocks']"
        in js
    )
    assert "Bridge.call('set_library_catalogue', kind, b.id, sent)" in js
    assert "Bridge.call('add_catalogue_brand', kind, id, name, from)" in js
    assert "Bridge.call('make_default_brand', kind, b.id)" in js
    assert "return;  // a new row is still blank: kept as typed" in js
    edit = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert edit.count("App.cataloguesStale();") == 3  # discard, its Undo, apply
    assert "App.cataloguesStale();" in (UI_DIR / "screens-libcsv.js").read_text(encoding="utf-8")


def test_the_rail_says_parts_is_not_set_up_or_counts_unknown_parts() -> None:
    """APP-24: "Not set up" on a new substation, else the rows whose part is missing."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "noParts() ? `${icon('warn')}Not set up`" in ui
    assert "sp.parts.rows.filter((x) => x.part_id && !x.known).length" in ui
    assert "navItem('#/parts', 'parts', 'Parts', partsTail" in ui


def test_a_generated_panel_edits_the_shared_numbering_patterns() -> None:
    """ALI-5, ALI-13: the cabinet name, number, tag prefix and sheet name patterns."""
    js = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "if (k === 'g') return [['generated_panels', a], 'text'];" in js
    for field in ("cabinet_name", "cabinet_number", "tag_prefix", "sheet_name"):
        assert f"edit('g.{field}'" in js


def test_a_file_changed_on_disk_reloads_or_asks() -> None:
    """APP-25: stamps on blur and focus; reload quietly, or a banner over unsaved changes."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "window.addEventListener('blur'" in ui
    assert "call('file_stamps', before.file)" in ui
    assert "changed on disk. Reloaded." in ui
    assert 'data-action="disk-reload">Reload (lose my changes)' in ui
    assert 'data-action="disk-keep">Keep mine (overwrite the file)' in ui
    for name in ("substation", "panels", "device-preview", "panel-editor", "verify", "loose"):
        assert "App.onDiskChange(" in (UI_DIR / f"screens-{name}.js").read_text("utf-8")


def test_f6_moves_between_regions_and_ctrl_o_opens_a_project() -> None:
    """APP-27: docs/ui/screens.md "Keyboard"."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "e.key === 'F6'" in ui
    assert "['#nav', '#main', '#status']" in ui
    assert "e.key.toLowerCase() === 'o'" in ui
    assert "ACTIONS['open-project']" in ui


def test_home_restores_deleted_projects_and_overview_records_the_library() -> None:
    """APP-26 and APP-28."""
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "Bridge.call('deleted_projects')" in js
    assert "Bridge.call('restore_deleted_project', r.file)" in js
    assert "Restore deleted project…" in js
    assert "Record ${esc(p.library.active)} in this project" in js
    assert "['library', 'version']" in js


def _home_update_banner_line() -> str:
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    return next(line for line in js.splitlines() if "const updateBanner = " in line)


def test_home_offers_the_shipped_library_only_when_python_says_it_is_newer() -> None:
    """M129: the banner says both versions, imports through the usual review and can be
    dismissed for that version; the comparison is Python's (``library_update``)."""
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    lib = (UI_DIR / "screens-library.js").read_text(encoding="utf-8")
    line = _home_update_banner_line()

    assert "Got a device library update?" not in js  # the fixed banner is gone
    assert "Bridge.call('library_update')" in js
    assert "u ? " in line
    assert "This app comes with ${esc(u.name)} ${esc(u.version)}." in line
    assert "Installed: ${esc(u.installed)}." in line
    assert 'data-action="lib-review-package" data-path="${esc(u.file)}">Import…</button>' in line
    assert 'data-action="lib-update-dismiss"' in line
    assert "style=" not in line
    assert "Bridge.call('dismiss_library_update', u.name, u.version)" in js
    assert "ACTIONS['lib-review-package'] = (el) => { IMP.path = el.dataset.path;" in lib
    assert "go('#/library/import'); review(false); };" in lib


def test_home_and_project_say_which_library_a_project_uses_in_words() -> None:
    """M129: Python words the difference (``library.uses``); the screens only show it."""
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")

    assert "uses: row.library.uses" in js
    assert "<td>${esc(r.library.uses || `${r.library.name} ${r.library.builtWith}`)}</td>" in js
    assert '<p class="small lib-uses">${esc(p.library.uses || p.library.note)}</p>' in js
    assert ".lib-uses {" in css
    assert ".home-banner {" in css


# -- plan G9: the Home and Project lists say the readiness Checks gives (states.md 4, 5.4) --


def _g9l_ready(state: str, **counts: int) -> dict[str, Any]:
    zero = {"errors": 0, "failed": 0, "warnings": 0, "skipped": 0}
    return {"state": state, "counts": {**zero, **counts}}


def _g9l_sub(sid: str, readiness: dict[str, Any] | None, errors: int = 0) -> dict[str, Any]:
    return {
        "id": sid,
        "name": sid.upper(),
        "file": f"C:/p/substations/{sid}/substation.yaml",
        "panels": 2,
        "changed": None,
        "errors": errors,
        "readiness": readiness,
    }


def _g9l_project(
    name: str, readiness: dict[str, Any], subs: list[dict[str, Any]], errors: int = 0
) -> dict[str, Any]:
    """A list_projects row, or the open_project page (with `subs`), as Python sends it."""
    level, text = ("bad", f"{errors} errors") if errors else ("ok", "No errors")
    return {
        "id": name,
        "name": name,
        "client": None,
        "folder": "C:/p",
        "file": "C:/p/project.yaml",
        "changed": None,
        "library": {
            "name": "psa-devices",
            "version": "1.27.0",
            "local_file": False,
            "note": None,
            "uses": None,
        },
        "status": {"level": level, "text": text, "errors": errors},
        "substations": subs,
        "readiness": readiness,
    }


def _g9l_status_cells(html: str, column: int) -> list[dict[str, str]]:
    """Each table row's Status cell (the `column`th cell): badge kind, word, icon, sub-line."""
    cells = []
    for row in re.findall(r'<tr class="clickable"[^>]*>(.*?)</tr>', html, re.S):
        cell = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)[column]
        badge = re.search(
            r'<span class="badge badge--(\w+)">(.*?)</span>(?=<span class="cell-sub">|$)',
            cell,
            re.S,
        )
        assert badge, cell
        sub = re.search(r'<span class="cell-sub">(.*?)</span>', cell)
        cells.append(
            {
                "kind": badge.group(1),
                "word": re.sub(r"<[^>]+>", "", badge.group(2)),
                "html": badge.group(2),
                "sub": sub.group(1) if sub else "",
            }
        )
    return cells


def test_g9_home_shows_each_projects_readiness_and_its_count_line(tmp_path: Path) -> None:
    """States.md 5.4: the project's readiness as a state badge, the count line as the sub-line;
    "Library out of date" is no longer a status."""
    rows = [
        _g9l_project("A", _g9l_ready("blocked", errors=2, warnings=1), []),
        _g9l_project("B", _g9l_ready("do_not_issue", failed=3), []),
        _g9l_project("C", {"state": "could_not_run", "counts": None}, []),
        _g9l_project("D", _g9l_ready("partly_checked", skipped=1), []),
        _g9l_project("E", _g9l_ready("ready", warnings=2), []),
        _g9l_project("F", {"state": "no_substations", "counts": None}, []),
    ]
    snaps = _failed_load(
        tmp_path,
        ("screens-projects.js",),
        "#/home",
        {
            "list_projects": [{"ok": True, "data": rows}],
            "deleted_projects": [{"ok": True, "data": []}],
        },
    )

    cells = _g9l_status_cells(snaps["open"]["html"], 5)

    assert [(c["kind"], c["word"], c["sub"]) for c in cells] == [
        ("bad", "Blocked", "2 errors · 1 warning"),
        ("bad", "Do not issue", "3 failed"),
        ("bad", "Checks could not run", ""),
        ("plain", "Partly checked", "1 skipped"),
        ("ok", "Ready", "2 warnings"),
        ("plain", "No substations", ""),
    ]
    icons = [_g9_icon(i) for i in ("error", "error", "error", "info", "check")]
    assert all(i in c["html"] for i, c in zip(icons, cells, strict=False))
    assert "Library out of date" not in (UI_DIR / "screens-projects.js").read_text("utf-8")


def test_g9_project_substations_show_their_readiness_read_again_on_each_visit(
    tmp_path: Path,
) -> None:
    """States.md 5.4: each substation's readiness; one Checks has not answered reads Not checked;
    a substation blocked by the project's files says so. Visiting the page reads them again, and
    an answer that takes more than 300 ms shows Checking… (states.md 4)."""
    subs = [  # the project has 3 errors: 1 in gis01's files, 2 in its own
        _g9l_sub("gis01", _g9l_ready("blocked", errors=3), errors=1),
        _g9l_sub("gis02", _g9l_ready("blocked", errors=2)),
    ]
    page = _g9l_project("Demo", _g9l_ready("blocked", errors=3), subs, errors=3)
    snaps = _failed_load(
        tmp_path,
        ("screens-projects.js",),
        "#/project/substations",
        {"open_project": [{"ok": True, "data": page, "delay": 1500}]},
        ("open", "wait:400", "wait:1500"),  # a tick can take 150 ms on Windows
    )

    before = _g9l_status_cells(snaps["open"]["html"], 3)
    slow = _g9l_status_cells(snaps["wait"]["html"], 3)
    after = _g9l_status_cells(snaps["wait-last"]["html"], 3)

    assert [(c["word"], c["sub"]) for c in before] == [("Not checked", "")]
    assert _g9_icon("help") in before[0]["html"]
    assert [c["word"] for c in slow] == ["Checking…"]
    assert '<span class="spinner" aria-hidden="true"></span>' in slow[0]["html"]
    assert [(c["kind"], c["word"], c["sub"]) for c in after] == [
        ("bad", "Blocked", "3 errors"),
        ("bad", "Blocked", "The project has 3 errors"),
    ]


def test_g9_a_list_says_a_state_in_the_rails_words() -> None:
    """States.md 5.4: "Both lists use the same badge as the rail's Build tail"."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    rail = dict(re.findall(r"(\w+): \['(?:\w*)', '([^']+)', '\w*'\]", ui))
    lists = dict(re.findall(r"(\w+): \['\w+', '\w*', '([^']+)'\]", js))

    assert rail.keys() - {"checking"} <= lists.keys()
    assert all(lists[state] == word for state, word in rail.items() if state != "checking")
    assert lists["no_substations"] == "No substations"
    assert "slowly(PROJECTS)" in js  # Home's re-read on each visit says Checking… as well
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".badge .spinner { width: 12px; height: 12px; }" in css  # the badge's icon size


# M141 on the Project page and Home (polish-v07; the runner is with the Settings rows above)

_M141_NAME = "JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS"


def _m141_project_page(tmp_path: Path, *broken: tuple[str, str]) -> dict[str, Any]:
    """The example's Project page as open_project sends it."""
    api, project = _m141_example(tmp_path, *broken)
    page = api.open_project(project)["data"]
    assert isinstance(page, dict)
    return page


def _m141_project(
    tmp_path: Path, page: dict[str, Any], steps: str, replies: dict[str, Any] | None = None
) -> Any:
    """The Project page and Home, with Settings' script, whose problem line they share."""
    scripts = ("screens-projects.js", "screens-substation.js")  # in index.html's order
    return _m141_run(tmp_path, scripts, {"open_project": page, **(replies or {})}, steps)


def _m141_tab(html: str, tab: str) -> str:
    start = html.index(f'id="tab-project-{tab}"')
    return html[html.rindex("<button", 0, start) : html.index("</button>", start)]


def test_n11_22_the_project_page_lists_each_problem_in_words(tmp_path: Path) -> None:
    """Every problem of the project's files, each as Checks names it: the substation and the
    place, the field's label and the message; a key no screen names keeps its file and line."""
    page = _m141_project_page(
        tmp_path, ("ied_count: 40", "ied_count: lots"), ("+", "not_a_field: 1\n")
    )
    (typo,) = [p for p in page["problems"] if p["location"] == "not_a_field"]

    html = _m141_project(tmp_path, page, "out(await visit('#/project/info'));")

    assert "<b>2 errors in the project files.</b>" in html
    assert "<li>GIS Substation, Parts · Field IEDs: " in html
    assert f"<li>GIS Substation, substation.yaml, line {typo['line']}: not_a_field: " in html
    assert 'class="mono small"' not in html


def test_n11_18_l1_20_overview_names_each_spare_as_parts_does(tmp_path: Path) -> None:
    html = _m141_project(
        tmp_path, _m141_project_page(tmp_path), "out(await visit('#/project/info'));"
    )

    labels = re.findall(r'<label for="po-\w+">([^<]+)</label>', html)
    assert {
        "Ports kept free on each switch",
        "Spare SFPs on each L1 switch",
        "Spare DC branches per feed",
        "Spare AC branches",
        "Rack space kept free",
        "Spare terminals on each wiring strip",
    } <= set(labels)
    assert "Added to each wiring strip, rounded up.</span>" in html  # N11.18: no ADR number
    assert "ADR" not in html


def test_n17_7_a_project_tab_with_unsaved_or_refused_values_is_marked(tmp_path: Path) -> None:
    """As Settings marks its tabs: a warning dot and "(N unsaved)", a red dot and "(N to fix)"
    once a value is refused, and the tab's title says it in words."""
    steps = """
    await visit('#/project/info');
    const clean = main();
    await change('po-client', 'Saudi Aramco');
    const one = main();
    await change('po-power_margin', 'lots');
    const bad = main();
    await change('rg-d0_rev', '03');
    out([clean, one, bad, main()]);
    """
    clean, one, bad, register = _m141_project(tmp_path, _m141_project_page(tmp_path), steps)

    assert "dot" not in _m141_tab(clean, "info")
    assert _m141_tab(one, "info").endswith(
        '>Overview <span class="dot dot--warn" aria-hidden="true"></span>'
        '<span class="sr-only">(1 unsaved)</span>'
    )
    assert 'title="1 unsaved change in Overview"' in _m141_tab(one, "info")
    assert _m141_tab(bad, "info").endswith(
        '<span class="dot dot--bad" aria-hidden="true"></span>'
        '<span class="sr-only">(1 to fix)</span>'
    )
    assert 'title="1 value to fix in Overview"' in _m141_tab(bad, "info")
    assert 'title="1 unsaved change in Documents"' in _m141_tab(register, "documents")
    assert '<span class="sr-only">(1 unsaved)</span>' in _m141_tab(register, "documents")


def test_n11_23_n17_11_a_substation_row_has_open_and_a_row_menu(tmp_path: Path) -> None:
    """components.md "Row menu": Open stays; the rest is behind "⋯"; ↑ ↓ move (and wrap), Esc
    closes and gives the focus back to the button. No folder under the name (N11.23)."""
    steps = """
    const closed = await visit('#/project/substations');
    T.focused.splice(0);  // the page's heading, given the focus on arrival
    App.ACTIONS['row-menu']({ id: 'sm-more-gis01', dataset: {} }); await tick();
    const open = main(), opened = T.focused.splice(0);
    key('ArrowDown', { id: 'sm-more-gis01-item-0' });
    key('ArrowUp', { id: 'sm-more-gis01-item-0' });
    const moved = T.focused.splice(0);
    key('Escape', { id: 'sm-more-gis01-item-1' }); await tick();
    out([closed, open, opened, moved, main(), T.focused.splice(0)]);
    """
    closed, opened_html, opened, moved, after, back = _m141_project(
        tmp_path, _m141_project_page(tmp_path), steps
    )

    assert 'class="cell-sub mono"' not in closed  # N11.23
    assert "Rename…" not in closed
    assert '<th class="pr-w-150"><span class="sr-only">Actions</span></th>' in closed
    assert (
        '<button class="btn btn--ghost btn--icon btn--sm" id="sm-more-gis01" data-action="row-menu"'
        ' aria-haspopup="menu" aria-expanded="false" aria-label="More for GIS Substation">'
    ) in closed
    assert 'aria-expanded="true"' in opened_html
    menu = opened_html[opened_html.index('role="menu"') :]
    items = re.findall(
        r'<button role="menuitem" id="sm-more-gis01-item-(\d)"([^>]*)>(.*?)</button>', menu
    )
    assert [(n, re.sub(r"<[^>]+>", "", label)) for n, _, label in items] == [
        ("0", "Rename…"),
        ("1", "Create from this…"),
        ("2", "Delete…"),
    ]
    assert 'class="danger"' in items[2][1]
    assert menu.index("<hr>") < menu.index('id="sm-more-gis01-item-2"')
    assert opened == ["sm-more-gis01-item-0"]
    assert moved == ["sm-more-gis01-item-1", "sm-more-gis01-item-2"]
    assert 'role="menu"' not in after
    assert back == ["sm-more-gis01"]


def test_n17_11_enter_on_a_button_in_a_row_is_the_button_s_not_the_row_s(tmp_path: Path) -> None:
    """Enter on Open, "⋯" or a menu item must not open the substation instead."""
    steps = """
    const clicks = [], row = { click() { clicks.push('row'); } };
    row.closest = () => row;
    key('Enter', { closest: () => row });
    key('Enter', row);
    out(clicks);
    """
    assert _m141_project(tmp_path, {}, steps) == ["row"]


# -- M157: polish-v07 N17.12, one row menu for the app (components.md "Row menu") ---------------

# Steps' helpers: `open(id)` runs a "⋯" button's action, `click(t)` sends a click to the page,
# `target(action)` is a button with that action, `button(id)` a "⋯" button and `elsewhere` any
# other spot. An element
# drawn with `disabled` is disabled, as the browser has it.
_M157_STEPS = r"""
const byId = document.getElementById;
document.getElementById = (id) => {
  const el = byId(id);
  if (el && new RegExp(`id="${id}"[^>]*? disabled`).test(main())) el.disabled = true;
  return el;
};
const open = async (id) => { App.ACTIONS['row-menu']({ id, dataset: {} }); await tick(); };
const click = async (target) => {
  (T.docL.click || []).forEach((f) => f({ target })); await tick();
};
const target = (action, id = '') => ({ id, tagName: 'BUTTON', dataset: { action },
  closest(sel) {
    return sel === '[data-action]' || sel === `[data-action="${action}"]` ? this : null;
  } });
const button = (id) => target('row-menu', id);
const elsewhere = { tagName: 'DIV', dataset: {}, closest: () => null };
const menus = () => (main().match(/role="menu"/g) || []).length;
"""


def _m157_parts(tmp_path: Path, steps: str) -> Any:
    """The Parts page of the example drawn in node, with `_M157_STEPS`' helpers."""
    page = _m141_parts_page(tmp_path)
    scripts = (
        "picker.js",
        "screens-substation.js",
        "screens-parts.js",
        "drag.js",
        "screens-panels.js",
    )
    return _m141_run(tmp_path, scripts, {"parts_page": page}, _M157_STEPS + steps)


def _m157_menu(html: str, button: str) -> str:
    """The open menu of the "⋯" button `button`."""
    start = html.index(f'id="{button}-menu"')
    return html[html.rindex("<div", 0, start) : html.index("</div>", start)]


def test_n17_12_parts_and_the_substation_rows_use_one_row_menu() -> None:
    """One helper in the shell draws the "⋯" button and its menu and takes its keys; neither
    screen keeps its own menu state, keys or listeners."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "function rowMenu(id, label, items, off) {" in ui
    assert ", rowMenu, " in ui[ui.index("window.App = {") :]
    parts = PARTS.read_text(encoding="utf-8")
    projects = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "App.rowMenu(`pp-more-${r.index}`, `More for ${r.label}`, [" in parts
    assert "App.rowMenu(`sm-more-${s.id}`, `More for ${s.name}`, [" in projects
    for gone in ("UI.menu", "pp-menu", 'role="menu"><button role="menuitem" data-action="pp-move'):
        assert gone not in parts, gone
    for gone in ("const SM = ", "smClose", "SM_ITEMS", "sm-menu", "sm-item-"):
        assert gone not in projects, gone


def test_n17_12_a_parts_row_menu_keeps_its_items_order_and_words(tmp_path: Path) -> None:
    """Move up (off on the first row), Move down (off on the last), a rule and Remove in danger
    colour; a row the sizing makes has no Remove. Opening puts the focus on the first item that
    is on; the "⋯" button stays on while the page has unsaved changes (plan N10, M165)."""
    steps = """
    const closed = await visit('#/parts');
    T.focused.splice(0);
    await open('pp-more-0');
    const first = main(), focused = T.focused.splice(0);
    await open('pp-more-1');
    const sized = main();
    await open('pp-more-8');
    const last = main();
    await change('p-e.0.qty', '3');
    out([closed, first, focused, sized, last, main()]);
    """
    closed, first, focused, sized, last, dirty = _m157_parts(tmp_path, steps)

    assert (
        '<button class="btn btn--ghost btn--icon btn--sm" id="pp-more-0" data-action="row-menu"'
        ' aria-haspopup="menu" aria-expanded="false" aria-label="More for Fibre patch panel">'
    ) in closed
    assert 'role="menu"' not in closed
    assert 'id="pp-more-0" data-action="row-menu" aria-haspopup="menu" aria-expanded="true"' in (
        first
    )
    menu = _m157_menu(first, "pp-more-0")
    assert 'aria-label="More for Fibre patch panel"' in menu
    assert re.sub(r"<svg.*?</svg>", "", menu[menu.index("<button") :]) == (
        '<button role="menuitem" id="pp-more-0-item-0" data-action="pp-move" data-i="0"'
        ' data-d="-1" aria-keyshortcuts="Alt+ArrowUp" disabled>Move up'
        '<kbd class="kbd menu-key">Alt+↑</kbd></button>'  # the key that does the same (M190)
        '<button role="menuitem" id="pp-more-0-item-1" data-action="pp-move" data-i="0"'
        ' data-d="1" aria-keyshortcuts="Alt+ArrowDown">Move down'
        '<kbd class="kbd menu-key">Alt+↓</kbd></button><hr>'
        '<button role="menuitem" id="pp-more-0-item-2" class="danger" data-action="pp-remove"'
        ' data-i="0">Remove</button>'
    )
    assert focused == ["pp-more-0-item-1"]  # Move up is off on the first row
    menu = _m157_menu(sized, "pp-more-1")
    assert "Remove" not in menu
    assert "<hr>" not in menu
    assert 'data-d="1" aria-keyshortcuts="Alt+ArrowDown" disabled>Move down<kbd' in _m157_menu(
        last, "pp-more-8"
    )
    assert (  # a draft leaves the button on and its menu open (plan N10)
        'id="pp-more-8" data-action="row-menu" aria-haspopup="menu" aria-expanded="true"'
        ' aria-label="More for I/O rack">'
    ) in dirty
    assert "Save or discard the changes first" not in dirty


def test_n17_12_arrows_wrap_home_and_end_jump_and_an_off_item_is_skipped(tmp_path: Path) -> None:
    steps = """
    await visit('#/parts');
    await open('pp-more-0');
    T.focused.splice(0);
    const moves = [['ArrowDown', 1], ['ArrowDown', 2], ['ArrowUp', 1], ['End', 1], ['Home', 2],
      ['Tab', 1]];
    for (const [k, at] of moves) key(k, { id: `pp-more-0-item-${at}` });
    out(T.focused.splice(0));
    """
    assert _m157_parts(tmp_path, steps) == [
        "pp-more-0-item-2",
        "pp-more-0-item-1",
        "pp-more-0-item-2",
        "pp-more-0-item-2",
        "pp-more-0-item-1",
    ]


def test_n17_12_esc_closes_the_menu_and_gives_the_focus_back(tmp_path: Path) -> None:
    """From an item or from the "⋯" button; Esc anywhere else leaves the menu as it is."""
    steps = """
    await visit('#/parts');
    await open('pp-more-0');
    key('Escape', { id: 'p-e.0.qty' }); await tick();
    const kept = menus();
    T.focused.splice(0);
    key('Escape', { id: 'pp-more-0-item-1' }); await tick();
    const fromItem = [menus(), T.focused.splice(0)];
    await open('pp-more-0');
    T.focused.splice(0);
    key('Escape', { id: 'pp-more-0' }); await tick();
    out([kept, fromItem, [menus(), T.focused.splice(0)], main().includes('aria-expanded="true"')]);
    """
    kept, from_item, from_button, expanded = _m157_parts(tmp_path, steps)

    assert kept == 1
    assert from_item == [0, ["pp-more-0"]]
    assert from_button == [0, ["pp-more-0"]]
    assert expanded is False


def test_n17_12_only_one_menu_is_open(tmp_path: Path) -> None:
    """Another row's "⋯" closes the first; on Parts it also closes Add a device, and Add a device
    closes a row menu. Pressing the open menu's "⋯" again closes it."""
    steps = """
    await visit('#/parts');
    await open('pp-more-0');
    await click(button('pp-more-3'));
    const other = [menus(), main().includes('id="pp-more-3-menu"')];
    await click(button('pp-more-3'));
    const again = menus();
    await click(target('pp-add'));
    const add = [menus(), main().includes('prow-add-menu')];
    await click(button('pp-more-2'));
    const fromAdd = [menus(), main().includes('id="pp-more-2-menu"')];
    await click(target('pp-add'));
    out([other, again, add, fromAdd, [menus(), main().includes('prow-add-menu')]]);
    """
    other, again, add, from_add, add_again = _m157_parts(tmp_path, steps)

    assert other == [1, True]
    assert again == 0
    assert add == [1, True]
    assert from_add == [1, True]
    assert add_again == [1, True]


def test_n17_12_a_click_elsewhere_a_scroll_or_leaving_the_screen_closes_it(tmp_path: Path) -> None:
    steps = """
    await visit('#/parts');
    await open('pp-more-0');
    (T.docL.scroll || []).forEach((f) => f({ target: T.els.main })); await tick();
    const still = menus();
    T.els.main.scrollTop = 120;
    (T.docL.scroll || []).forEach((f) => f({ target: T.els.main })); await tick();
    const scrolled = menus();
    await open('pp-more-0');
    await click(elsewhere);
    const clicked = menus();
    await open('pp-more-0');
    await visit('#/settings');
    await visit('#/parts');
    out([still, scrolled, clicked, menus()]);
    """
    assert _m157_parts(tmp_path, steps) == [1, 0, 0, 0]


def test_n17_12_the_menu_still_works_after_the_page_redraws(tmp_path: Path) -> None:
    """A save redraws the page (G5 keeps the focus by its element's id): the menu stays open,
    its item keeps the focus, and the keys still move it."""
    steps = """
    await visit('#/parts');
    await open('pp-more-0');
    T.focused.splice(0);
    App.render(); await tick();
    const kept = [menus(), T.focused.splice(0)];
    key('ArrowDown', { id: 'pp-more-0-item-1' });
    out([kept, T.focused.splice(0)]);
    """
    assert _m157_parts(tmp_path, steps) == [[1, ["pp-more-0-item-1"]], ["pp-more-0-item-2"]]


def test_n17_12_the_menu_listeners_do_nothing_while_no_menu_is_open(tmp_path: Path) -> None:
    """A key, a click or a scroll on any screen while no menu is open: nothing is drawn, focused
    or held back (a board key once deleted a unit from other screens for want of this check)."""
    steps = """
    await visit('#/parts');
    T.els.main.innerHTML = 'not drawn again';
    T.focused.splice(0);
    let held = 0;
    for (const k of ['Escape', 'ArrowDown', 'Home', 'End']) {
      (T.docL.keydown || []).forEach((f) => f({ key: k, target: { id: 'pp-more-0-item-0' },
        preventDefault() { held += 1; } }));
    }
    await click(elsewhere);
    T.els.main.scrollTop = 300;
    (T.docL.scroll || []).forEach((f) => f({ target: T.els.main })); await tick();
    out([main(), T.focused.splice(0), held]);
    """
    assert _m157_parts(tmp_path, steps) == ["not drawn again", [], 0]


def test_n17_12_an_item_can_be_off_with_its_reason(tmp_path: Path) -> None:
    """The reason is the item's title and a muted line in it, as Add a device has it."""
    steps = """
    await visit('#/parts');
    await open('t-more');
    out(App.rowMenu('t-more', 'More for <X>', [{ text: 'Merge', action: 't-merge',
      disabled: 'Only one panel.' }]));
    """
    html = _m157_parts(tmp_path, steps)

    assert 'aria-label="More for &lt;X&gt;"' in html
    assert (
        '<button role="menuitem" id="t-more-item-0" data-action="t-merge" disabled'
        ' title="Only one panel.">Merge<span class="muted small">Only one panel.</span></button>'
    ) in html


def test_m190_a_row_menu_item_shows_the_key_that_does_the_same(tmp_path: Path) -> None:
    """Plan Q178 (2) (a): an item with a key shows it at its right end and names it to assistive
    technology; an item without one is drawn as before."""
    steps = """
    await visit('#/parts');
    await open('t-more');
    out(App.rowMenu('t-more', 'More for X', [
      { text: 'Move up', action: 't-up', key: 'Alt+\\u2191' },
      { text: 'Move down', action: 't-down', key: 'Alt+\\u2193', disabled: true },
      { text: 'Remove', action: 't-remove' }]));
    """
    html = _m157_parts(tmp_path, steps)

    assert (
        '<button role="menuitem" id="t-more-item-0" data-action="t-up"'
        ' aria-keyshortcuts="Alt+ArrowUp">Move up<kbd class="kbd menu-key">Alt+↑</kbd></button>'
    ) in html
    assert (
        '<button role="menuitem" id="t-more-item-1" data-action="t-down"'
        ' aria-keyshortcuts="Alt+ArrowDown" disabled>Move down'
        '<kbd class="kbd menu-key">Alt+↓</kbd></button>'
    ) in html
    assert (
        '<button role="menuitem" id="t-more-item-2" data-action="t-remove">Remove</button>' in html
    )
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".menu .menu-key { margin-left: auto; }" in css


def test_m190_the_parts_row_menu_names_the_keys_that_move_a_row() -> None:
    parts = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    assert "{ text: 'Move up', action: 'pp-move', key: 'Alt+↑'," in parts
    assert "{ text: 'Move down', action: 'pp-move', key: 'Alt+↓'," in parts


# -- M165: plan N10, Parts rows (editing.md "Parts rows: focus and unsaved changes";
# components.md "Part row"): one focused row shows its details; add, remove and move write at
# once and keep the unsaved draft on its row ---------------------------------------------------

# Steps' helpers on top of _M157_STEPS: `sum(i)` is row i's summary button, `inDetails(i)` a
# control in row i's details, `press(i)` a pointer press on a field of row i.
_M165_STEPS = r"""
const sum = (i) => ({ id: `pp-sum-${i}`, dataset: { i: String(i) },
  closest(sel) { return sel === '.prow-sum' ? this : null; } });
const inDetails = (i) => ({ id: 'x', dataset: {},
  closest(sel) { return sel === '.prow-details' ? { id: `prow-d-${i}` } : null; } });
const press = async (i) => {
  const row = { id: `prow-${i}`, dataset: { row: String(i) } };
  const target = { id: `p-e.${i}.ordering_code`, dataset: {},
    closest(sel) { return sel === '.prow[data-row]' ? row : null; } };
  (T.docL.pointerdown || []).forEach((f) => f({ target }));
  (T.docL.pointerup || []).forEach((f) => f({ target })); await tick();
};
const altKey = (k, target) => (T.docL.keydown || []).forEach((f) => f({ key: k, altKey: true,
  target, preventDefault() {} }));
const toasts = () => T.toasts.splice(0).map((t) => t.replace(/<[^>]+>/g, ''));
"""


def _m165_parts(tmp_path: Path, steps: str) -> Any:
    """The example's Parts page in node. `move_equipment` answers the page with the External
    switch (row 3) moved down; `remove_equipment` answers the removal of the Gateway (row 4),
    and `REPLIES.m165_gone` holds the Parts page after it (set it as `parts_page` first)."""
    api, project = _m141_example(tmp_path)
    page = api.parts_page(project, "gis01")["data"]
    moved = api.move_equipment(project, "gis01", 3, 4)["data"]
    api.move_equipment(project, "gis01", 4, 3)
    removed = api.remove_equipment(project, "gis01", 4)["data"]
    gone = api.parts_page(project, "gis01")["data"]
    replies = {
        "parts_page": page,
        "move_equipment": moved,
        "remove_equipment": removed,
        "m165_gone": gone,
    }
    scripts = (
        "picker.js",
        "screens-substation.js",
        "screens-parts.js",
        "drag.js",
        "screens-panels.js",
        "screens-device-preview.js",
    )
    return _m141_run(tmp_path, scripts, replies, _M157_STEPS + _M165_STEPS + steps)


def test_n10_a_parts_row_at_rest_is_its_summary_and_its_three_fields(tmp_path: Path) -> None:
    """At rest a row holds five controls: the summary button, the part, the part number, the
    quantity and the row menu. Everything else waits in the focused row's details."""
    html = _m165_parts(tmp_path, "out(await visit('#/parts'));")

    assert 'class="prow-details"' not in html
    assert html.count('class="prow-sum"') == 9
    assert html.count('data-action="pp-toggle"') == 9
    gateway = html[html.index('id="prow-4"') : html.index('id="prow-5"')]
    assert (
        '<button type="button" class="prow-sum" id="pp-sum-4" data-action="pp-toggle" data-i="4"'
        ' aria-expanded="false" aria-controls="prow-d-4" aria-describedby="prow-m-4"'
        ' aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown"'
        ' aria-label="Gateway: 3 U, 73 W, 125 V DC, A and B">'
    ) in gateway
    assert '<span class="prow-facts">3 U · 73 W · 125 V DC · A and B</span>' in gateway
    for at_rest in ("p-e.4.ordering_code", "p-e.4.qty", "pp-more-4"):
        assert f'id="{at_rest}"' in gateway, at_rest
    for in_details in ("p-e.4.redundant", "p-l.4.l2_ports", "p-e.4.priority"):
        assert f'id="{in_details}"' not in html, in_details
    assert 'id="p-e.1.cable_manager"' not in html  # the L2 switch's switch is in Options
    assert 'data-action="pp-edit"' not in html.split('class="prows"')[1].split("</section>")[0]
    sized = html[html.index('id="prow-2"') : html.index('id="prow-3"')]
    assert '<span class="prow-facts">1 U · 77 W · 125 V DC · A and B</span>' in sized
    assert "Sized</span>" in sized


def test_n10_the_summary_opens_one_row_and_closes_the_one_that_was_open(tmp_path: Path) -> None:
    steps = """
    await visit('#/parts');
    T.focused.splice(0);
    await act('pp-toggle', { i: '4' });
    const one = main(), focused = [T.focused.splice(0).pop()];
    await act('pp-toggle', { i: '3' });
    const two = main();
    focused.push(T.focused.splice(0).pop());
    await act('pp-toggle', { i: '3' });
    focused.push(T.focused.splice(0).pop());
    out([one, two, main(), focused]);
    """
    one, two, none, focused = _m165_parts(tmp_path, steps)

    assert one.count('class="prow-details"') == 1
    assert (
        '<div class="prow-details" id="prow-d-4" role="group" aria-label="Details of Gateway">'
    ) in one
    assert 'id="pp-sum-4" data-action="pp-toggle" data-i="4" aria-expanded="true"' in one
    assert 'class="prow is-open" id="prow-4"' in one
    details = one[one.index('id="prow-d-4"') :]
    groups = re.findall(r'<div class="pd-group" role="group" aria-label="([^"]+)">', details)
    assert groups == ["Data", "Options", "Placement", "Link to the L2 switch", "BOM text"]
    for control in ("p-e.4.redundant", "p-l.4.l2_ports", "p-e.4.alarm_on_branch_mcb"):
        assert f'id="{control}"' in details, control
    assert 'data-action="pp-edit" data-key="o.4.unit_power_w"' in details
    assert 'id="prow-d-3"' in two
    assert 'id="prow-d-4"' not in two
    assert 'class="prow-details"' not in none
    assert focused == ["pp-sum-4", "pp-sum-3", "pp-sum-3"]  # the focus stays on the button


def test_n10_a_press_in_a_row_focuses_it_and_tab_does_not(tmp_path: Path) -> None:
    """Q135 (3) (a): only a press (or Enter and Space on the summary) opens a row; the
    focus moving into a field does not."""
    steps = """
    await visit('#/parts');
    const row = { id: 'prow-6', dataset: { row: '6' } };
    (T.docL.focusin || []).forEach((f) => f({ target: { id: 'p-e.6.qty', dataset: {},
      closest: (s) => (s === '.prow[data-row]' ? row : null) } }));
    await tick();
    const tabbed = main().includes('class="prow-details"');
    await press(6);
    const pressed = main();
    await press(6);
    out([tabbed, pressed, main()]);
    """
    tabbed, pressed, again = _m165_parts(tmp_path, steps)

    assert tabbed is False
    assert 'id="prow-d-6"' in pressed
    assert 'id="prow-d-6"' in again  # a press inside the focused row never closes it


def test_n10_the_summary_keys_move_the_focus_and_alt_moves_the_row(tmp_path: Path) -> None:
    steps = """
    await visit('#/parts');
    T.focused.splice(0);
    for (const k of ['ArrowDown', 'ArrowUp', 'Home', 'End']) key(k, sum(4));
    key('ArrowUp', sum(0));
    const moves = T.focused.splice(0), opened = main().includes('class="prow-details"');
    altKey('ArrowDown', sum(3)); await tick();
    const calls = T.calls.splice(0);
    await act('pp-toggle', { i: '4' });
    T.focused.splice(0);
    key('Escape', inDetails(4)); await tick();
    out([moves, opened, calls, T.focused.splice(0), main().includes('id="prow-d-')]);
    """
    moves, opened, calls, back, still_open = _m165_parts(tmp_path, steps)

    assert moves == ["pp-sum-5", "pp-sum-3", "pp-sum-0", "pp-sum-8", "pp-sum-0"]
    assert opened is False  # the arrows open nothing
    assert "move_equipment" in calls
    assert back == ["pp-sum-4"]  # Esc in the details goes back to the summary
    assert still_open is True  # and the row stays open


def test_n10_a_row_reached_by_its_id_from_another_screen_opens_and_takes_the_focus(
    tmp_path: Path,
) -> None:
    """M176: the Library's Where used (M168) and Panel layout open #/parts/<row id>. The shell
    puts the focus on the heading of a screen just opened, and the page loads after it; the
    row still opens and its part field takes the focus (editing.md: "Script moves focus to a
    field in that row, and the row opens"). The hash loses the id at once, as the browser's
    history.replaceState does."""
    steps = """
    history.replaceState = (_s, _t, hash) => { location.hash = hash; };
    const own = document.getElementById;  // the stand-in finds no id with a dot in it
    document.getElementById = (id) => own(id)
      || (main().includes(`id="${id}"`) ? focusable(id) : null);
    await visit('#/parts/gw');
    const landed = [T.focused.splice(0), main().includes('id="prow-d-4"'), location.hash];
    await act('pp-toggle', { i: '4' });
    App.render(); await tick();
    out([...landed, main().includes('id="prow-d-4"')]);
    """
    focused, opened, hash, reopened = _m165_parts(tmp_path, steps)

    assert reopened is False  # it opens once: the row can be closed again
    # the heading first, then the row's part, which each redraw while the page loads keeps
    assert focused[0] == "h1"
    assert set(focused[1:]) == {"p-e.4.part_id"}
    assert opened is True
    assert hash == "#/parts"


def test_q178_a_row_off_the_station_supply_shows_the_mark_at_rest(tmp_path: Path) -> None:
    """Plan Q178 (3) (a), components.md "Part row": the API's supply_note as an attention mark
    on the summary line, its sentence the badge's title; no other row of the example has one."""
    overridden = (
        "    l2_ports: 1  # ASSUMED\n",
        "    l2_ports: 1\n    overrides: { voltage_v: 24 }\n",
    )
    page = _m141_parts_page(tmp_path, overridden)
    scripts = (
        "picker.js",
        "screens-substation.js",
        "screens-parts.js",
        "drag.js",
        "screens-panels.js",
    )
    html: str = _m141_run(tmp_path, scripts, {"parts_page": page}, "out(await visit('#/parts'));")

    def marks(i: int) -> str:
        start = html.index(f'id="prow-m-{i}"')
        return html[start : html.index(f'id="pp-more-{i}"', start)]

    assert [i for i in range(9) if "supply" in marks(i)] == [4]
    assert re.match(
        r'id="prow-m-4"><span title="SEL SEL-3555 takes 24 V DC; the station supply is 125 V DC">'
        r'<span class="badge badge--warn"><svg[^>]*>.*?</svg>24 V DC supply</span></span>',
        marks(4),
        re.S,
    )


def test_m183_the_open_rows_data_group_gives_the_supply_reason(tmp_path: Path) -> None:
    """components.md "Part row", "Where things live": the mark at rest, the reason line in
    Data, from the same supply_note; a row on the station's supply has no line."""
    overridden = (
        "    l2_ports: 1  # ASSUMED\n",
        "    l2_ports: 1\n    overrides: { voltage_v: 24 }\n",
    )
    page = _m141_parts_page(tmp_path, overridden)
    scripts = (
        "picker.js",
        "screens-substation.js",
        "screens-parts.js",
        "drag.js",
        "screens-panels.js",
    )
    steps = """
    await visit('#/parts');
    await act('pp-toggle', { i: '4' }); const gw = main();
    await act('pp-toggle', { i: '3' }); out([gw, main()]);
    """
    gateway, switch = _m141_run(tmp_path, scripts, {"parts_page": page}, steps)

    def data(html: str) -> str:
        start = html.index('aria-label="Data"')
        return html[start : html.index('class="pd-group"', start)]

    assert re.search(
        r'<div class="prow-reason muted small" id="pp-supply-4"><svg[^>]*>.*?</svg>'
        r"<span>SEL SEL-3555 takes 24 V DC; the station supply is 125 V DC\. Checks warns\."
        r"</span></div>",
        data(gateway),
        re.S,
    )
    assert "pp-supply-" not in data(switch)
    # a part outside a stated design voltage fails the check: the line says so, with its icon
    assert "sn.kind === 'bad' ? 'Checks fails it.' : 'Checks warns.'" in PARTS.read_text("utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".prow-reason { display: flex; gap: 6px;" in css  # the icon apart from the words


def test_n10_structural_actions_are_on_while_a_value_is_unsaved(tmp_path: Path) -> None:
    """UI 17: no "Save or discard the changes first" on the row menu, Add a device, the
    IED schedule, the external links, accessories or Pin; Show panel layout stays off."""
    steps = """
    await visit('#/parts');
    await change('p-e.4.qty', '2');
    await act('pp-toggle', { i: '7' });
    out(main());
    """
    html = _m165_parts(tmp_path, steps)

    assert "Save or discard the changes first" not in html
    assert 'id="pp-more-4" data-action="row-menu" aria-haspopup="menu" aria-expanded="false"' in (
        html
    )
    assert 'data-action="pp-add" aria-haspopup="menu" aria-expanded="false">' in html
    assert 'data-action="pp-xl-add">' in html
    assert 'disabled title="Save your changes first."' in html  # Show panel layout
    gateway = html[html.index('id="prow-4"') : html.index('id="prow-5"')]
    assert '<span class="chg-dot" aria-hidden="true"></span>' in gateway
    assert '<span class="prow-unsaved small">1 unsaved</span>' in gateway
    assert 'class="prow-details"' not in gateway  # a draft does not open its row


def test_n10_a_move_keeps_the_draft_on_its_row(tmp_path: Path) -> None:
    steps = """
    await visit('#/parts');
    await change('p-e.4.qty', '2');
    T.focused.splice(0);
    await act('pp-move', { i: '3', d: '1' });
    out([main(), toasts(), T.focused.splice(0)]);
    """
    html, said, focused = _m165_parts(tmp_path, steps)

    assert 'id="p-e.3.qty" value="2"' in html  # the Gateway is row 3 now
    assert 'id="p-e.4.qty" value="1"' in html
    assert "1 unsaved change" in html  # the save bar
    assert said == ["Moved External switch down. Your 1 unsaved change is kept.Undo"]
    assert focused[-1] == "pp-sum-4"  # the moved row's summary


def test_n10_a_remove_takes_its_rows_draft_and_keeps_the_others(tmp_path: Path) -> None:
    steps = """
    await visit('#/parts');
    await change('p-e.4.qty', '2');
    await change('p-e.7.qty', '3');
    REPLIES.parts_page = REPLIES.m165_gone;
    T.focused.splice(0);
    await act('pp-remove', { i: '4' });
    out([main(), toasts(), T.focused.splice(0)]);
    """
    html, said, focused = _m165_parts(tmp_path, steps)

    assert 'id="p-e.6.qty" value="3"' in html  # the RTAC moved up one
    assert re.findall(r'id="p-e\.\d+\.qty" value="2"', html) == []
    assert "<b>1 unsaved change</b>" in html
    assert said == ["Removed Gateway and its 1 unsaved change.Undo"]
    assert focused[-1] == "pp-sum-4"  # the next row's summary


def test_n10_discard_after_a_move_says_the_rows_stay(tmp_path: Path) -> None:
    steps = """
    await visit('#/parts');
    await change('p-e.4.qty', '2');
    await act('pp-move', { i: '3', d: '1' });
    toasts();
    await act('p-discard');
    const after = toasts();
    await change('p-e.4.qty', '2');
    await act('p-discard');
    out([after, toasts(), main().includes('class="savebar')]);
    """
    after, plain, bar = _m165_parts(tmp_path, steps)

    assert after == ["Changes discarded. Rows you moved, added or removed stay as they are."]
    assert plain == ["Changes discarded"]
    assert bar is False


def test_n10_a_fix_and_the_save_bar_open_the_row_their_field_is_in(tmp_path: Path) -> None:
    """Checks' "Go to the row" lands on the L2 link of a closed row; the save bar's "needs
    fixing" opens the row of the first refused value. A closed row with an error shows it."""
    steps = """
    await visit('#/parts');
    App.fix({ file: 'C:/p/substations/gis01/substation.yaml', location: 'equipment[4].l2_ports' });
    await tick();
    const fixed = main();
    await act('pp-toggle', { i: '4' });
    await change('p-l.7.l2_ports', 'many');
    const marked = main();
    await act('p-first-bad');
    out([fixed, marked, main()]);
    """
    fixed, marked, opened = _m165_parts(tmp_path, steps)

    assert 'id="prow-d-4"' in fixed
    assert 'id="p-l.4.l2_ports"' in fixed
    rtac = marked[marked.index('id="prow-7"') : marked.index('id="prow-8"')]
    assert '<div class="prow is-bad" id="prow-7"' in marked
    assert "Link to the L2 switch: enter a number</span>" in rtac
    assert 'id="prow-d-7"' in opened  # the field's focus is seen in Edge: node finds no dotted id


def test_n10_import_csv_says_which_unsaved_changes_it_discards(tmp_path: Path) -> None:
    """The one structural action that asks: it replaces the schedule's rows."""
    page = _m141_parts_page(tmp_path)
    page["parts"]["ieds"] = [
        {
            "bay": "E01",
            "name": "P1",
            "qty": 2,
            "ports_text": "1x100M MM",
            "ports": [],
            "attachment": "dual",
            "lands_on": "l1",
            "notes": None,
        }
    ]
    replies: dict[str, Any] = {
        "parts_page": page,
        "choose_file": "C:/x.csv",
        "import_ied_csv": {
            "file": "x.csv",
            "rows": [],
            "problems": [],
            "refused": [],
            "replaces": 1,
            "can_import": True,
        },
    }
    steps = """
    await visit('#/parts');
    await change('p-i.0.qty', '3');
    await act('pp-ied-csv');
    out(overlay());
    """
    scripts = (
        "picker.js",
        "screens-substation.js",
        "screens-parts.js",
        "drag.js",
        "screens-panels.js",
    )
    html = _m141_run(tmp_path, scripts, replies, _M157_STEPS + steps)

    assert "1 unsaved change in them is discarded." in html


def test_n10_parts_registers_its_row_keys_with_keys_and_words() -> None:
    """The lead's M169 dialog lists a key only where its screen registers it."""
    js = PARTS.read_text(encoding="utf-8")
    assert (
        "if (App.registerKeys) App.registerKeys({ id: 'parts-rows', title: 'Parts: the rows',"
        in (js)
    )
    assert "route: 'parts'," in js
    picker = PICKER.read_text(encoding="utf-8")  # plan Q184: the picker registers its own keys
    assert "App.registerKeys({ id: 'picker', title: 'The part picker', rows: [" in picker


def test_n10_the_focused_row_and_a_row_with_an_error_have_their_borders() -> None:
    """components.md "Part row": the focused row's border is the action text colour (its 3 px
    bar waits on Q171 and the side-stripe rule); a closed row with an error is red."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".prow.is-open { border-color: var(--color-action-text); }" in css
    assert ".prow.is-bad:not(.is-open) { border-color: var(--color-danger); }" in css
    assert ".pd-group { display: grid; grid-template-columns: 112px minmax(0, 1fr);" in css
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "window.App.fixTarget = () => (fixing ? fixing.focus : null);" in ui


def test_n11_24_the_register_names_a_document_by_its_title_else_its_number(
    tmp_path: Path,
) -> None:
    page = _m141_project_page(tmp_path)
    page["register"][1]["title"] = "Power sheet"
    steps = """
    const html = await visit('#/project/documents');
    await act('rg-remove', { i: '1' });
    out([html, T.toasts.splice(0)]);
    """
    html, toasts = _m141_project(
        tmp_path, page, steps, {"remove_document": {"page": page, "row": {}}}
    )

    assert html.count('placeholder="e.g. BOM sheets"') == len(page["register"])
    assert ">Name, VD-EL0009-861GISPSA-001</label>" in html
    assert ">Name, Power sheet</label>" in html
    assert 'aria-label="Remove Power sheet"' in html
    assert "gis01-bom" not in re.sub(r'(data-[\w-]+|value|id|for)="[^"]*"', "", html)
    assert any("<span>Removed Power sheet</span>" in t for t in toasts)


def _m150_used_by_cells(html: str) -> list[str]:
    """The register's Used by cells, in row order (the cell before each row's Remove)."""
    return re.findall(
        r'<td class="small">(.*?)</td>\s*<td><button[^>]*data-action="rg-remove"', html
    )


def test_the_register_names_the_panels_and_sheets_that_use_a_document(tmp_path: Path) -> None:
    """M150: Used by names the panels by name, without the substation its group names; a
    document nothing uses reads Not used, and one whose users are not known reads Not known."""
    page = _m141_project_page(tmp_path)
    unused = {**page["register"][0], "index": 3, "key": "gis01-spare", "title": "Spare"}
    unknown = {**unused, "index": 4, "key": "gis01-later", "title": "Later"}
    page["register"] += [unused | {"used_by": [], "used_by_names": []}]
    page["register"] += [unknown | {"used_by": None, "used_by_names": None}]

    html = _m141_project(tmp_path, page, "out(await visit('#/project/documents'));")

    assert _m150_used_by_cells(html) == [
        "workbook, generated panels, PSA Cabinet - 001, PSA Cabinet - 002, PSA Cabinet - 003,"
        " WS Console",
        "power consumption sheet",
        "heat dissipation sheet, heat calculations sheet",
        '<span class="muted">Not used</span>',
        '<span class="muted">Not known</span>',
    ]
    assert (
        'title="Used by GIS Substation: power consumption sheet. Pick another document there'
        ' first."'
    ) in html
    assert "panel psa1" not in html


# M180, plan Q177 (3) (a): Build's Start the next revision… on a register band. Build's dialog is
# App.nextRevision(sub, after) in screens-verify.js; these runs stand in for it.
_M180_DIALOG = "App.nextRevision = (sub, after) => { T.opened = sub; T.after = after; };\n"


def _m180_band(html: str) -> str:
    start = html.index('<tr class="band">')
    return html[start : html.index("</tr>", start)]


def _m180_page(page: dict[str, Any], issued: str | None) -> dict[str, Any]:
    changed: dict[str, Any] = json.loads(json.dumps(page))
    changed["substations"][0]["issued_rev"] = issued
    return changed


def test_m180_a_band_offers_start_the_next_revision_while_its_revision_is_issued(
    tmp_path: Path,
) -> None:
    """As on Build: only while the substation's revision is already issued; the band names the
    issued revision, which describes the button. Otherwise it reads as before. The button
    stands beside the note: at 1280 px the register is wider than the page, and the band's
    right end is seen only after scrolling the table (where Add stands: M185's test)."""
    page = _m141_project_page(tmp_path)
    visit = "out(await visit('#/project/documents'));"

    issued = _m180_band(_m141_project(tmp_path, _m180_page(page, "02"), _M180_DIALOG + visit))
    other = _m180_band(_m141_project(tmp_path, _m180_page(page, None), _M180_DIALOG + visit))
    no_dialog = _m180_band(_m141_project(tmp_path, _m180_page(page, "02"), visit))

    assert '<span class="muted">· 3 documents</span>' in issued
    button = (
        '<button class="btn btn--ghost btn--sm" data-action="rg-next-rev" data-sub="gis01" '
        'id="rg-next-gis01" aria-describedby="rg-issued-gis01" >Start the next revision…</button>'
    )
    assert f'<span class="muted" id="rg-issued-gis01">· Rev 02 issued</span>{button}' in issued
    assert 'data-action="rg-add" data-sub="gis01" id="rg-add-gis01"' in issued
    for band in (other, no_dialog):  # the button waits for Build's dialog to take a substation
        assert "rg-next-rev" not in band
        assert "issued" not in band
        assert 'data-action="rg-add" data-sub="gis01" id="rg-add-gis01"' in band


def test_m180_the_band_waits_for_the_registers_unsaved_changes_as_add_does(
    tmp_path: Path,
) -> None:
    page = _m180_page(_m141_project_page(tmp_path), "02")
    steps = (
        _M180_DIALOG
        + """
    await visit('#/project/documents');
    await change('rg-d0_rev', '09');
    out(main());
    """
    )

    band = _m180_band(_m141_project(tmp_path, page, steps))

    wait = 'disabled title="Save or discard the changes first"'
    assert f'aria-describedby="rg-issued-gis01" {wait}>Start the next revision…' in band
    assert f'id="rg-add-gis01" {wait}>' in band


def test_m180_the_band_opens_builds_dialog_and_reads_the_register_again_after_it(
    tmp_path: Path,
) -> None:
    """The band's substation goes to Build's dialog. Once it has written, and once its Undo has,
    the register is read again: the table shows the new revisions and dates, and the focus goes
    to the Rev of the band's first document, then back to the button."""
    page = _m180_page(_m141_project_page(tmp_path), "02")
    steps = (
        _M180_DIALOG
        + """
    await visit('#/project/documents'); T.calls.splice(0);
    await act('rg-next-rev', { sub: 'gis01' });
    const opened = T.opened, calls = T.calls.splice(0);
    const sent = REPLIES.open_project.data, was = sent.register[0];
    sent.substations[0].issued_rev = null;
    sent.register[0] = { ...was, rev: '03', issue_date: '2026-11-29', assumed: [] };
    await T.after({ target: { revision: '03' }, before: [] }, false); await tick();
    const started = [main(), T.focused.splice(0), T.calls.splice(0)];
    sent.substations[0].issued_rev = '02'; sent.register[0] = was;
    await T.after({ target: { revision: '02' } }, true); await tick();
    out([opened, calls, started, [main(), T.focused.splice(0)]]);
    """
    )

    opened, calls, started, undone = _m141_project(tmp_path, page, steps)

    assert opened == "gis01"
    assert "open_project" not in calls  # nothing is read until the dialog has written
    html, focus, reads = started
    assert 'id="rg-d0_rev" value="03"' in html
    assert 'id="rg-d0_issue_date" value="2026-11-29"' in html
    assert "Assumed date" not in html.split('id="rg-d1_title"')[0]  # the date was stated
    assert "rg-next-rev" not in html
    assert focus[-1] == "rg-d0_rev"
    assert reads.count("open_project") == 1
    html, focus = undone
    assert 'id="rg-d0_rev" value="02"' in html
    assert 'id="rg-next-gis01"' in html
    assert focus[-1] == "rg-next-gis01"


def test_m185_add_stands_beside_the_band_name_before_the_issued_note(tmp_path: Path) -> None:
    """Plan M185, Q192 (3) (a): at 1280 px the register is wider than the page, so Add sits
    after the band's document count, not at its right end. Each button follows the words it
    acts on: Add the count, Start the next revision its note; Add is first by keyboard and
    stays put when the note goes. It keeps its label, id and wait."""
    page = _m141_project_page(tmp_path)
    visit = "out(await visit('#/project/documents'));"

    issued = _m180_band(_m141_project(tmp_path, _m180_page(page, "02"), _M180_DIALOG + visit))
    other = _m180_band(_m141_project(tmp_path, _m180_page(page, None), _M180_DIALOG + visit))

    add = 'data-action="rg-add" data-sub="gis01" id="rg-add-gis01" >'
    count = '<span class="muted">· 3 documents</span><button class="btn btn--ghost btn--sm" '
    for band in (issued, other):
        assert count + add in band
        assert band.index(add) < band.index("Add</button>")
        assert "pr-sp" not in band  # nothing pushes Add to the band's right end
    order = ["<b>GIS Substation</b>", "· 3 documents", add, "· Rev 02 issued", "rg-next-rev"]
    assert [issued.index(x) for x in order] == sorted(issued.index(x) for x in order)


def test_m185_the_registers_hidden_cell_labels_stay_inside_the_table() -> None:
    """A cell's hidden label is absolutely positioned (`.sr-only`). With no positioned ancestor it
    is placed against the page, escapes the register's scroll box and makes the whole page
    scroll sideways in a window narrower than about 1160 px (seen in Edge at 960 px; a 1280 px
    window at 125 % scaling is 1024 px wide). Each cell holds its own label."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".table.pr-register td { position: relative; }" in css
    assert ".pr-sp" not in css  # the band's spacer went with M185, and its rule with it


def test_n11_25_l1_4_a_vendor_list_reads_its_name_and_deletes_like_every_row(
    tmp_path: Path,
) -> None:
    page = _m141_project_page(tmp_path)
    page["vendor_lists"] = [
        {
            **{"key": "client-avl", "name": "Client AVL rev 3", "makes": [], "brands": {}},
            **{"parts_allowed": [], "parts_banned": [], "used_by": []},
        }
    ]

    html = _m141_project(tmp_path, page, "out(await visit('#/project/vendors'));")

    assert "<td><b>Client AVL rev 3</b></td>" in html
    assert "client-avl" not in html
    assert (
        '<button class="btn btn--ghost btn--sm btn--icon btn--del" data-action="vl-remove"'
    ) in html


def test_n17_3_n11_27_the_project_dialogs_give_examples_and_words_not_data(
    tmp_path: Path,
) -> None:
    steps = """
    await visit('#/project/info');
    await act('vl-edit', {}); const vendor = overlay();
    await act('delete-project'); const remove = overlay();
    await act('export-project');
    out([vendor, remove, overlay()]);
    """
    vendor, remove, export = _m141_project(tmp_path, _m141_project_page(tmp_path), steps)

    assert 'placeholder="e.g. client-avl"' in vendor
    assert f'<label for="dp-name">Type {_M141_NAME} to confirm</label>' in remove
    dp = re.search(r'<input [^>]*id="dp-name"[^>]*>', remove)
    assert dp
    assert "placeholder" not in dp.group(0)
    assert "<span>The project's settings and the document register</span>" in export
    assert "project.yaml" not in export


def test_n11_26_the_import_review_and_its_toast_name_the_project(tmp_path: Path) -> None:
    """Home and Project share the review: the project's name, not its folder id; Keep both
    says "a second copy" instead of the id it makes."""
    preview = {
        **{"name": _M141_NAME, "project_id": "jfgp2-pkg3", "suggested_id": "jfgp2-pkg3-2"},
        **{"exists": True, "can_import": True, "checks": [], "library_note": None},
        **{"file_name": "shared.bomproj", "package_size": 2048},
        "manifest": {
            **{"project_id": "jfgp2-pkg3", "files": {"project.yaml": "x"}},
            **{"library_name": None, "library_version": None, "created": "2026-11-28T10:00"},
        },
    }
    imported: dict[str, Any] = {"project_file": "C:/p2/project.yaml", "library_note": None}
    imported["manifest"] = {"project_id": "jfgp2-pkg3-2"}
    steps = """
    await visit('#/home');
    await act('import-project'); const review = overlay();
    await act('import-confirm', { mode: 'keep' });
    out([review, T.toasts.splice(0), T.calls]);
    """
    replies = {
        "list_projects": [],
        "deleted_projects": [],
        "choose_file": "C:/x/shared.bomproj",
        "preview_project_import": preview,
        "import_project": imported,
    }
    review, toasts, calls = _m141_project(tmp_path, {}, steps, replies)

    assert f"<dt>Project</dt><dd>{_M141_NAME}</dd>" in review
    assert (
        f"<b>This PC already has the project {_M141_NAME}.</b> Keep both imports this one as a"
        " second copy. Replace backs up your project first."
    ) in review
    assert "jfgp2-pkg3" not in review
    assert "import_project" in calls
    assert any(f"<span>Imported {_M141_NAME}</span>" in t for t in toasts)


def test_l1_25_settings_and_project_have_no_inline_style_and_each_class_is_styled() -> None:
    """polish-v07 L1.25 (M155): the style attributes of Home, Project and Settings became the
    shared helpers or classes in their own section of styles.css (``pr-`` Home and Project,
    ``st-`` Settings), each as it looked; each class a screen writes has a rule there."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    section = css[css.index("Settings (polish-v07 L1.25)") :]
    for name, prefix in (("screens-projects.js", "pr-"), ("screens-substation.js", "st-")):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        assert "style=" not in js, name
        used = {
            c
            for attr in re.findall(r'class="([^"]*)"', js)
            for c in re.findall(rf"\b{prefix}[a-z0-9-]+", attr)  # also inside a template's quotes
        }
        assert used, name
        for cls in sorted(used):
            assert re.search(rf"\.{re.escape(cls)}\b[^-]", section), (name, cls)


def test_a_link_with_no_library_sfp_is_flagged_on_its_parts_row() -> None:
    """M46: the Parts row warns, and Where to fix lands on the link field."""
    js = PARTS.read_text(encoding="utf-8")
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "(r.link.no_sfp ? noSfp(r.link.l2_speed, r.link.l2_media) : '')" in js
    assert (
        "${f.candidates.length ? '' : `<div class=\"prow-err\">${noSfp(f.speed, f.media)}</div>`}"
        in js
    )
    assert "focus: id(`p-l.${m[1]}.${m[2]}`) };  // M46" in ui


def _spare_kinds(tmp_path: Path) -> list[tuple[str, str]]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    start = js.index("  const SPARE_KINDS = [")
    script = tmp_path / "kinds.js"
    script.write_text(
        f"{js[start : js.index(chr(10), start)]}\nconsole.log(JSON.stringify(SPARE_KINDS));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return [(c, label) for c, label in json.loads(run.stdout)]


def test_design_basis_offers_spares_for_every_kind_of_library_part(tmp_path: Path) -> None:
    """Plan M123 (G18): one row per category the spares policy can name, each labelled in
    words, so a policy the YAML tab wrote always shows on the tab."""
    from bomgen.models.library import Category  # local: this module's imports stay as they are
    from bomgen.models.substation import SparesPolicy

    kinds = _spare_kinds(tmp_path)
    assert sorted(c for c, _ in kinds) == sorted(c.value for c in Category)
    labels = [label for _, label in kinds]
    assert len(set(labels)) == len(labels)
    assert all("_" not in label for label in labels)
    assert ("sfp", "SFPs") in kinds
    assert SparesPolicy.model_validate({"categories": [c for c, _ in kinds]})


def test_design_basis_writes_the_spares_policy_and_cord_lengths_under_design_basis() -> None:
    """Plan M123 (G18): each field's path in substation.yaml, and its label in words."""
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert "spares_minimum: [['design_basis', 'spares_policy', 'minimum_per_part'], 'int']" in sub
    assert "spares_categories: [['design_basis', 'spares_policy', 'categories'], 'list']" in sub
    assert "[['design_basis', 'spares_policy', 'percent', c], 'num']" in sub
    assert "[['design_basis', 'cables', k], 'num']" in sub
    for label in (
        "Minimum spares per part",
        "Spares for ${esc(l)}",
        "Patch cord length inside a cabinet",
        "Patch cord length between cabinets",
        "Cord length to the L3 network and external links",
    ):
        assert label in sub, label
    # the values an empty field leaves come from the page, not the screen
    assert "p.design_basis.defaults.spares_policy.minimum_per_part" in sub
    assert "p.design_basis.defaults.cables[k]" in sub


def test_the_spares_page_opens_the_design_basis_at_the_spare_parts() -> None:
    """Plan M123 (G18): Edit the policy lands on the policy's fields, not the tab's top."""
    spares = (UI_DIR / "screens-spares.js").read_text(encoding="utf-8")
    assert 'href="#/settings/basis/spares">Edit the policy</a>' in spares
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert '<h3 id="db-spares" tabindex="-1">Spare parts</h3>' in sub
    assert "App.route().c === 'spares'" in sub
    assert "history.replaceState(null, '', '#/settings/basis')" in sub


def test_the_spares_and_cord_sections_have_no_inline_style() -> None:
    """Gap-closure rule 5: the new sections take classes, not style attributes."""
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    start = sub.index('<h3 id="db-spares"')
    end = sub.index("\n", sub.index("${CORDS.map(", start))
    table = sub.index("  function sparesTable(p) {")
    for part in (sub[start:end], sub[table : sub.index("\n  }\n", table)]):
        assert "style=" not in part
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".db-section {" in css


def test_a_spares_or_cord_problem_leads_to_its_design_basis_field() -> None:
    """Plan M123 (G18): Checks' Go to the field lands on the new fields, or on the Spare
    parts section when the problem names the whole list or the percentages."""
    sub = "C:\\work\\gis01\\substation.yaml"
    where = {
        "design_basis.cables.in_cabinet_m": '[id="st-db_cables_in_cabinet_m"]',
        "design_basis.spares_policy.minimum_per_part": '[id="st-db_spares_minimum"]',
        "design_basis.spares_policy.percent.sfp": '[id="st-db_spares_percent_sfp"]',
        "design_basis.spares_policy.percent": "#db-spares",
        "design_basis.spares_policy.categories[0]": "#db-spares",
    }
    found = _where_to_fix([{"file": sub, "location": loc} for loc in where])
    assert [(f["hash"], f["focus"]) for f in found] == [
        ("#/settings/basis", focus) for focus in where.values()
    ]


def test_design_basis_offers_spares_for_each_catalogue_family(tmp_path: Path) -> None:
    """Plan M175 (ADR 0047): one row per catalogue family after the kinds of library part,
    each written where the engine reads it and labelled in words."""
    from bomgen.models.substation import CatalogueFamily  # local: imports stay as they are

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    start = sub.index("  const SPARE_FAMILIES = [")
    script = tmp_path / "families.js"
    script.write_text(
        f"{sub[start : sub.index(chr(10), start)]}\n"
        "process.stdout.write(JSON.stringify(SPARE_FAMILIES), () => process.exit(0));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    assert json.loads(run.stdout) == [
        ["mcb", "MCBs"],
        ["aux_contact", "auxiliary contacts"],
        ["terminal_blocks", "terminal blocks"],
    ]
    assert [f for f, _ in json.loads(run.stdout)] == [f.value for f in CatalogueFamily]
    assert "spares_families: [['design_basis', 'spares_policy', 'families'], 'list']" in sub
    assert "[['design_basis', 'spares_policy', 'family_percent', f], 'num']" in sub
    assert "Each MCB rating, and each terminal block type, is its own line." in sub
    # the section's lede no longer sends breakers and terminal blocks to the Spares page
    assert "Breakers and terminal blocks get spares on the Spares page." not in sub
    assert (
        "MCBs, auxiliary contacts and terminal blocks follow the same rule, per rating or type;"
        " grounding busbars get spares on the Spares page."
    ) in sub


def test_a_spares_family_problem_leads_to_its_design_basis_field() -> None:
    """Plan M175: a family's percentage lands on its own field; the list on the section."""
    sub = "C:\\work\\gis01\\substation.yaml"
    where = {
        "design_basis.spares_policy.family_percent.mcb": '[id="st-db_spares_family_percent_mcb"]',
        "design_basis.spares_policy.family_percent.terminal_blocks": (
            '[id="st-db_spares_family_percent_terminal_blocks"]'
        ),
        "design_basis.spares_policy.family_percent": "#db-spares",
        "design_basis.spares_policy.families[1]": "#db-spares",
        "design_basis.spares_policy.percent.sfp": '[id="st-db_spares_percent_sfp"]',
    }
    found = _where_to_fix([{"file": sub, "location": loc} for loc in where])
    assert [(f["hash"], f["focus"]) for f in found] == [
        ("#/settings/basis", focus) for focus in where.values()
    ]


def test_new_substation_starts_from_a_template_and_settings_saves_one() -> None:
    """Plan M55: templates in the Start from select; Save as template on General."""
    proj = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "templates.map((t) => [`template:${t.key}`, `Template: ${t.name}`])" in proj
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert 'data-action="save-template">Save as template…</button>' in sub


def test_build_offers_the_summary_bom_and_its_csv() -> None:
    # ADR 0035: the Summary BOM is opt-in on Build, saved to output.include; Preview shows it.
    build = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "Add a Summary BOM sheet" in build
    assert "['output', 'include']" in build
    assert "Export summary as CSV" in build
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert "summaryView(d.summary)" in preview


def test_parts_marks_parts_off_the_vendor_list() -> None:
    """Plan M53: the row chip, the picker badge, the Design basis select, Checks labels."""
    js = PARTS.read_text(encoding="utf-8")
    assert "${r.on_list === false ? offList() : ''}" in js
    # plan N19: the picker shows the API's mark (test_app_part_picker.py), and decides none
    assert "'Not on the list'" not in js
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert "vendor_list: [['design_basis', 'vendor_list'], 'choice']" in sub
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "vendor_list: 'Parts on the vendor list'" in verify


def test_m119_the_picker_shows_the_supply_and_marks_another_one() -> None:
    """Plan M119 (G14): the option's line says "24 V DC"; a chip only where the supply differs
    from the row's part (gap-closure rule 4: no new control on the row)."""
    js = PARTS.read_text(encoding="utf-8") + PICKER.read_text(encoding="utf-8")  # plan Q184
    # plan N19: the supply is one of the API's facts and the comparison is the API's mark
    # (test_app_part_picker.py); the picker shows both and compares nothing
    assert "...(o.facts || [])" in js
    assert "(pk.list.marks || {})[o.part_id]" in js
    assert "otherSupply" not in js
    assert "FMT.supply_type(o.supply_type)" not in js


def test_issue_actions_on_build_checks_register_and_preview() -> None:
    # ADR 0036, plan M66b: Build as issued, Accept with reason, names per document, history tab.
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert 'data-action="build-issue"' in verify
    assert "Bridge.call('accept_warning'" in verify
    assert "Bridge.call('remove_acceptance'" in verify
    proj = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "'prepared', 'checked', 'approved']" in proj
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert "historyView(d.history)" in preview
    sub = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    assert "revision_history: 'Revision history'" in sub


def test_n14_checks_has_a_name_for_the_library_role_check() -> None:
    """Q151 (a): the warning for a cable manager or serial cable the library does not name."""
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "commodity_role: 'Cable manager and serial cable named in the library'" in verify


def test_checks_leads_a_design_basis_item_to_its_field() -> None:
    """Plan M54: the Design basis group and its Go to the field button."""
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "design_basis: 'Design basis'" in verify
    assert 'data-action="checks-field" data-loc="${esc(i.values.field)}">${go}</button>' in verify
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "hash: '#/settings/basis', focus: id(`st-db_${f}`)" in ui


def test_g2_checks_shows_the_failure_block_without_a_link_to_itself(tmp_path: Path) -> None:
    """Plan G2: Checks leaves Open Checks out."""
    snaps = _failed_load(
        tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [INTERNAL]}, ("open", "retry")
    )
    block = _shows_the_block(snaps, "run_checks", "Checks could not run")
    assert "Open Checks" not in block


@pytest.mark.parametrize(
    ("reply", "banner"),
    [
        (
            _g9_checks("blocked", errors=2),
            '<div class="banner banner--bad" role="alert"><svg class="i " viewBox="0 0 24 24"'
            ' aria-hidden="true" focusable="false">'
            + _g9_icon("error")
            + '</svg><div class="grow"><b>2 errors block the build.</b> Fix them below; the'
            " checks run again when you save.</div></div>",
        ),
        (
            _g9_checks("blocked", errors=1),
            "<b>1 error blocks the build.</b> Fix it below; the checks run again when you save.",
        ),
        (
            _g9_checks("do_not_issue", failed=3, warnings=2),
            "<b>3 checks failed. Do not issue.</b> You can still build a draft.</div>"
            '<a class="btn btn--secondary btn--sm" href="#/build">Go to Build</a>',
        ),
        (
            _g9_checks("partly_checked", skipped=4),
            '<div class="banner banner--info" role="status">',
        ),
        (
            _g9_checks("partly_checked", skipped=4),
            "<b>4 checks skipped.</b> The others passed or are listed below. A skipped check"
            " says what it needs.</div></div>",
        ),
        (
            _g9_checks("ready", warnings=2),
            "<b>Ready.</b> No errors, no failed checks. 2 warnings to read first.</div>"
            '<a class="btn btn--primary btn--sm" href="#/build">Go to Build</a>',
        ),
        (
            _g9_checks("ready"),
            "<b>Ready.</b> No errors, no failed checks.</div>",
        ),
    ],
)
def test_g9_the_checks_banner_reads_the_engines_readiness(
    tmp_path: Path, reply: dict[str, Any], banner: str
) -> None:
    """States.md 5.1, exactly; the rail reads the same answer, from one run."""
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    html = snaps["open"]["html"]
    assert banner in html
    assert "engine flag" not in html
    assert _page_calls(snaps["open"]["calls"], "run_checks").count("run_checks") == 1
    state = reply["data"]["readiness"]["state"]
    word = {
        "blocked": "Blocked",
        "do_not_issue": "Do not issue",
        "partly_checked": "Partly checked",
    }
    assert _g9_tail(snaps["open"]["nav"], "#/build")["text"] == word.get(state, "Ready")


def test_g9_checks_keeps_its_page_while_a_long_run_is_busy(tmp_path: Path) -> None:
    """States.md 5.1 Checking: the page keeps its content, the Run button is busy."""
    snaps = _failed_load(
        tmp_path,
        ("screens-verify.js",),
        "#/checks",
        {
            "file_stamps": [STAMPS_1, STAMPS_2],
            "run_checks": [_g9_checks("ready"), _g9_checks("blocked", delay=1000, errors=1)],
        },
        ("open", "call:accept_warning", "wait:400"),
    )
    busy = snaps["wait"]["html"]
    assert "<b>Ready.</b>" in busy  # the last answer stays until the new one arrives
    assert (
        'data-action="checks-rerun" aria-busy="true" disabled>'
        '<span class="spinner"></span>Checking…' in busy
    )
    assert _g9_tail(snaps["wait"]["nav"], "#/build")["text"] == "Checking…"


def _m133_item(status: str, **more: Any) -> dict[str, Any]:
    return {
        "check": "dc_main",
        "status": status,
        "panel_id": None,
        "subject": None,
        "message": f"{status} message",
        "values": {},
        "accepted": None,
        "label": None,
        "panel_name": None,
        **more,
    }


_M133_ITEMS = [
    _m133_item("pass", message="6 A covers 1.5 A", panel_id="psa3", panel_name="PSA Cabinet - 003"),
    _m133_item(
        "warn",
        check="override",
        subject="main_mcb",
        panel_id="psa1",
        panel_name="PSA Cabinet - 001",
        label="Main MCB rating",
        message="6 A instead of the automatic 10 A; below the automatic value: give a reason",
        values={"automatic": "10 A", "override": "6 A"},
    ),
    _m133_item(
        "fail",
        check="airflow",
        panel_id="psa2",
        panel_name="PSA Cabinet - 002",
        message="391 m3/h is short of 716 m3/h",
    ),
    _m133_item(
        "warn",
        check="branch_mcb",
        subject="PSA1-L2-ESW-A01 PS1",
        panel_id="psa1",
        panel_name="PSA Cabinet - 001",
        accepted="Agreed with the client",
    ),
]
_M133_PROBLEM = {
    "level": "error",
    "file": "C:/p/gis01/substation.yaml",
    "line": 12,
    "location": "design_basis.dc_voltage_v",
    "message": "Enter the battery voltage, for example 125.",
    "label": "DC supply voltage",
    "where": "Settings, Design basis",
    "panel_name": None,
}


def _m133_checks(problems: list[dict[str, Any]], engine: dict[str, Any], **more: Any) -> Any:
    data = {
        **CHECKS_PAGE["data"],
        "problems": problems,
        "engine": engine,
        "readiness": {
            "state": "blocked",
            "counts": {"errors": 1, "failed": 1, "warnings": 1, "skipped": 0},
        },
        **more,
    }
    return {"ok": True, "data": data}


def _m133_rows(html: str) -> list[str]:
    """The Checks table's rows as text, cell by cell."""
    body = html[html.index("<tbody>") : html.index("</tbody>")]
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S)
    cells = [re.findall(r"<td[^>]*>(.*?)</td>", r, re.S) for r in rows]
    return [" | ".join(" ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in row) for row in cells]


def test_c1_c4_checks_is_one_table_in_states_words_by_state(tmp_path: Path) -> None:
    """polish-v07 C1 to C4 (docs/ui/states.md 5.1): one table headed Checks, the columns
    State, Item, What it found and Action; Error, Failed, Warning, then Accepted; Passed
    rows only behind their chip; a chip per non-zero count."""
    reply = _m133_checks([_M133_PROBLEM], {"run": True, "failed": True, "items": _M133_ITEMS})
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    html = snaps["open"]["html"]

    assert "<h2>Checks</h2>" in html
    for gone in ("<h2>Problems</h2>", "<h2>Engine checks</h2>", ">Flag<", ">Pass<", ">Fail<"):
        assert gone not in html, gone
    head = html[html.index("<thead>") : html.index("</thead>")]
    assert re.findall(r"<th(?: [^>]*)?>(.*?)</th>", head) == [
        "State",
        "Item",
        "What it found",
        '<span class="sr-only">Action</span>',
    ]
    rows = _m133_rows(html)
    assert [r.split(" | ")[:2] for r in rows] == [
        ["Error Blocks the build", "DC supply voltage Settings, Design basis"],
        ["Failed Do not issue", "Fans cover the heat load PSA Cabinet - 002"],
        ["Warning", "Main MCB rating PSA Cabinet - 001"],
        ["Accepted", "Branch MCB covers the device PSA Cabinet - 001 · PSA1-L2-ESW-A01 PS1"],
    ]
    assert "Accepted: Agreed with the client" in rows[3]
    chips = re.findall(r'data-action="checks-level" data-v="(\w+)">([^<]*)<', html)
    assert chips == [
        ("all", "All 4"),
        ("errors", "Errors 1"),
        ("failed", "Failed 1"),
        ("warnings", "Warnings 1"),
        ("accepted", "Accepted 1"),
        ("passed", "Passed 1"),
    ]
    assert "1 check passed." in html
    for key in ("psa1", "psa2", "substation.yaml", "dc_voltage_v", "main_mcb<", ":12"):
        assert key not in html, key


_G13_SKIPPED = _m133_item(
    "skipped",
    check="design_basis",
    message=(
        "Design basis not stated: 3 checks skipped (Purdue scope, time sync, vendor list). "
        "State the design basis to run them"
    ),
    values={"field": "design_basis.time_sync", "skipped": 3, "checks": "Purdue scope"},
)


def test_g13_a_skipped_check_is_a_row_of_its_own_that_leads_to_design_basis(
    tmp_path: Path,
) -> None:
    """Plan G13 (ADR 0044), docs/ui/states.md 5.1 and 6.3: the engine's Skipped item is a row
    with the Skipped badge and the engine's sentence unchanged, named once; its action reads
    "Go to Design basis"; the banner counts the checks, the chip the rows."""
    reply = _m133_checks(
        [],
        {"run": True, "failed": False, "items": [_G13_SKIPPED, _M133_ITEMS[0]]},
        readiness={
            "state": "partly_checked",
            "counts": {"errors": 0, "failed": 0, "warnings": 0, "skipped": 3},
        },
    )
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    html = snaps["open"]["html"]

    assert _m133_rows(html) == [
        "Skipped | Design basis | Design basis not stated: 3 checks skipped (Purdue scope, time"
        " sync, vendor list). State the design basis to run them | Go to Design basis"
    ]
    assert (
        'aria-label="Go to Design basis: Design basis" data-action="checks-field"'
        ' data-loc="design_basis.time_sync">Go to Design basis</button>'
    ) in html
    assert "<b>3 checks skipped.</b> The others passed or are listed below." in html
    chips = re.findall(r'data-action="checks-level" data-v="(\w+)">([^<]*)<', html)
    assert chips == [("all", "All 1"), ("skipped", "Skipped 1"), ("passed", "Passed 1")]
    assert "Accept…" not in html  # a skipped check cannot be accepted


def test_n8_the_assumed_values_row_leads_to_design_basis_and_cannot_be_accepted(
    tmp_path: Path,
) -> None:
    """docs/ui/states.md 6.5 (M163): the one Warning for assumed design values has the action
    "Go to Design basis"; Accept… is not offered, as confirming the value is the fix and an
    acceptance would hide a guess. Another warning keeps its Accept…."""
    assumed = _m133_item(
        "warn",
        check="design_basis",
        message="Design basis not confirmed: 2 values are assumed.",
        values={"field": "design_basis.dc_voltage_v", "assumed": 2},
    )
    other = _m133_item("warn", check="airflow", panel_id="psa1", panel_name="PSA Cabinet - 001")
    reply = _m133_checks(
        [],
        {"run": True, "failed": False, "items": [assumed, other]},
        readiness={
            "state": "ready",
            "counts": {"errors": 0, "failed": 0, "warnings": 2, "skipped": 0},
        },
    )
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    rows = _m133_rows(snaps["open"]["html"])

    assert rows[0].endswith("| Go to Design basis")
    assert rows[1].endswith("| Accept…")
    assert snaps["open"]["html"].count("Accept…") == 2  # the button's text and its name, once


def test_g13_builds_check_report_draws_a_skipped_check_with_the_info_icon(tmp_path: Path) -> None:
    """A skipped check is not a warning: Build's list after a build marks it as information."""
    result = _built(0)
    result["checks"]["items"] = [_G13_SKIPPED]
    html = _build_js(result, tmp_path)["html"]
    assert '<li class=""><i data-icon="info"></i><span>Design basis: Design basis not' in html


_ADR_0045_NAMED = _m133_item(
    "warn",
    check="part_number",
    subject="hwio",
    subject_name="I/O rack, SEL SEL-2240",
    message="no part number; the BOM prints the library model",
)


def test_adr_0045_checks_prints_a_subjects_name_where_the_engine_gives_one(
    tmp_path: Path,
) -> None:
    """ADR 0045: a subject that is a key (a Parts row's id, a part id) is printed by its name;
    a subject with no name, such as a tag, is printed as it is."""
    keyed = _m133_item(
        "warn",
        check="sfp_slots",
        subject="PSA1-L2-ESW-A01",
        panel_id="psa1",
        panel_name="PSA Cabinet - 001",
    )
    reply = _m133_checks(
        [],
        {"run": True, "failed": False, "items": [_ADR_0045_NAMED, keyed]},
        readiness={
            "state": "ready",
            "counts": {"errors": 0, "failed": 0, "warnings": 2, "skipped": 0},
        },
    )
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    html = snaps["open"]["html"]

    assert [r.split(" | ")[1] for r in _m133_rows(html)] == [
        "Part number on the BOM I/O rack, SEL SEL-2240",
        "SFPs fit the port plans PSA Cabinet - 001 · PSA1-L2-ESW-A01",
    ]
    assert 'aria-label="Accept…: Part number on the BOM, I/O rack, SEL SEL-2240"' in html
    assert "hwio" not in html


def test_adr_0045_builds_check_report_prints_a_subjects_name(tmp_path: Path) -> None:
    result = _built(0)
    result["checks"]["items"] = [_ADR_0045_NAMED]
    html = _build_js(result, tmp_path)["html"]
    assert "<span>Part number on the BOM · I/O rack, SEL SEL-2240: no part number;" in html


def test_c10_every_action_names_the_field_and_where_for_a_screen_reader(tmp_path: Path) -> None:
    reply = _m133_checks([_M133_PROBLEM], {"run": True, "failed": True, "items": _M133_ITEMS})
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    html = snaps["open"]["html"]

    assert 'aria-label="Go to the field: DC supply voltage, Settings, Design basis"' in html
    assert 'aria-label="Give a reason…: Main MCB rating, PSA Cabinet - 001"' in html


_M133_UNNAMED = {
    "level": "error",
    "file": "C:/p/gis01/substation.yaml",
    "line": 142,
    "location": "not_a_field",
    "message": "This setting is not known. Check the spelling.",
    "label": None,
    "where": "substation.yaml, line 142",
    "panel_name": None,
}


def test_n11_13_a_problem_with_no_field_names_its_key_and_its_file_and_line(
    tmp_path: Path,
) -> None:
    """A typo in a hand-edited file: the key as written is what is wrong, the file and its
    line are where; the row and Show the line say both."""
    reply = _m133_checks([_M133_UNNAMED], {"run": False, "reason": "x", "items": []})
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    html = snaps["open"]["html"]

    assert _m133_rows(html)[0].split(" | ")[1:3] == [
        "substation.yaml, line 142",
        "not_a_field: This setting is not known. Check the spelling.",
    ]
    assert 'aria-label="Show the line: substation.yaml, line 142"' in html


def test_c10_no_action_on_checks_has_an_accessible_name_that_names_nothing(
    tmp_path: Path,
) -> None:
    bare = {**_M133_UNNAMED, "where": None, "line": None, "location": ""}
    problems = [_M133_PROBLEM, _M133_UNNAMED, bare]
    reply = _m133_checks(problems, {"run": True, "failed": True, "items": _M133_ITEMS})
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    names = re.findall(r'aria-label="([^"]*)"', snaps["open"]["html"])

    assert names
    assert [n for n in names if not n.strip() or n.rstrip().endswith(":")] == []


def test_n11_13_the_failure_block_names_an_unknown_key_and_its_file_and_line(
    tmp_path: Path,
) -> None:
    failed = {"ok": False, "error": {"kind": "project_invalid", "message": "x",
                                     "problems": [_M133_UNNAMED]}}  # fmt: skip
    snaps = _failed_load(
        tmp_path, ("screens-substation.js",), "#/settings", {"parts_page": [failed]}
    )
    block = _block(snaps["open"]["html"])

    said = "not_a_field: This setting is not known. Check the spelling."
    assert f'<p class="failure-msg" id="failure-msg">{said}</p>' in block
    assert 'aria-label="Show the line: substation.yaml, line 142"' in block


def test_c9_checks_that_did_not_run_are_one_not_checked_row(tmp_path: Path) -> None:
    reason = "1 error must be fixed before the checks can run."
    reply = _m133_checks([_M133_PROBLEM], {"run": False, "reason": reason, "items": []})
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    rows = _m133_rows(snaps["open"]["html"])

    assert rows[-1].split(" | ")[:3] == ["Not checked", "Engine checks", reason]
    assert "Then run the checks again." not in snaps["open"]["html"]


def test_c12_unused_acceptances_name_the_item_and_its_panel(tmp_path: Path) -> None:
    unused = [
        {
            "index": 0,
            "check": "dc_main",
            "panel_id": "psa1",
            "subject": "gone",
            "reason": "Old",
            "panel_name": "PSA Cabinet - 001",
        }
    ]
    reply = _m133_checks([], {"run": True, "failed": False, "items": []}, unused=unused)
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})
    html = snaps["open"]["html"]
    table = html[html.index("<h2>Unused acceptances</h2>") :]

    assert re.findall(r"<th(?: [^>]*)?>(.*?)</th>", table)[:2] == ["Item", "Reason"]
    assert (
        'Main MCB covers the feed current<span class="cell-sub">PSA Cabinet - 001 · gone' in table
    )
    assert "psa1" not in table
    # polish-v07 L1.5: the one row-delete style, muted until hovered, with its word
    assert (
        '<button class="btn btn--ghost btn--sm btn--del" aria-label="Remove: Main MCB covers the'
        ' feed current, PSA Cabinet - 001 · gone" data-action="checks-unaccept"' in table
    )


def _m143_load(
    tmp_path: Path,
    scripts: tuple[str, ...],
    route: str,
    replies: dict[str, list[dict[str, Any]]],
    steps: tuple[str, ...] = ("open",),
    els: dict[str, dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """``_failed_load`` where a step ``call:act=<action>`` runs the screen's
    ``ACTIONS[action]`` on the element stand-in ``els[action]``; a dialog it opens is
    recorded among the step's toasts as ``dialog:<html>``. The stand-in DOM's elements read
    an empty value."""
    shim = tmp_path / "m143-act.js"
    shim.write_text(
        f"const M143_EL = {json.dumps(els or {})};\n"
        "const m143Find = document.querySelector;\n"
        "document.querySelector = (s) => { const n = m143Find(s);"
        " if (n && n.value === undefined) n.value = ''; return n; };\n"
        "const m143Call = Bridge.call;\n"
        "Bridge.call = async (name, ...a) => {\n"
        "  if (!name.startsWith('act=')) return m143Call(name, ...a);\n"
        "  const act = name.slice(4);\n"
        "  const done = await App.ACTIONS[act](M143_EL[act] || { dataset: {} });\n"
        "  if (T.els.overlay.innerHTML) T.toasts.push('dialog:' + T.els.overlay.innerHTML);\n"
        "  return done;\n"
        "};\n",
        encoding="utf-8",
    )
    return _failed_load(tmp_path, (*scripts, str(shim)), route, replies, steps)


def test_m143_the_first_line_of_a_checks_item_is_medium_weight(tmp_path: Path) -> None:
    """States.md 5.1, the Item column: line 1 in medium weight, line 2 muted."""
    reply = _m133_checks([_M133_PROBLEM], {"run": True, "failed": False, "items": []})
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})

    assert (
        '<span class="vf-item">DC supply voltage</span>'
        '<span class="cell-sub">Settings, Design basis</span>' in snaps["open"]["html"]
    )
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".vf-item { font-weight: var(--weight-medium); }" in css


def test_n11_14_a_problem_whose_place_is_its_label_names_it_once(tmp_path: Path) -> None:
    """A substation with no parts: the Item reads "Parts" once, not over "Parts" again."""
    blank = {**_M133_PROBLEM, "location": "equipment", "label": "Parts", "where": "Parts",
             "message": "No parts yet: pick this substation's parts on Parts."}  # fmt: skip
    reply = _m133_checks([blank], {"run": False, "reason": blank["message"], "items": []})
    snaps = _failed_load(tmp_path, ("screens-verify.js",), "#/checks", {"run_checks": [reply]})

    assert _m133_rows(snaps["open"]["html"])[0].split(" | ")[1] == "Parts"


def test_n11_14_a_stopped_run_says_so_in_words_and_keeps_the_engines_text(
    tmp_path: Path,
) -> None:
    """polish-v07 N11.14: the Not checked row says the checks stopped, in words, with the
    engine's own text under it (it often names what to fix); Copy details copies both."""
    stopped = "The checks stopped inside the app. Nothing was changed."
    detail = "psa1: busbar 'x' is not in the library catalogue"
    engine = {"run": False, "reason": stopped, "detail": detail, "items": []}
    reply = _m133_checks([], engine)
    snaps = _m143_load(
        tmp_path,
        ("screens-verify.js",),
        "#/checks",
        {"run_checks": [reply]},
        ("open", "call:act=checks-copy"),
    )
    html = snaps["open"]["html"]

    state, item, found, action = _m133_rows(html)[-1].split(" | ")
    assert (state, item, action) == ("Not checked", "Engine checks", "Copy details")
    assert found.startswith(stopped)
    assert found.endswith(detail.replace("'", "&#39;")) or found.endswith(detail)
    assert 'aria-label="Copy details: Engine checks"' in html
    assert snaps["call"]["copied"] == [f"{stopped}\n{detail}"]
    assert any("Copied" in t for t in snaps["call"]["toasts"])


def test_spares_page_and_preview_tab() -> None:
    # plan M64: a Spares page under Loose material and a Spare Parts Preview tab.
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "navItem('#/spares', 'spares', 'Spares'" in ui
    assert '<script src="screens-spares.js"></script>' in (UI_DIR / "index.html").read_text(
        encoding="utf-8"
    )
    spares = (UI_DIR / "screens-spares.js").read_text(encoding="utf-8")
    assert "Bridge.call('spares'" in spares
    assert "['spares_list', 'items', key]" in spares
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert "sparesView(d.spares)" in preview


_M143_SPARES: dict[str, Any] = {
    "ok": True,
    "data": {
        "reason": None, "sheet_name": "Spare Parts", "policy": None,
        "lines": [
            {"description": "SFP module\n1000BASE-SX", "installed": 10, "spare": 1,
             "make": "Siemens", "model": "SFP991-1", "ordering_code": "6GK5991-1AD00-8AA0",
             "basis": "10% of 10, min 1 = 1", "overridden": False, "key": "6GK5991-1AD00-8AA0"},
            {"description": "Fuse kit", "installed": None, "spare": 2, "make": None,
             "model": None, "ordering_code": None, "basis": "added", "overridden": False,
             "key": None},
        ],
        "excluded": ["FGR-60F.MOXA-LOW"],
        "left_out": [{"key": "FGR-60F.MOXA-LOW", "name": "Moxa FGR-60F"}],
        "extra": [{"description": "Fuse kit", "qty": 2}],
    },
}  # fmt: skip


def test_n11_30_spares_left_out_list_names_the_part(tmp_path: Path) -> None:
    snaps = _failed_load(tmp_path, ("screens-spares.js",), "#/spares", {"spares": [_M143_SPARES]})
    html = snaps["open"]["html"]
    left = html[html.index("<h2>Left out</h2>") :]

    assert "<span>Moxa FGR-60F</span>" in left
    assert "FGR-60F.MOXA-LOW" not in left
    assert 'aria-label="Put back Moxa FGR-60F" data-action="sp-include" data-i="0"' in left


# Plan N19, M182: Add a spare item draws the one part picker (picker.js, its own tests
# in test_app_part_picker_ui.py). This stand-in records what the dialog asks of it, gives the
# dialog's fields the values a person left in them, and records each write.
_M182_PICKER = r"""
App.allParts = () => Promise.resolve({ rule: 'Any library part', parts: [] });
App.substationParts = () => Promise.resolve({ rule: 'x', parts: [], ordered: [] });
App.partField = (id, cfg) => {
  T.toasts.push('field:' + JSON.stringify({ id, label: cfg.label, value: cfg.value,
    none: cfg.none, ordered: cfg.load === App.substationParts,
    open: !!T.els.overlay.innerHTML }));
  return `<button type="button" class="select partfield" id="${id}">picker</button>`;
};
App.openPartPicker = (id) => T.toasts.push('picker:' + id + ':' + !!T.els.overlay.innerHTML);
const m182Find = document.querySelector;
document.querySelector = (s) => {
  if (s === '#sa-err') return { set innerHTML(h) { if (h) T.toasts.push('err:' + h); } };
  return s in M182_VALUES ? { value: M182_VALUES[s] } : m182Find(s);
};
const m182Call = Bridge.call;
Bridge.call = (name, ...a) => {
  if (name === 'set_substation_field') T.toasts.push('write:' + JSON.stringify(a.slice(2)));
  return m182Call(name, ...a);
};
"""


def _m182_add(tmp_path: Path, values: dict[str, str]) -> dict[str, dict[str, Any]]:
    """Add item…, then Add item with the dialog's fields holding `values`."""
    shim = tmp_path / "m182-picker.js"
    shim.write_text(f"const M182_VALUES = {json.dumps(values)};\n{_M182_PICKER}", "utf-8")
    return _m143_load(
        tmp_path,
        ("screens-spares.js", str(shim)),
        "#/spares",
        {"spares": [_M143_SPARES], "set_substation_field": [{"ok": True, "data": {}}]},
        ("open", "call:act=sp-add", "call:act=sp-add-do"),
    )


def _m182_writes(snaps: dict[str, dict[str, Any]]) -> list[Any]:
    return [json.loads(t[6:]) for t in snaps["call-last"]["toasts"] if t.startswith("write:")]


def test_m182_add_a_spare_item_picks_its_part_with_the_one_part_picker(tmp_path: Path) -> None:
    """Plan N19: the field is the part picker over every library part and the parts as ordered
    on Parts, which the older select listed too (M183, plan Q188 (1)), with free text as its
    first option, and it opens with the dialog; no select is left."""
    toasts = _m182_add(tmp_path, {})["call"]["toasts"]
    fields = [json.loads(t[6:]) for t in toasts if t.startswith("field:")]
    assert fields == [
        {"id": "sa-part", "label": "Library part", "value": "", "ordered": True, "open": False,
         "none": {"text": "Free text (no library part)"}},
    ]  # fmt: skip
    (dialog,) = [t for t in toasts if t.startswith("dialog:")]
    assert 'id="sa-part">picker</button>' in dialog
    assert "<select" not in dialog
    assert dialog.index("sa-part") < dialog.index('id="sa-desc"') < dialog.index('id="sa-qty"')
    assert "picker:sa-part:true" in toasts  # right after the dialog, in it


def test_m182_a_picked_library_part_or_a_free_text_item_is_added(tmp_path: Path) -> None:
    """What the dialog writes is as before: the part and its quantity, or the text."""
    extra = _M143_SPARES["data"]["extra"]
    part = _m182_add(tmp_path, {"#sa-part": "SK3243-FAN", "#sa-desc": "", "#sa-qty": "2"})
    assert _m182_writes(part) == [
        [["spares_list", "extra"], [*extra, {"part_id": "SK3243-FAN", "qty": 2}]]
    ]
    text = _m182_add(tmp_path, {"#sa-part": "", "#sa-desc": " Relay kit ", "#sa-qty": "1"})
    assert _m182_writes(text) == [
        [["spares_list", "extra"], [*extra, {"description": "Relay kit", "qty": 1}]]
    ]


@pytest.mark.parametrize(
    ("values", "said"),
    [
        ({"#sa-part": "SK3243-FAN", "#sa-desc": "", "#sa-qty": "0"},
         "Enter a whole number of spares, 1 or more."),
        ({"#sa-part": "", "#sa-desc": "", "#sa-qty": "1"},
         "Pick a library part or describe the item."),
    ],
)  # fmt: skip
def test_m182_add_a_spare_item_keeps_its_refusals(
    tmp_path: Path, values: dict[str, str], said: str
) -> None:
    snaps = _m182_add(tmp_path, values)
    (err,) = [t for t in snaps["call-last"]["toasts"] if t.startswith("err:")]
    assert err.startswith('err:<div class="banner banner--bad" role="alert">')
    assert f'<div class="grow">{said}</div>' in err
    assert _m182_writes(snaps) == []


def test_l1_5_spares_remove_is_the_one_row_delete_style(tmp_path: Path) -> None:
    snaps = _failed_load(tmp_path, ("screens-spares.js",), "#/spares", {"spares": [_M143_SPARES]})

    assert (
        '<button class="btn btn--ghost btn--sm btn--del" aria-label="Remove Fuse kit"'
        ' data-action="sp-extra-remove" data-i="0">' in snaps["open"]["html"]
    )


def _m171_policy(policy: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "data": _M143_SPARES["data"] | {"policy": policy}}


def test_m171_spares_policy_line_names_the_catalogue_families(tmp_path: Path) -> None:
    """ADR 0047 (Proposed): the page's policy sentence names each family with its percent,
    after the kinds of library part, in the words the BOM uses for them."""
    both = {
        "percent": {"sfp": 10},
        "minimum_per_part": 1,
        "categories": ["sfp"],
        "families": ["mcb", "aux_contact", "terminal_blocks"],
        "family_percent": {"mcb": 10},
    }
    html = _failed_load(
        tmp_path, ("screens-spares.js",), "#/spares", {"spares": [_m171_policy(both)]}
    )["open"]["html"]
    assert (
        "Policy from the design basis: sfp 10%, MCBs 10%, auxiliary contacts 0%,"
        " terminal blocks 0%, rounded up, at least 1 per part." in html
    )


def test_m171_a_policy_of_families_only_is_still_a_policy(tmp_path: Path) -> None:
    only = {
        "percent": {},
        "minimum_per_part": 2,
        "categories": [],
        "families": ["terminal_blocks"],
        "family_percent": {"terminal_blocks": 5},
    }
    html = _failed_load(
        tmp_path, ("screens-spares.js",), "#/spares", {"spares": [_m171_policy(only)]}
    )["open"]["html"]
    assert (
        "Policy from the design basis: terminal blocks 5%, rounded up, at least 2 per part." in html
    )
    assert "has no spares policy" not in html


def test_g2_spares_shows_the_failure_block_when_its_list_cannot_be_read(tmp_path: Path) -> None:
    """Plan G2, M148: a failed ``spares`` call was a toast and "Reading the spares list…" for
    good. Now it is the block; Retry while still broken keeps it and returns the focus."""
    snaps = _failed_load(
        tmp_path, ("screens-spares.js",), "#/spares", {"spares": [INTERNAL]}, ("open", "retry")
    )
    block = _shows_the_block(snaps, "spares", "Could not read the spares list")
    assert "Something went wrong inside the app while reading the spares list." in block
    assert 'href="#/checks">Open Checks</a>' in block
    assert 'id="failure-copy"' in block
    assert "Reading the spares list" not in snaps["open"]["html"]
    assert "psa9" not in snaps["open"]["html"]
    assert snaps["open"]["toasts"] == []  # the block says it; no toast beside it
    assert snaps["open"]["focus"] == ["failure"]
    assert snaps["retried"]["focus"][-1] == "failure-retry"
    assert snaps["retried"]["live"] == "Still could not read the spares list."
    assert snaps["retried"]["toasts"] == []


def test_g2_spares_once_recovered_shows_the_page_with_the_focus_on_its_heading(
    tmp_path: Path,
) -> None:
    snaps = _failed_load(
        tmp_path,
        ("screens-spares.js",),
        "#/spares",
        {"spares": [INTERNAL, _M143_SPARES]},
        ("open", "retry"),
    )
    html = snaps["retried"]["html"]
    assert 'class="failure"' not in html
    assert "<h1>Spares</h1>" in html
    assert "The Spare Parts sheet." in html
    assert snaps["retried"]["focus"] == ["h1"]


def test_g2_a_spares_failure_caused_by_an_input_leads_to_its_field(tmp_path: Path) -> None:
    snaps = _failed_load(tmp_path, ("screens-spares.js",), "#/spares", {"spares": [LOCATED]})
    block = _block(snaps["open"]["html"])
    assert 'id="failure-go" data-action="failure-go"' in block
    assert "Design basis: the DC supply voltage is 0 V. Enter the battery voltage." in block


_M148_STOPPED = "The spares list stopped inside the app. Nothing was changed."
_M148_DETAIL = "psa1: busbar 'x' is not in the library catalogue"


def _m148_spares(reason: str, detail: str | None) -> dict[str, Any]:
    """The ``spares`` reply of a substation with nothing to show, and why."""
    data = {**_M143_SPARES["data"], "reason": reason, "detail": detail, "lines": []}
    return {"ok": True, "data": data}


def test_an_engine_stop_on_spares_says_so_in_words_and_keeps_the_engines_text(
    tmp_path: Path,
) -> None:
    """M148: as on Checks (polish-v07 N11.14), the sentence in words, then the engine's own
    text under it, as it often names what to fix; Copy details copies both."""
    snaps = _m143_load(
        tmp_path,
        ("screens-spares.js",),
        "#/spares",
        {"spares": [_m148_spares(_M148_STOPPED, _M148_DETAIL)]},
        ("open", "call:act=sp-copy"),
    )
    html = snaps["open"]["html"]

    assert f"<b>Nothing to show.</b> {_M148_STOPPED}<" in html
    assert "Nothing was changed.." not in html
    assert f'<div class="small muted">{_M148_DETAIL}</div>' in html
    assert "The engine stopped" not in html
    assert '<a class="btn btn--secondary btn--sm" href="#/checks">Open checks</a>' in html
    assert 'data-action="sp-copy">Copy details</button>' in html
    assert snaps["call"]["copied"] == [f"{_M148_STOPPED}\n{_M148_DETAIL}"]
    assert any("Copied" in t for t in snaps["call"]["toasts"])


def test_spares_with_input_errors_still_says_how_many_and_offers_no_copy(tmp_path: Path) -> None:
    reply = _m148_spares("2 errors in the input files", None)
    snaps = _failed_load(tmp_path, ("screens-spares.js",), "#/spares", {"spares": [reply]})
    html = snaps["open"]["html"]

    assert "<b>Nothing to show.</b> 2 errors in the input files.</div>" in html
    assert "sp-copy" not in html
    assert 'href="#/checks">Open checks</a>' in html


def test_l1_26_checks_build_preview_and_spares_have_no_inline_style() -> None:
    """polish-v07 L1.26: the screens' ``style="..."`` attributes became classes in their own
    section of styles.css (``vf-`` Checks and Build, ``wp-`` Workbook preview, ``spr-``
    Spares); each class a screen writes has a rule."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    for name, prefix in (
        ("screens-verify.js", "vf-"),
        ("screens-preview.js", "wp-"),
        ("screens-spares.js", "spr-"),
    ):
        js = (UI_DIR / name).read_text(encoding="utf-8")
        assert "style=" not in js, name
        used = {
            c
            for attr in re.findall(r'class="([^"]*)"', js)
            for c in attr.split()
            if c.startswith(prefix) and "$" not in c
        }
        assert used, name
        for cls in sorted(used):
            assert re.search(rf"\.{re.escape(cls)}\b[^-]", css), cls


def test_suggest_cables_dialog_cable_columns_and_preview_tab() -> None:
    # plan M65: Suggest cables… on Loose material, cable columns, and a Cable Schedule tab.
    loose = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")
    assert "Bridge.call('suggest_cables'" in loose
    assert "Bridge.call('accept_cables'" in loose
    assert "'fed_from', 'cable', 'note']" in loose  # Save keeps a row's cable data
    assert "<th>From</th><th>To</th><th>Cord</th>" in loose
    assert '<th class="lm-col-end">From</th>' in loose
    assert 'title="Save or discard your changes first"' in loose
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert "cablesView(d.cables)" in preview
    assert ".dialog--wide" in (UI_DIR / "styles.css").read_text(encoding="utf-8")


def _m151_suggest(tmp_path: Path, reply: dict[str, Any], *more: str) -> dict[str, dict[str, Any]]:
    """Opens Suggest cables on ``reply`` and records its body, then runs the ``more`` steps."""
    return _m151_load(
        tmp_path,
        ("screens-loose.js",),
        "#/home",
        {"suggest_cables": [reply]},
        ("open", "call:act=lm-suggest", "call:act=m151-dialog", *more),
    )


def test_an_engine_stop_on_suggest_cables_says_so_in_words_and_keeps_the_engines_text(
    tmp_path: Path,
) -> None:
    """M151 (Q161): the dialog says the suggestions stopped, in words, with the engine's own
    text under it; Copy details copies both."""
    stopped = _m151_stopped("cable suggestions")
    reply = {"ok": True, "data": {"reason": stopped, "detail": _M151_DETAIL, "rows": [],
                                  "warnings": []}}  # fmt: skip
    snaps = _m151_suggest(tmp_path, reply)
    body = next(t for t in snaps["call-last"]["toasts"] if t.startswith("body:"))

    assert f"<b>No suggestions.</b> {stopped}{_M151_MUTED}</div>" in body
    assert "Nothing was changed.." not in body
    assert "The engine stopped" not in body
    assert _M151_COPY.format("lm-suggest-copy") in body


def test_suggest_cables_copy_details_copies_the_sentence_and_the_engines_text(
    tmp_path: Path,
) -> None:
    stopped = _m151_stopped("cable suggestions")
    reply = {"ok": True, "data": {"reason": stopped, "detail": _M151_DETAIL, "rows": [],
                                  "warnings": []}}  # fmt: skip
    snaps = _m151_suggest(tmp_path, reply, "call:act=lm-suggest-copy")

    assert snaps["call-last"]["copied"] == [f"{stopped}\n{_M151_DETAIL}"]
    assert any("Copied" in t for t in snaps["call-last"]["toasts"])


def test_suggest_cables_that_cannot_be_read_still_says_why_with_no_copy(tmp_path: Path) -> None:
    refused = {"ok": False, "error": {"kind": "project_invalid", "message": "Fix the files."}}
    snaps = _m151_suggest(tmp_path, refused)
    body = next(t for t in snaps["call-last"]["toasts"] if t.startswith("body:"))

    assert "<b>No suggestions.</b> Fix the files.</div>" in body
    assert "lm-suggest-copy" not in body


def test_project_has_a_vendor_lists_tab() -> None:
    """Plan M53b: the tab, its dialog and the two endpoints."""
    proj = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    assert "['vendors', 'Vendor lists']" in proj
    assert "Bridge.call('save_vendor_list', curProject().file, i, entry)" in proj
    assert "Bridge.call('remove_vendor_list', curProject().file, i)" in proj


def test_row_notes_on_parts_panels_loose_preview_and_build() -> None:
    # plan M71: a note field on each input row, a Notes column in Preview, a Notes sheet switch.
    parts = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    assert "['note', 'Note (not printed)', () => 'None']" in parts
    editor = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "first_nn: 'int', note: 'text' }" in editor
    loose = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")
    assert "'cable', 'note']" in loose
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert "notesView(d.notes)" in preview
    assert "Preview only: never printed on the BOM" in preview
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "ACTIONS['build-notes'] = includeSheet('notes', 'Notes sheet');" in verify


def test_removing_a_used_vendor_list_asks_first_and_every_removal_offers_undo() -> None:
    """G6 (M111): a used list is removed only from a dialog naming its substations (the
    page's ``used_by`` holds their names), Cancel first; every removal's toast has Undo."""
    js = (UI_DIR / "screens-projects.js").read_text(encoding="utf-8")
    block = js[js.index("  const removeList = ") : js.index("  const reregister = ")]
    ask = block[block.index("  ACTIONS['vl-remove'] = ") :]
    assert "if (!users.length) return removeList(i);" in ask
    assert "dialog({ title: `Remove ${esc(v.name)}?`" in ask
    assert "${esc(andList(users))}" in ask
    cancel = ask.index('<button class="btn btn--secondary" data-action="close">Cancel</button>')
    assert cancel < ask.index('<button class="btn btn--danger" data-action="vl-remove-do"')
    assert "{ closeDialog(); removeList(Number(el.dataset.i)); }" in ask
    remove = block[: block.index("  ACTIONS['vl-remove'] = ")]
    assert "Bridge.call('remove_vendor_list', curProject().file, i).then((r) => {" in remove
    assert (
        "toast(`Removed ${v.name}`, 'trash', "
        "() => Bridge.call('restore_vendor_list', file, r.removed)"
    ) in remove
    assert 'style="' not in block


def test_ied_schedule_sheet_switch_and_preview_tab() -> None:
    # plan M80: an optional IED Schedule sheet, chosen on Build, previewed as a tab.
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "ACTIONS['build-ieds'] = includeSheet('ied_schedule', 'IED Schedule sheet');" in verify
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert "iedView(d.ied_schedule)" in preview


def test_mark_as_revised_in_preview_and_the_change_list_on_build_as_issued() -> None:
    # plan M79: Preview marks a row for the next issue; Build as issued lists the changes first.
    preview = (UI_DIR / "screens-preview.js").read_text(encoding="utf-8")
    assert "['revision_marks'], marks.length ? marks : null" in preview
    assert 'data-action="pv-mark"' in preview
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "Bridge.call('issue_changes', S.project.file, S.sub," in verify
    assert "${changeList(c)}" in verify


def test_export_pdf_after_a_build() -> None:
    # plan M78, ADR 0039: Export PDF lists the sheets and the renderer, built-in by default.
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert 'data-action="build-pdf">Export PDF…</button>' in verify
    assert "Bridge.call('pdf_options', B.result.path)" in verify
    assert 'name="pdf-engine" value="builtin" checked' in verify
    assert "Bridge.call('export_pdf', B.result.path," in verify


def _build_js(result: dict[str, Any], tmp_path: Path, *, open_on: bool = True) -> Any:
    """Runs Build's result banner `done(r)` and its `build()` in node on a `build_workbook`
    reply. Returns the banner's HTML, the bridge calls and the toasts (plan G10)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    js = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    starts = ("  const esc = ", "  const banner = ", "  const plural = ", "  const breakable = ")
    helpers = [
        line
        for line in (*ui.splitlines(), *js.splitlines())
        if line.startswith((*starts, "  const kb = "))
    ]
    done = js[js.index("  function done(r) {") : js.index("  const keep = ")]
    build = js[js.index("  function build(replace") : js.index("  function confirmReplace()")]
    names = js[js.index("  const CHECKS = {") : js.index("};", js.index("  const CHECKS = {")) + 2]
    script = tmp_path / "build-result.js"
    script.write_text(
        'const icon = (n) => `<i data-icon="${n}"></i>`;\n'
        + f"{names}\n"
        + "\n".join(helpers)
        + f"\n{done}\n{build}\n"
        f"const R = {json.dumps(result)};\n"
        f"const B = {{ open: {json.dumps(open_on)}, compare: false }};\n"
        "const S = { project: { file: 'project.yaml' }, sub: 'gis01' };\n"
        "const calls = [], toasts = [], keep = () => {}, reload = () => {};\n"
        "const App = { render: () => {}, preview: { reload: () => {} } };\n"
        "const Bridge = { call: (name) => { calls.push(name);"
        " return Promise.resolve(name === 'build_workbook' ? R : null); } };\n"
        "const toast = (text, kind) => toasts.push(text);\n"
        "build();\n"
        "setTimeout(() => console.log(JSON.stringify({ html: done(R), calls, toasts })), 0);\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _built(failed: int, *, not_issued: str | None = None) -> dict[str, Any]:
    """A `build_workbook` reply with `failed` failed checks, one warning and one pass."""
    items = [
        {"check": "dc_main", "status": "fail", "panel_id": "psa1", "message": f"failure {n}"}
        for n in range(1, failed + 1)
    ]
    items += [
        {"check": "airflow", "status": "warn", "panel_id": "psa2", "message": "a warning"},
        {"check": "airflow", "status": "pass", "panel_id": "psa3", "message": "a pass"},
    ]
    return {
        "path": "C:/out/Rev02.xlsx",
        "size": 120000,
        "sheets": ["PSA1", "Power Consumption"],
        "checks": {"failed": failed > 0, "failed_count": failed, "items": items},
        "revisions": None,
        "record_warning": None,
        "issued": None,
        "not_issued": not_issued,
    }


def test_g10_a_build_with_failed_checks_is_a_red_alert_that_says_do_not_issue(
    tmp_path: Path,
) -> None:
    """Plan G10, docs/ui/states.md 6.1: the words are the page's, exactly."""
    html = _build_js(_built(3), tmp_path)["html"]
    assert html.startswith('<div class="banner banner--bad" role="alert">')
    assert "<b>Written with 3 failed checks. Do not issue.</b>" in html
    assert "It was not opened because checks failed." in html
    assert "banner--ok" not in html
    assert "banner--warn" not in html
    assert "Workbook written." not in html
    one = _build_js(_built(1), tmp_path)["html"]
    assert "<b>Written with 1 failed check. Do not issue.</b>" in one


def test_g10_the_count_of_failed_checks_is_the_engines() -> None:
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "r.checks.failed_count" in verify
    assert "r.checks.failed ?" not in verify


def test_g10_the_failed_checks_come_first_then_the_file_then_the_rest(tmp_path: Path) -> None:
    html = _build_js(_built(2), tmp_path)["html"]
    banner_end = html.index('data-action="build-open"')
    failures = [html.index("failure 1"), html.index("failure 2")]
    assert banner_end < failures[0] < failures[1]
    path, pdf = html.index("path-line"), html.index("Export PDF")
    assert failures[1] < path < pdf < html.index("a warning")
    # Show in folder first; Open workbook stays, as a secondary button.
    assert html.index('data-action="build-show"') < html.index('data-action="build-open"')
    assert 'btn--secondary btn--sm" data-action="build-open"' in html
    assert "btn--primary" not in html


def test_g10_a_refused_issue_says_so_in_the_red_banner(tmp_path: Path) -> None:
    html = _build_js(_built(2, not_issued="Rev 02 was not recorded as issued."), tmp_path)["html"]
    head = html[: html.index("</div>")]
    assert (
        "<b>Written with 2 failed checks. Do not issue.</b> Rev 02 was not recorded as issued."
        in head
    )
    assert "banner--warn" not in html


def test_g10_a_workbook_with_failed_checks_is_not_opened_by_itself(tmp_path: Path) -> None:
    run = _build_js(_built(1), tmp_path, open_on=True)
    assert run["calls"] == ["build_workbook"]
    assert run["toasts"] == []  # the alert says it; no "Draft written" toast


def test_g10_a_build_with_no_failed_check_is_as_before(tmp_path: Path) -> None:
    run = _build_js(_built(0), tmp_path, open_on=True)
    assert run["calls"] == ["build_workbook", "open_file"]
    assert run["toasts"] == ["Draft written"]  # plan G11's word for a draft
    html = run["html"]
    assert html.startswith('<div class="banner banner--ok" role="status">')
    assert "<b>Draft written.</b>" in html
    assert 'btn--primary btn--sm" data-action="build-open">Open workbook' in html
    assert "Do not issue" not in html
    assert "not opened" not in html
    assert _build_js(_built(0), tmp_path, open_on=False)["calls"] == ["build_workbook"]


def test_c11_c13_builds_lines_name_the_panel_and_the_item_and_say_passed(tmp_path: Path) -> None:
    """polish-v07 C11 and C13: "PSA Cabinet - 001 · Main MCB rating: …", and "N passed"."""
    built = _built(0)
    built["checks"]["items"] = [
        {"check": "override", "status": "warn", "panel_id": "psa1", "subject": "main_mcb",
         "panel_name": "PSA Cabinet - 001", "label": "Main MCB rating",
         "message": "6 A instead of the automatic 10 A"},
        {"check": "branch_mcb", "status": "warn", "panel_id": "psa2", "subject": "PSA2-GW PS1",
         "panel_name": "PSA Cabinet - 002", "label": None, "message": "a warning"},
        {"check": "airflow", "status": "pass", "panel_id": "psa3", "message": "a pass"},
    ]  # fmt: skip
    html = _build_js(built, tmp_path)["html"]

    assert (
        "<span>PSA Cabinet - 001 · Main MCB rating: 6 A instead of the automatic 10 A</span>"
        in html
    )
    assert (
        "<span>PSA Cabinet - 002 · Branch MCB covers the device · PSA2-GW PS1: a warning</span>"
        in html
    )
    assert "3 checks: 1 passed, 2 to read." in html
    for key in ("psa1", "psa2", "main_mcb"):
        assert key not in html, key


def _verify_js(tmp_path: Path, start: str, end: str, body: str) -> Any:
    """Runs the part of screens-verify.js from `start` to `end` in node, then `body`, which
    prints its answer as JSON (plan G11)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    js = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    helpers = [
        line
        for line in (*ui.splitlines(), *js.splitlines())
        if line.startswith(("  const esc = ", "  const plural = "))
    ]
    script = tmp_path / "verify-part.js"
    script.write_text(
        'const icon = (n) => `<i data-icon="${n}"></i>`;\n'
        + "\n".join(helpers)
        + f"\n{js[js.index(start) : js.index(end)]}\n{body}\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _issue_line(tmp_path: Path, targets: list[dict[str, Any]]) -> list[str]:
    body = f"console.log(JSON.stringify({json.dumps(targets)}.map(issueLine)));"
    return _verify_js(tmp_path, "  const MONTHS = ", "  function buttons(", body)  # type: ignore[no-any-return]


def _facts(rev: str | None, issued: Any = None, last: Any = None, edited: Any = None) -> Any:
    issue = {"refusal": None, "issued": issued, "last": last, "edited": edited}
    return {"revision": rev, "issue": issue}


def test_g11_the_issue_line_is_one_of_the_four_sentences(tmp_path: Path) -> None:
    """docs/ui/states.md 5.5: the engine gives the facts, the page the exact words."""
    a, b = {"rev": "A", "date": "2026-11-12"}, {"rev": "B", "date": "2026-11-12"}
    lines = _issue_line(
        tmp_path,
        [
            _facts("A"),
            _facts("B", last=a),
            _facts("B", issued=b, last=b, edited=False),
            _facts("B", issued=b, last=b, edited=True),
        ],
    )
    assert lines == [
        "Rev A. Not issued yet.",
        "Rev B, not issued yet. Last issued: Rev A, 12 Nov 2026.",
        "Rev B was issued on 12 Nov 2026. Nothing has changed since.",
        "Rev B was issued on 12 Nov 2026. This substation was edited since.",
    ]


def test_g11_an_issue_that_cannot_tell_claims_no_change_either_way(tmp_path: Path) -> None:
    """A record from before G11 keeps no fingerprint: `edited` is null and the line says
    only what is known. With no rev (the files do not load) there is no line."""
    old = {"rev": "02", "date": "2026-01-05"}
    lines = _issue_line(tmp_path, [_facts("02", issued=old, last=old), _facts(None)])
    assert lines == ["Rev 02 was issued on 5 Jan 2026.", ""]


def test_g11_the_issue_line_sits_under_the_title_before_the_buttons() -> None:
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    line = '${line ? `<p class="build-issue-line" aria-live="polite">${line}</p>` : \'\'}'
    assert line in verify
    assert verify.index(line) < verify.index("${buttons(t, errors, busy)}")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert re.search(r"\.build-issue-line \{[^}]*font-size: 13px;", css)


def _m182_assumed(n: int) -> dict[str, Any]:
    """A run_checks reply, Ready, whose one warning is the design basis with `n` values
    assumed (checks.assumed_basis_checks, ADR 0046)."""
    item = {"check": "design_basis", "status": "warn", "panel_id": None, "subject": None,
            "message": f"Design basis not confirmed: {n} values are assumed.",
            "values": {"field": "design_basis.dc_voltage_v", "assumed": n}}  # fmt: skip
    reply = _g9_checks("ready", warnings=1)
    return {**reply, "data": {**reply["data"], "engine": {"run": True, "failed": False,
                                                          "items": [item]}}}  # fmt: skip


def _m182_build(tmp_path: Path, checks: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Build on `checks`, then Build as issued…; the dialog is the last step's toast."""
    return _m143_load(
        tmp_path,
        ("screens-verify.js",),
        "#/build",
        {"build_target": [BUILD_TARGET], "run_checks": [checks],
         "issue_changes": [{"ok": True, "data": {"previous": None, "rows": []}}]},
        # the second action changes nothing; it records the dialog the first one opened
        ("open", "call:act=build-issue", "call:act=build-open-toggle"),
        {"build-open-toggle": {"checked": True}},
    )  # fmt: skip


def test_m182_builds_issue_line_says_how_many_design_values_are_still_assumed(
    tmp_path: Path,
) -> None:
    """States.md 5.5 and 6.5: the clause follows the issue line's sentence; the count is
    the design basis warning's. It informs: the buttons stay as they are."""
    html = _m182_build(tmp_path, _m182_assumed(4))["open"]["html"]
    assert (
        '<p class="build-issue-line" aria-live="polite">Rev 02. Not issued yet. '
        "4 design values are still assumed.</p>" in html
    )
    actions = html[html.index('<div class="build-actions">') :]
    assert " disabled" not in actions
    one = _m182_build(tmp_path, _m182_assumed(1))["open"]["html"]
    assert "Rev 02. Not issued yet. 1 design value is still assumed.</p>" in one


def test_m182_with_no_assumed_value_the_issue_line_is_as_before(tmp_path: Path) -> None:
    """A confirmed design basis (its pass) and no design basis item add nothing."""
    confirmed = _m182_assumed(0)
    confirmed["data"]["engine"]["items"][0].update(status="pass", values={})
    for reply in (confirmed, CHECKS_PAGE):
        snaps = _m182_build(tmp_path, reply)
        line = '<p class="build-issue-line" aria-live="polite">Rev 02. Not issued yet.</p>'
        assert line in snaps["open"]["html"]
        (dialog,) = [t for t in snaps["call-last"]["toasts"] if t.startswith("dialog:")]
        assert "Description" in dialog
        assert "assumed" not in dialog


def test_m182_build_as_issued_repeats_the_assumed_values_above_its_description(
    tmp_path: Path,
) -> None:
    """States.md 5.5: the dialog repeats the clause above its description field; it does
    not refuse (open question 6)."""
    (dialog,) = [
        t for t in _m182_build(tmp_path, _m182_assumed(2))["call-last"]["toasts"]
        if t.startswith("dialog:")
    ]  # fmt: skip
    said = dialog.index('<p class="small">2 design values are still assumed.</p>')
    assert said < dialog.index("Description")
    assert 'data-action="build-issue-do">Build as issued</button>' in dialog


def _buttons(tmp_path: Path, refusal: str | None, errors: int) -> str:
    target = {**_facts("02"), "issue": {**_facts("02")["issue"], "refusal": refusal}}
    body = f"console.log(JSON.stringify(buttons({json.dumps(target)}, {errors}, false)));"
    return _verify_js(tmp_path, "  function buttons(", "  function done(r) {", body)  # type: ignore[no-any-return]


def test_g11_the_buttons_read_build_a_draft_and_build_as_issued(tmp_path: Path) -> None:
    """D2 (a): the draft is the main button. Each says on the page what it does."""
    html = _buttons(tmp_path, None, 0)
    assert 'class="btn btn--primary" data-action="build-run"' in html
    assert '<i data-icon="build"></i>Build a draft</button>' in html
    assert 'class="btn btn--secondary" data-action="build-issue"' in html
    assert ">Build as issued…</button>" in html
    assert "Writes the workbook to check or share. Nothing is recorded." in html
    assert "Writes the workbook, then records Rev 02 as issued." in html
    assert "title=" not in html  # no tooltip
    assert "disabled" not in html
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "Build workbook" not in verify


def test_g11_a_button_that_cannot_be_used_says_why_beside_it(tmp_path: Path) -> None:
    issued = _buttons(tmp_path, "Rev 02 is already issued; change it first.", 0)
    assert issued.count(" disabled") == 1
    assert "Rev 02 is already issued. Start the next revision to issue again." in issued  # M170
    assert "then records Rev 02" not in issued
    blocked = _buttons(tmp_path, None, 2)
    assert blocked.count(" disabled") == 2
    # polish-v07 L1.11: the readiness banner says why; each button is described by it
    assert blocked.count(' b-readiness"') == 2
    assert "Unavailable until" not in blocked


def test_m170_an_issued_rev_offers_start_the_next_revision_beside_the_buttons(
    tmp_path: Path,
) -> None:
    """Gap-closure N15, decision D2: the draft stays the main button; the next revision is
    a secondary button, shown only while the register's rev is issued."""
    issued = _buttons(tmp_path, "Rev 02 is already issued.", 0)
    assert 'class="btn btn--primary" data-action="build-run"' in issued
    assert (
        '<button class="btn btn--secondary" data-action="build-next-rev" '
        'aria-describedby="b-next-does"  id="b-next-rev">Start the next revision…</button>'
    ) in issued
    assert (
        '<span class="muted small" id="b-next-does">Sets a new revision and issue date on each '
        "document of this substation.</span>"
    ) in issued
    assert issued.index('data-action="build-issue"') < issued.index("build-next-rev")
    assert "build-next-rev" not in _buttons(tmp_path, None, 0)


def _next_rev_body(tmp_path: Path, documents: list[dict[str, Any]]) -> str:
    stubs = """const editable = (h) => h, banner = (k, t) => t;
const input = (id, v, o = {}) => `<input id="${id}" value="${esc(v)}"${
  o.placeholder ? ` placeholder="${o.placeholder}"` : ''}>`;
const field = (label, control, help) => `<label>${label}</label>${control}<span>${help}</span>`;
"""  # fmt: skip
    d = {"documents": documents, "today": "2026-11-29"}
    body = stubs + f"process.stdout.write(JSON.stringify(nextRevBody({json.dumps(d)})));"
    return _verify_js(tmp_path, "  function nextRevBody(", "  ACTIONS['build-next-rev'] = ", body)  # type: ignore[no-any-return]


def _doc(name: str, rev: str, next_rev: str | None, doc_no: str = "D-001") -> dict[str, Any]:
    return {"key": name, "name": name, "doc_no": doc_no, "rev": rev,
            "issue_date": "2026-10-28", "next": next_rev, "main": False}  # fmt: skip


def test_m170_the_next_revision_dialog_lists_each_document_now_and_next(tmp_path: Path) -> None:
    html = _next_rev_body(
        tmp_path, [_doc("BOM sheets", "02", "03"), _doc("D-002", "00", "01", doc_no="D-002")]
    )
    assert '<th scope="col">Document</th><th scope="col">Rev now</th>' in html
    assert '<th scope="col">Date now</th><th scope="col">New rev</th>' in html
    # a titled document shows its number under the title; one without shows the number once
    assert 'BOM sheets<div class="small muted mono">D-001</div>' in html
    assert html.count("D-002") == 2  # its cell and the input's label
    assert '<td class="mono">02</td><td class="mono vf-nowrap">2026-10-28</td>' in html
    assert '<label class="sr-only" for="nr-rev-0">New revision, BOM sheets</label>' in html
    assert '<input id="nr-rev-0" value="03">' in html
    assert '<input id="nr-rev-1" value="01">' in html
    assert '<label>New issue date</label><input id="nr-date" value="2026-11-29">' in html
    assert "Written as YYYY-MM-DD. Today unless you change it;" in html
    assert "cannot tell" not in html


def test_m170_a_revision_no_rule_advances_is_asked_for_not_guessed(tmp_path: Path) -> None:
    html = _next_rev_body(tmp_path, [_doc("BOM sheets", "Z", None), _doc("Heat", "00", "01")])
    assert '<input id="nr-rev-0" value="" placeholder="Type it">' in html
    assert (
        "Type the new revision where it is empty: the app cannot tell what comes after Rev Z."
        in html
    )


def test_m170_start_the_next_revision_writes_once_and_offers_undo() -> None:
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    # M180: the dialog opens for a given substation, so Project > Documents can open it too
    assert "ACTIONS['build-next-rev'] = () => App.nextRevision(S.sub);" in verify
    assert "Bridge.call('next_revision', S.project.file, sub)" in verify
    assert "Bridge.call('start_next_revision', file, sub, revs, " in verify
    assert "Bridge.call('restore_revisions', file, sub, r.before)" in verify
    assert "toast(`Next revision started: Rev ${r.target.revision}`, 'check', () =>" in verify
    assert ">Start the next revision</button>" in verify  # the dialog's primary action
    # the file name follows the new rev unless the engineer typed another
    assert "if (B.name === B.auto) B.name = t.file_name || '';" in verify


def test_g11_an_issue_reads_rev_issued_with_the_recorded_rev(tmp_path: Path) -> None:
    run = _build_js({**_built(0), "issued": {"rev": "B", "file": "out/B.xlsx"}}, tmp_path)
    html = run["html"]
    head = html[: html.index("</div>")]
    assert "<b>Rev B issued.</b> The next build compares with it." in head
    assert "banner--ok" in head
    assert "draft" not in html.lower()
    assert "Recorded Rev" not in html  # one banner, not two
    assert run["toasts"] == ["Rev B issued"]


def test_g11_a_draft_never_says_issued(tmp_path: Path) -> None:
    html = _build_js(_built(0), tmp_path)["html"]
    assert "<b>Draft written.</b>" in html
    assert "issued" not in html


def test_g11_the_last_result_clears_when_the_inputs_change(tmp_path: Path) -> None:
    """The result stands while the target's inputs are the build's; while they are read
    again after a save or a change on disk, it is hidden; then it stays or clears."""
    body = """const B = { state: 'done', result: { inputs: 'a' }, recheck: false };
const seen = [];
seen.push(settle({ state: 'loaded', data: { inputs: 'a' } }), B.state);
B.recheck = true;
seen.push(settle({ state: 'loading', data: { inputs: 'a' } }), B.state);
seen.push(settle({ state: 'loaded', data: { inputs: 'a' } }), B.state);
B.recheck = true;
seen.push(settle({ state: 'loaded', data: { inputs: 'b' } }), B.state, B.result);
console.log(JSON.stringify(seen));"""
    seen = _verify_js(tmp_path, "  function settle(c) {", "  App.onDiskChange(() => { B.", body)
    assert seen == [True, "done", False, "done", True, "done", True, "ready", None]


def test_g11_a_save_anywhere_or_a_change_on_disk_reads_the_inputs_again() -> None:
    verify = (UI_DIR / "screens-verify.js").read_text(encoding="utf-8")
    assert "App.onDiskChange(() => { B.recheck = true; });" in verify
    assert (
        "window.addEventListener('hashchange', () => { if (App.route().a === 'build' && "
        "cache.target && cache.target.state === 'loaded') { B.recheck = true; reload('target');"
        " App.render(); } });"
    ) in verify  # coming back from a screen that saved
    assert "shown = settle(c)" in verify
    assert "if (B.state === 'done' && shown) result = done(B.result);" in verify
    assert ".then(() => { B.recheck = true; reload('target');" in verify  # a sheet switch


def test_g2_build_shows_the_failure_block_when_the_substation_cannot_be_read(
    tmp_path: Path,
) -> None:
    """Plan G2: Build shares `waiting()` with Checks, so it was the seventh dead end."""
    snaps = _failed_load(
        tmp_path, ("screens-verify.js",), "#/build", {"build_target": [INTERNAL]}, ("open", "retry")
    )
    block = _shows_the_block(snaps, "build_target", "Could not read the substation for the build")
    assert 'href="#/checks">Open Checks</a>' in block


BUILD_TARGET: dict[str, Any] = {
    "ok": True,
    "data": {
        "file_name": "Rev02.xlsx",
        "folder": "C:/p/gis01/out",
        "exists": False,
        "sheets": [{"name": "PSA1", "cabinet": "PSA Cabinet - 001"}],
        "library": {"name": "psa-devices", "version": "1.0.0"},
        "revision": "02",
        "flags": 0,
        "include": [],
        "issue": {"refusal": None, "record": None, "issued": None, "last": None, "edited": None},
        "inputs": "abc",
        "problems": [],
    },
}
OPEN_CHECKS = '<a class="btn btn--secondary btn--sm" href="#/checks">Open Checks</a>'


@pytest.mark.parametrize(
    ("reply", "line", "disabled"),
    [
        (
            _g9_checks("blocked", errors=2),
            '<div class="banner banner--bad" role="alert">',
            2,
        ),
        (
            _g9_checks("blocked", errors=2),
            "<b>2 errors block the build.</b> Fix them under Checks, then come back.</div>"
            + OPEN_CHECKS,
            2,
        ),
        (
            _g9_checks("do_not_issue", failed=3),
            "<b>3 checks failed. Do not issue.</b> You can build a draft; Build as issued… will"
            " refuse.</div>" + OPEN_CHECKS,
            0,
        ),
        (
            _g9_checks("partly_checked", skipped=4),
            '<div class="banner banner--info" role="status">',
            0,
        ),
        (
            _g9_checks("partly_checked", skipped=4),
            "<b>4 checks skipped.</b> Build a draft to read the full report.</div>" + OPEN_CHECKS,
            0,
        ),
        (
            _g9_checks("blocked", delay=1000, errors=2),
            "<b>Not checked yet.</b> The build runs its own check report.</div>" + OPEN_CHECKS,
            0,
        ),
    ],
)
def test_g9_the_build_line_and_buttons_read_the_same_readiness(
    tmp_path: Path, reply: dict[str, Any], line: str, disabled: int
) -> None:
    """States.md 5.5: Blocked disables both buttons; Do not issue keeps the draft (G10, G11);
    Not checked never disables Build a draft."""
    snaps = _failed_load(
        tmp_path,
        ("screens-verify.js",),
        "#/build",
        {"build_target": [BUILD_TARGET], "run_checks": [reply]},
    )
    html = snaps["open"]["html"]
    assert line in html
    actions = html[html.index('<div class="build-actions">') :]
    assert actions.count(" disabled") == disabled
    if disabled:  # polish-v07 L1.11: the banner says why, the buttons point at it
        assert actions.count('aria-describedby="b-draft-does b-readiness"') == 1


def test_g9_a_ready_build_has_no_readiness_line(tmp_path: Path) -> None:
    snaps = _failed_load(
        tmp_path,
        ("screens-verify.js",),
        "#/build",
        {"build_target": [BUILD_TARGET], "run_checks": [_g9_checks("ready", warnings=2)]},
    )
    html = snaps["open"]["html"]
    head = html[: html.index('<div class="build-grid')]
    assert "banner" not in head
    assert 'class="build-grid"' in html  # no gap above the form without a line


def test_g9_build_shows_checks_could_not_run_with_retry(tmp_path: Path) -> None:
    snaps = _failed_load(
        tmp_path,
        ("screens-verify.js",),
        "#/build",
        {"build_target": [BUILD_TARGET], "run_checks": [INTERNAL, CHECKS_PAGE]},
        ("open", "retry"),
    )
    block = _block(snaps["open"]["html"])
    assert "<span>Checks could not run</span></h2>" in block
    assert 'id="failure-retry" data-action="failure-retry"' in block
    assert 'data-action="build-run"' in snaps["open"]["html"]  # the form stays below the block
    assert _page_calls(snaps["retried"]["calls"], "run_checks") == ["run_checks"]
    assert 'class="failure"' not in snaps["retried"]["html"]


def test_g9_build_reads_its_target_once_on_arrival(tmp_path: Path) -> None:
    """Plan G2's open end: the arrival reloads the target only when it was already loaded."""
    snaps = _failed_load(
        tmp_path,
        ("screens-verify.js",),
        "#/build",
        {"build_target": [BUILD_TARGET], "run_checks": [CHECKS_PAGE]},
        ("open", "leave", "open"),
    )
    assert snaps["open"]["calls"].count("build_target") == 1
    assert snaps["open-last"]["calls"].count("build_target") == 1  # back: read again, once


def test_n17_8_builds_switches_are_two_groups_saved_and_this_build_only(tmp_path: Path) -> None:
    """polish-v07 N17.8: the three sheet switches are saved with the substation and say so,
    with a toast when one changes; the other two are for this build only."""
    target = {"ok": True, "data": {**BUILD_TARGET["data"], "include": ["notes"]}}
    snaps = _m143_load(
        tmp_path,
        ("screens-verify.js", "screens-preview.js"),  # a saved switch reloads the preview
        "#/build",
        {"build_target": [target], "run_checks": [CHECKS_PAGE],
         "set_substation_field": [{"ok": True, "data": {}}]},
        ("open", "call:act=build-summary", "call:act=build-notes"),
        {"build-summary": {"checked": True}, "build-notes": {"checked": False}},
    )  # fmt: skip
    html = snaps["open"]["html"]

    saved = html.index("Saved with this substation: every build includes these")
    once = html.index("This build only: not remembered")
    for switch in ("b-summary", "b-notes", "b-ieds"):
        assert saved < html.index(f'id="{switch}"') < once, switch
    for switch in ("b-compare", "b-previous", "b-open"):
        assert once < html.index(f'id="{switch}"'), switch
    assert '<span class="label" id="b-saved-label">Optional sheets</span>' in html
    assert '<span class="label" id="b-once-label">This build</span>' in html
    assert ">Options<" not in html
    assert any("Summary BOM sheet added to every build" in t for t in snaps["call"]["toasts"])
    assert any("Notes sheet left out of every build" in t for t in snaps["call-last"]["toasts"])


def test_l1_11_a_blocked_build_points_its_buttons_at_the_banner(tmp_path: Path) -> None:
    """polish-v07 L1.11: the banner says why; the disabled buttons are described by it and
    no second sentence sits beside them."""
    snaps = _failed_load(
        tmp_path,
        ("screens-verify.js",),
        "#/build",
        {"build_target": [BUILD_TARGET], "run_checks": [_g9_checks("blocked", errors=2)]},
    )
    html = snaps["open"]["html"]

    assert '<div id="b-readiness"><div class="banner banner--bad" role="alert">' in html
    assert 'data-action="build-run" aria-describedby="b-draft-does b-readiness" disabled' in html
    assert 'data-action="build-issue" aria-describedby="b-issue-does b-readiness" disabled' in html


def _m151_build(tmp_path: Path, error: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Build a draft, refused with ``error``, then its Copy details."""
    return _m143_load(
        tmp_path,
        ("screens-verify.js",),
        "#/build",
        {"build_target": [BUILD_TARGET], "run_checks": [CHECKS_PAGE],
         "build_workbook": [{"ok": False, "error": error}]},
        ("open", "call:act=build-run", "call:act=build-copy"),
    )  # fmt: skip


def test_an_engine_stop_on_build_says_so_in_words_and_keeps_the_engines_text(
    tmp_path: Path,
) -> None:
    """M151 (Q161): the refusal's first line is the sentence, its second the engine's own
    text, shown under it as on Checks; Copy details copies both."""
    stopped = _m151_stopped("build")
    snaps = _m151_build(tmp_path, {"kind": "engine", "message": f"{stopped}\n{_M151_DETAIL}"})
    html = snaps["call"]["html"]

    assert f"<b>The workbook was not written.</b> {stopped}{_M151_MUTED}</div>" in html
    assert _M151_COPY.format("build-copy") in html
    assert "The engine stopped" not in html
    assert snaps["call-last"]["copied"] == [f"{stopped}\n{_M151_DETAIL}"]


def test_a_build_refused_for_another_reason_still_says_it_on_one_line(tmp_path: Path) -> None:
    message = "The workbook was not written: disk full"
    html = _m151_build(tmp_path, {"kind": "write", "message": message})["call"]["html"]

    assert f"<b>The workbook was not written.</b> {message}</div></div>" in html
    assert "build-copy" not in html
    assert "Unavailable until" not in html


def _actions_run(tag: str, action: str, event: str, tmp_path: Path) -> list[str]:
    """Runs ui.js's page-wide event handlers in node: one `event` on a `tag` element that
    carries `data-action`. Returns the actions that ran."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    source = js[js.index("  /* ---------- events ---------- */") : js.index("  ACTIONS.tab = ")]
    script = tmp_path / "events.js"
    script.write_text(
        "const ran = [], listeners = {};\n"
        "const document = { addEventListener: (type, f) => (listeners[type] ||= []).push(f) };\n"
        "const ACTIONS = new Proxy({}, { get: (_, name) => () => ran.push(name) });\n"
        "const S = { dirty: true }, $ = () => ({ innerHTML: '' }), $$ = () => [];\n"
        f"{source}\n"
        "const target = {\n"
        f"  tagName: {json.dumps(tag)}, dataset: {{ action: {json.dumps(action)} }},\n"
        "  closest(selector) {\n"
        '    const m = /^(select)?\\[data-action(?:="([^"]+)")?\\]$/.exec(selector);\n'
        "    if (!m) return null;\n"
        "    if (m[1] && this.tagName !== 'SELECT') return null;\n"
        "    return m[2] && m[2] !== this.dataset.action ? null : this;\n"
        "  },\n"
        "};\n"
        f"(listeners[{json.dumps(event)}] || []).forEach((f) => f({{ target, key: '' }}));\n"
        "console.log(JSON.stringify(ran));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)  # type: ignore[no-any-return]


def test_clicking_a_select_does_not_run_its_action(tmp_path: Path) -> None:
    """plan M82: the click that opens the substation list is not a choice. Running the switch
    on it redrew the window and shut the list unless the mouse button was held."""
    assert _actions_run("SELECT", "sub-switch", "click", tmp_path) == []


def test_choosing_in_a_select_runs_its_action_once(tmp_path: Path) -> None:
    # plan M82: the substation switch and Preview's group filter both act on `change`.
    assert _actions_run("SELECT", "sub-switch", "change", tmp_path) == ["sub-switch"]
    assert _actions_run("SELECT", "pv-grp", "change", tmp_path) == ["pv-grp"]


def test_clicking_a_button_still_runs_its_action(tmp_path: Path) -> None:
    assert _actions_run("BUTTON", "theme", "click", tmp_path) == ["theme"]


def test_the_part_picker_offers_the_rows_own_choices_by_make_and_model() -> None:
    # plan M83, Q74 (a), Q82: the row's own list, named by make and model, Search all parts.
    js = (UI_DIR / "screens-parts.js").read_text(encoding="utf-8")
    assert "const nameOf = (o) => [o.make, o.model].filter(Boolean).join(' ') || o.part_id;" in js
    assert "`${TIER[o.tier]}-tier alternative to ${nameOf(o.replaces)}`" in js
    assert "${esc(o.part_id)}${o.make" not in js  # the library id is not the name
    assert '<span class="mono">${esc(o.part_id)}' not in js
    # plan N19: the row's choices, then the parts it does not offer with the API's reasons,
    # which replace Search all parts (Q153 (3) (a))
    assert "rowList(opts, r.choices, r.picker, shown(key), libName())" in js
    assert "rowList(opts, d.choices, d.picker, UI.fresh[j].part_id, libName())" in js
    picker = PICKER.read_text(encoding="utf-8")  # plan Q184: the picker's own file
    assert "'Search all parts'" not in js + picker
    assert "`Show ${plural2(n)} not offered for this row`" in picker
    assert "esc(o.reason)" in picker
    # two parts that share a make and model show their ids (Q82), and a role when it spans
    assert "dup[name] > 1" in picker
    # Add a device: the API gives the role and the parts (a Switch makes an EXT switch)
    assert "opts = c.choices" in js
    assert "ROLE_OF" not in js


LIBRARY = UI_DIR / "screens-library.js"


def _shipped_library_rows() -> list[dict[str, object]]:
    """The shipped library's parts as the Library page's `row()` keeps them (plan M84)."""
    from bomgen.io.loader import load_library
    from bomgen.library_store.alternatives import alternative_of

    library = load_library(REPO / "data" / "library" / "psa-devices.yaml")
    original_of = alternative_of(library)
    rows = []
    for device in library.devices:
        d = device.model_dump(mode="json")
        rows.append(
            {
                "id": d["part_id"],
                "make": d["make"] or "",
                "model": d["model"] or "",
                "desc": d["description_template"],
                "cat": d["category"],
                "level": d["purdue_level"],
                "tier": d["tier"],
                "of": original_of.get(d["part_id"]),
            }
        )
    return rows


def _library_js(call: str, rows: list[dict[str, object]], tmp_path: Path) -> Any:
    """Runs `call`, a JS expression over `all` (the given rows), against the Devices table's
    helpers in screens-library.js, in node."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = LIBRARY.read_text(encoding="utf-8")
    source = js[js.index('  /* "SEL SEL-2730M" reads') : js.index("  const F = {")]
    script = tmp_path / "library-rows.js"
    script.write_text(
        "const esc = (s) => String(s == null ? '' : s);\n"
        f"{source}\nconst all = {json.dumps(rows)};\n"
        f"console.log(JSON.stringify({call}));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _shown(rows: list[dict[str, Any]]) -> list[tuple[str, int]]:
    return [(r["d"]["id"], r["depth"]) for r in rows]


def test_the_library_table_opens_on_originals(tmp_path: Path) -> None:
    """plan M84, Ali's v0.5.0 point 3: one row per device, its alternatives folded under it."""
    parts = _shipped_library_rows()

    rows = _library_js("libraryRows(all, () => true)", parts, tmp_path)

    originals = [p["id"] for p in parts if not p["tier"]]
    assert _shown(rows) == [(i, 0) for i in originals]
    assert len(rows) == 129  # 433 parts less 304 alternatives (plan M153)
    ext = next(r for r in rows if r["d"]["id"] == "SEL-2730M-EXT")
    assert (ext["kids"], ext["open"]) == (6, False)


def test_an_original_lists_its_alternatives_by_tier(tmp_path: Path) -> None:
    parts = _shipped_library_rows()

    rows = _library_js(
        "libraryRows(all, () => true, { toggled: ['SEL-2730M-EXT'] })"
        ".map((r) => ({ ...r, sub: rowSub(r) }))",
        parts,
        tmp_path,
    )

    at = _shown(rows).index(("SEL-2730M-EXT", 0))
    under = rows[at + 1 : at + 7]
    # by make, then tier: the Siemens low tier came last in the library (an addition)
    assert [(r["d"]["id"], r["depth"]) for r in under] == [
        (f"SEL-2730M-EXT.{make}-{tier}", 1)
        for make in ("MOXA", "SIEMENS")
        for tier in ("LOW", "MID", "HIGH")
    ]
    assert [r["sub"] for r in under] == ["Low tier", "Mid tier", "High tier"] * 2
    assert rows[at]["open"] is True
    assert rows[at + 7]["depth"] == 0


def _shipped_list_parts() -> list[dict[str, Any]]:
    """The shipped library's parts as `library_list` sends them (plan N2), without records."""
    from bomgen.app.library_list import list_parts
    from bomgen.io.loader import load_library

    return list_parts(load_library(REPO / "data" / "library" / "psa-devices.yaml"), {})


def _library_list_js(call: str, parts: list[dict[str, Any]], tmp_path: Path) -> Any:
    """Runs `call`, a JS expression, against the Devices list's search, filters and sort in
    screens-library.js, in node, with `all` the given `library_list` parts as the page keeps
    them (`listParts()`)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = LIBRARY.read_text(encoding="utf-8")
    helpers = js[
        js.index('  /* "SEL SEL-2730M" reads') : js.index("  /* ---------- data from Python")
    ]
    rows = js[js.index("  const once = ") : js.index("  const listParts = () => listOf(LIB.list);")]
    script = tmp_path / "library-list.js"
    script.write_text(
        "const esc = (s) => String(s == null ? '' : s), App = {}, S = {};\n"
        f"{helpers}\n{rows}\n"
        f"const LIB = {{ list: {{ parts: {json.dumps(parts)} }} }};\n"
        "const listParts = () => listOf(LIB.list), all = listParts();\n"
        "const ids = (list) => list.map((d) => d.id);\n"
        "const byFilter = (f) =>\n"
        "  ids(all.filter((d) => figuresPass(d, { ...noFigures(), ...f })));\n"
        "const byTag = (has) => ids(all.filter((d) => d.tags.some(has)));\n"
        f"process.stdout.write(JSON.stringify({call}), () => process.exit(0));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _search(query: str) -> str:
    return f"ids(all.filter((d) => App.partFind({json.dumps(query)}, d)))"


def test_n2_the_search_needs_every_word(tmp_path: Path) -> None:
    """components.md "Part search": "moxa 24-port" is a Moxa part with 24 ports."""
    found = _library_list_js(_search("moxa 24-port"), _shipped_list_parts(), tmp_path)

    assert found == ["SEL-2730M-EXT.MOXA-HIGH"]  # the PT-G7728, and no other Moxa part


def test_n2_an_ordering_code_finds_its_part_and_the_row_says_code(tmp_path: Path) -> None:
    call = (
        "{ found: " + _search("6GK6222-6AB00") + ", spaced: " + _search("6gk6222 6ab00") + ","
        " why: ((d) => App.partFoundBy('6GK6222-6AB00', d, [d.make, d.model, d.role]))"
        "(all.find((d) => d.id === 'RST2228-L2')) }"
    )

    out = _library_list_js(call, _shipped_list_parts(), tmp_path)

    assert "RST2228-L2" in out["found"]
    assert out["spaced"] == out["found"]  # case, spaces and dashes are ignored
    assert out["why"]["kind"] == "code"
    assert out["why"]["text"].startswith("6GK6222-6AB00")


def test_n2_the_search_ignores_spaces_dashes_and_case(tmp_path: Path) -> None:
    found = _library_list_js(_search("rst 2228"), _shipped_list_parts(), tmp_path)

    assert {"RST2228-L2", "RST2228-L1-24MM"} <= set(found)


def test_n2_a_part_known_only_by_its_description_is_found(tmp_path: Path) -> None:
    found = _library_list_js(_search("fiber management spool"), _shipped_list_parts(), tmp_path)

    assert "FOPP-SPOOL" in found


def test_n2_a_part_without_tags_is_found_by_its_port_count(tmp_path: Path) -> None:
    """A part added in the app has no tags; "28-port" is read from its ports."""
    parts = [{**p, "tags": []} for p in _shipped_list_parts()]

    found = _library_list_js(_search("28-port"), parts, tmp_path)

    assert "RST2228-L1-24MM" in found


def test_n2_the_filters_read_fields_and_agree_with_the_tags(tmp_path: Path) -> None:
    """screens.md "The filters, by group": each filter reads the part's fields, so a part with
    no tags is filtered as a shipped one is, and the counts agree with the M101 tags."""
    parts = _shipped_list_parts()
    call = (
        "({ feed: [byFilter({ feed: true }), byTag((t) => t === 'dual feed')],"
        " cold: [byFilter({ cold: true }), byTag((t) => t === '-40 °C')],"
        " rack: [byFilter({ rack: true }), byTag((t) => t === 'rack')],"
        " supply: [byFilter({ supply: ['125 V DC'] }), byTag((t) => t === '125 V DC')],"
        " ports: [byFilter({ ports: '24' }),"
        " byTag((t) => /^\\d+-port$/.test(t) && parseInt(t) >= 24)]"
        " })"
    )

    out = _library_list_js(call, parts, tmp_path)
    untagged = _library_list_js(call, [{**p, "tags": []} for p in parts], tmp_path)

    for name, (by_field, by_tag) in out.items():
        assert by_field, name
        assert by_field == by_tag, name
        assert untagged[name][0] == by_field, name  # no tags: the same parts


def test_n2_a_speed_and_a_medium_mean_one_port_group_with_both(tmp_path: Path) -> None:
    call = "[byFilter({ speed: ['1G'], medium: ['MM'] }), byTag((t) => t === '1G MM')]"

    by_field, by_tag = _library_list_js(call, _shipped_list_parts(), tmp_path)

    assert by_field
    assert by_field == by_tag


def test_n2_a_chip_counts_with_itself_the_only_one_on_in_its_group(tmp_path: Path) -> None:
    call = (
        "(F.f.level = ['L1'], F.f.feed = true,"
        " [withOne(filterGroup('level'), 'L2'), withOne(filterGroup('rack'), '')])"
    )

    level, rack = _library_list_js(call, [], tmp_path)

    assert (level["level"], level["feed"]) == (["L2"], True)  # other groups stay on
    assert (rack["level"], rack["rack"]) == (["L1"], True)


def test_n2_a_sort_puts_the_parts_that_state_nothing_last_both_ways(tmp_path: Path) -> None:
    """components.md "Sortable column heading": empty values come last in both directions,
    ties keep the library's order, and alternatives stay under their original."""
    call = (
        "['asc', 'desc'].map((dir) => { F.sort = { key: 'ports', dir };"
        " return libraryRows(all, () => true, { cmp: sorter() })"
        ".map((r) => [r.d.id, r.d.port_total, r.depth]); })"
    )

    for rows in _library_list_js(call, _shipped_list_parts(), tmp_path):
        totals = [t for _, t, _ in rows]
        stated = [t for t in totals if t is not None]
        assert totals[: len(stated)] == stated  # every part without a total after the others
        assert stated in (sorted(stated), sorted(stated, reverse=True))
        assert {depth for _, _, depth in rows} == {0}  # the originals; alternatives stay folded


def test_n2_the_list_reads_its_own_reply_and_the_narrow_pane_is_its_own_view() -> None:
    """screens.md "Widths": below a page width of 944 px the pane replaces the list, by a
    container query on the list's own width, with Back to the list."""
    js = LIBRARY.read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")

    assert "Bridge.call('library_list')" in js
    assert ".lib-list { container-type: inline-size; container-name: liblist; }" in css
    assert "@container liblist (max-width: 943px) {" in css
    assert "data-action=\"lib-back\">${icon('back')}Back to the list</button>" in js
    assert 'placeholder="Search make, model, code, or a figure such as 24-port"' in js
    assert 'aria-label="Remove the filter ${esc(x.label)}"' in js
    assert (
        'aria-haspopup="dialog"${a.length ? ` aria-label="Filters, ${a.length} on"` : \'\'}' in js
    )


def test_n2_the_list_registers_its_keys_with_the_keys_and_words_dialog() -> None:
    """M169: the dialog lists a key only when the screen that handles it registers it."""
    js = LIBRARY.read_text(encoding="utf-8")

    assert "if (App.registerKeys) {" in js
    assert "App.registerKeys({ id: 'library-list', title: 'Library: the Devices list'," in js
    assert "route: 'library', rows: [" in js
    for key in ("['↑', '↓', 'Home', 'End']", "['←', '→']", "['Esc']"):
        assert key in js


def _toast_run(steps: str, tmp_path: Path) -> Any:
    """Runs ui.js's ``toast`` in node on a small stand-in page with a clock the test moves.
    ``steps`` is JavaScript that calls ``toast``, ``tick(ms)``, ``fire(type)`` and ``click(sel)``
    and ends with ``out(value)``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    start = js.index("  function toast(")
    source = js[start : js.index("\n  }\n", start) + 5]
    script = tmp_path / "toast.js"
    script.write_text(
        "let now = 0, timers = [], shown = [], hover = false, focused = null;\n"
        "const setTimeout = (f, ms) => {\n"
        "  const t = { f, at: now + ms }; timers.push(t); return t; };\n"
        "const clearTimeout = (t) => { timers = timers.filter((x) => x !== t); };\n"
        "const Date = { now: () => now };\n"
        "const tick = (ms) => { now += ms; const due = timers.filter((t) => t.at <= now);\n"
        "  timers = timers.filter((t) => t.at > now); due.forEach((t) => t.f()); };\n"
        "const icon = (name) => `<i>${name}</i>`, esc = (s) => s;\n"
        "const element = () => {\n"
        "  const el = { listeners: {}, attrs: {}, kids: {}, innerHTML: '', className: '' };\n"
        "  el.setAttribute = (k, v) => { el.attrs[k] = v; };\n"
        "  el.addEventListener = (type, f) => (el.listeners[type] ||= []).push(f);\n"
        "  el.querySelector = (sel) => {\n"
        "    const attr = sel.slice(1, -1);\n"
        "    if (!el.innerHTML.includes(attr)) return null;\n"
        "    return (el.kids[attr] ||= Object.assign(element(), { parent: el }));\n"
        "  };\n"
        "  el.remove = () => { shown = shown.filter((x) => x !== el); };\n"
        "  el.matches = () => hover;\n"
        "  el.contains = (other) => !!other && other.parent === el;\n"
        "  return el;\n"
        "};\n"
        "const document = { createElement: element, get activeElement() { return focused; } };\n"
        "const $ = () => ({ appendChild: (el) => shown.push(el) });\n"
        "let laned = 0; const toastLane = () => { laned += 1; };\n"
        f"{source}\n"
        "const fire = (type, event = {}) =>\n"
        "  (shown[0].listeners[type] || []).forEach((f) => f({ type, ...event }));\n"
        "const click = (attr) =>\n"
        "  shown[0].querySelector(`[${attr}]`).listeners.click.forEach((f) => f());\n"
        "const out = (value) => console.log(JSON.stringify(value));\n"
        f"{steps}\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


def test_an_error_toast_stays_until_it_is_dismissed(tmp_path: Path) -> None:
    """Gap closure G3 (M108): an error is not taken away after 3.6 s; its Dismiss button
    closes it, and it is announced as an alert."""
    steps = (
        "toast('The file is locked', 'error'); tick(600000);\n"
        "const stayed = shown.length, t = shown[0];\n"
        "const alert = t.attrs.role, label = t.innerHTML.includes('aria-label=\"Dismiss\"');\n"
        "click('data-toast-close');\n"
        "out([stayed, alert, label, shown.length]);"
    )
    assert _toast_run(steps, tmp_path) == [1, "alert", True, 0]


def test_a_toast_that_is_not_an_error_goes_by_itself(tmp_path: Path) -> None:
    steps = (
        "toast('Saved'); tick(3599); const before = shown.length; tick(1);\n"
        "const plain = shown.length;\n"
        "toast('Removed', 'trash', () => {}); tick(7999); const undo = shown.length; tick(1);\n"
        "out([before, plain, undo, shown.length]);"
    )
    assert _toast_run(steps, tmp_path) == [1, 0, 1, 0]


def test_a_toast_timer_pauses_while_the_pointer_or_the_focus_is_on_it(tmp_path: Path) -> None:
    """Gap closure G3 (M108): the time left is kept while the pointer is over the toast or the
    focus is on its Undo, and runs on when both have left."""
    steps = (
        "toast('Removed', 'trash', () => {}); tick(5000);\n"
        "hover = true; fire('mouseenter'); tick(60000); const hovered = shown.length;\n"
        "focused = shown[0].querySelector('[data-toast-undo]'); fire('focusin');\n"
        "hover = false; fire('mouseleave'); tick(60000); const kept = shown.length;\n"
        "focused = null; fire('focusout', { relatedTarget: null });\n"
        "tick(2999); const running = shown.length; tick(1);\n"
        "out([hovered, kept, running, shown.length]);"
    )
    assert _toast_run(steps, tmp_path) == [1, 1, 1, 0]


def _m161_lane(steps: str, tmp_path: Path) -> Any:
    """Runs ui.js's ``toastLane`` in node. ``kids`` is the stack, oldest first; ``toastOf(role)``
    makes one (role "alert" for an error); each is 48 px of a stack that ends at 600, and the
    page ends at 692."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    start = js.index("  function toastLane(")
    source = js[start : js.index("\n  }\n", start) + 5]
    script = tmp_path / "lane.js"
    script.write_text(
        "let kids = [];\n"
        "const toastOf = (role, name) => ({ name,\n"
        "  getAttribute: (k) => (k === 'role' ? role : null),\n"
        "  remove() { kids = kids.filter((k) => k !== this); } });\n"
        "const box = { querySelectorAll: () => kids,\n"
        "  getBoundingClientRect: () => ({ top: 600 - 48 * kids.length }) };\n"
        "const main = { style: {}, getBoundingClientRect: () => ({ bottom: 692 }) };\n"
        "const $ = (sel) => (sel === '#toasts' ? box : main);\n"
        f"{source}\n"
        "const out = (value) => console.log(JSON.stringify(value));\n"
        f"{steps}\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


def test_l1_13_a_fourth_toast_sends_the_oldest_that_is_not_an_error_away(tmp_path: Path) -> None:
    """polish-v07 L1.13 (M161): at most three toasts; an error stays until it is dismissed, so
    the oldest other one goes first, and the oldest error only when all four are errors."""
    steps = """
      kids = [toastOf('alert', 'e1'), toastOf(null, 'a'), toastOf(null, 'b'), toastOf(null, 'c')];
      toastLane(); const mixed = kids.map((k) => k.name);
      kids = ['e1', 'e2', 'e3', 'e4'].map((n) => toastOf('alert', n));
      toastLane(); out([mixed, kids.map((k) => k.name)]);
    """

    assert _m161_lane(steps, tmp_path) == [["e1", "b", "c"], ["e2", "e3", "e4"]]


def test_l1_13_the_page_is_padded_by_what_the_toasts_cover_of_it(tmp_path: Path) -> None:
    """polish-v07 L1.13 (M161): the end of the page scrolls clear of the stack, and the padding
    goes with the last toast."""
    steps = """
      kids = [toastOf(null, 'a'), toastOf('alert', 'e')];
      toastLane(); const two = main.style.paddingBottom;
      kids = []; toastLane(); out([two, main.style.paddingBottom]);
    """

    # two toasts start at 504; the page ends at 692: 188 covered, and 24 of air
    assert _m161_lane(steps, tmp_path) == ["212px", ""]


def test_l1_13_a_toast_joins_the_lane_and_leaves_it(tmp_path: Path) -> None:
    steps = (
        "toast('Could not save', 'error'); const came = laned;"
        "toast('Saved'); click('data-toast-close');"
        "tick(3600); out([came, laned, shown.length]);"
    )

    # one call when each comes, one when the error is dismissed, one when the other times out
    assert _toast_run(steps, tmp_path) == [1, 4, 0]
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    lane = next(line for line in css.splitlines() if line.startswith(".toasts {"))
    assert "max-width: 560px;" in lane


def test_l1_16_l1_17_spares_and_settings_have_icons_of_their_own() -> None:
    """polish-v07 L1.16, L1.17 (M161): Spares showed a shield with a tick ("verified"), and
    Settings the same sheet as Project."""
    icons = (UI_DIR / "icons.js").read_text(encoding="utf-8")
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")

    assert (
        'spares: \'<rect x="4.5" y="4" width="15" height="7.5" rx="1"/>'
        '<rect x="4.5" y="14" width="15" height="6" rx="1" stroke-dasharray="2.5 2"/>\','
    ) in icons
    assert (
        'sliders: \'<path d="M4 7h3M11 7h9M4 12h9M17 12h3M4 17h2M10 17h10"/>'
        '<circle cx="9" cy="7" r="2"/><circle cx="15" cy="12" r="2"/>'
        '<circle cx="8" cy="17" r="2"/>\','
    ) in icons
    assert "navItem('#/settings', 'sliders', 'Settings'" in ui
    assert "navItem('#/spares', 'spares', 'Spares'" in ui


def test_l1_15_the_logo_is_parts_on_a_board_not_a_menu_button() -> None:
    """polish-v07 L1.15 (M161): three bars in a square read as a menu button on a mark that
    does nothing; the mark is six parts in two rows."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")

    assert '<span class="brand-mark" aria-hidden="true">${"<i></i>".repeat(6)}</span>' in ui
    mark = next(line for line in css.splitlines() if line.startswith(".brand-mark {"))
    assert "grid-template-columns: repeat(3, 4px);" in mark
    part = next(line for line in css.splitlines() if line.startswith(".brand-mark i {"))
    assert "width: 4px; height: 4px;" in part
    assert ".brand-mark i:nth-child(2)" not in css


def test_the_toasts_come_first_in_the_tab_order() -> None:
    """Gap closure G3 (M108): after a removal redraws the page the focus is back at the top,
    so the toasts must be the first stop for Undo to be the next Tab."""
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    assert html.index('id="toasts"') < html.index('class="skip"') < html.index('id="bar"')


def _dialog_run(steps: str, tmp_path: Path) -> Any:
    """Runs ui.js's ``dialog``, ``closeDialog`` and page-wide handlers in node on a stand-in
    page. ``steps`` is JavaScript that sets ``parts`` (the dialog's first ``field``, its
    ``primary`` button and its ``buttons``), calls ``dialog({})``, ``key(event)``, ``typed()``
    and ``outside()`` and ends with ``out(value)``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    overlay = js[js.index("  let lastFocus = null;") : js.index("  function toast(")]
    events = js[js.index("  /* ---------- events ---------- */") : js.index("  ACTIONS.tab = ")]
    scrim = next(line for line in js.splitlines() if line.startswith("  ACTIONS.scrim = "))
    script = tmp_path / "dialog.js"
    script.write_text(
        "const listeners = {}, ACTIONS = {}, S = { dirty: false }, renderStatus = () => {};\n"
        "let focused = 'page';\n"
        "const item = (name, more = {}) => ({ name, inert: false, disabled: false,\n"
        "  focus() { focused = name; }, click() { clicked.push(name); }, ...more });\n"
        "const clicked = [], behind = [item('bar'), item('shell'), item('status')];\n"
        "const ov = { innerHTML: '', dataset: {} };\n"
        "let parts = { field: null, primary: null, buttons: [] };\n"
        "const document = {\n"
        "  get activeElement() { return item(focused); },\n"
        "  addEventListener: (type, f) => (listeners[type] ||= []).push(f),\n"
        "};\n"
        "const $ = (sel) => {\n"
        "  if (sel === '#overlay') return ov;\n"
        "  if (!ov.innerHTML) return null;\n"
        "  if (sel === '#overlay .dialog') return {};\n"
        "  if (sel.includes('input')) return parts.field;\n"
        "  if (sel.includes('.foot .btn--primary')) return parts.primary;\n"
        "  return sel.includes('.btn') ? parts.buttons[0] || null : null;\n"
        "};\n"
        "const $$ = (sel) => (sel.includes('#bar') ? behind : []);\n"
        f"{overlay}\n{events}\n{scrim}\n"
        "const inside = (more) => ({ dataset: {}, closest: (sel) =>\n"
        "  (sel === '#overlay' ? ov : null), ...more });\n"
        "const fire = (type, event) => (listeners[type] || []).forEach((f) => f(event));\n"
        "const key = (k, target) => fire('keydown', { key: k, target, preventDefault() {} });\n"
        "const typed = () => fire('input', { target: inside({ tagName: 'INPUT' }) });\n"
        "const outside = () => { const el = { tagName: 'DIV', dataset: { action: 'scrim' } };\n"
        "  el.closest = () => el; fire('click', { target: el }); };\n"
        "const out = (value) => console.log(JSON.stringify(value));\n"
        f"{steps}\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


FORM_DIALOG = (
    "parts = { field: item('field'), primary: item('create'),\n"
    "  buttons: [item('cancel'), item('create')] };\n"
    "dialog({ title: 'New project', body: '', actions: '' });\n"
)
DELETE_DIALOG = (
    "parts = { field: null, primary: null, buttons: [item('cancel'), item('delete')] };\n"
    "dialog({ title: 'Delete this project?', body: '', actions: '' });\n"
)


def test_a_dialog_with_a_field_opens_with_the_caret_in_it(tmp_path: Path) -> None:
    """Gap closure G4 (M109): New project, New substation and Rename start in the name field,
    not on Cancel."""
    assert _dialog_run(FORM_DIALOG + "out(focused);", tmp_path) == "field"


def test_a_dialog_without_a_field_keeps_its_first_button_as_the_default(tmp_path: Path) -> None:
    """Gap closure G4 (M109): a delete dialog still opens on Cancel."""
    assert _dialog_run(DELETE_DIALOG + "out(focused);", tmp_path) == "cancel"


def test_enter_in_a_dialog_field_presses_the_main_button(tmp_path: Path) -> None:
    """Gap closure G4 (M109): Enter in a text field confirms; it does not in a text area, in a
    field that took the key itself (the part picker's search), on a disabled main button or in
    a dialog with no main button (a delete)."""
    steps = (
        FORM_DIALOG + "const text = inside({ tagName: 'INPUT', type: 'text' });\n"
        "key('Enter', text); const pressed = clicked.length;\n"
        "key('Enter', inside({ tagName: 'TEXTAREA' })); const area = clicked.length;\n"
        "key('Enter', inside({ tagName: 'INPUT', type: 'checkbox' }));\n"
        "const box = clicked.length;\n"
        "fire('keydown', { key: 'Enter', target: text, defaultPrevented: true });\n"
        "const taken = clicked.length;\n"
        "parts.primary.disabled = true; key('Enter', text); const off = clicked.length;\n"
        "closeDialog();\n" + DELETE_DIALOG + "key('Enter', text);\n"
        "out([clicked[0], pressed, area, box, taken, off, clicked.length]);"
    )
    assert _dialog_run(steps, tmp_path) == ["create", 1, 1, 1, 1, 1, 1]


def test_an_outside_click_closes_only_a_dialog_with_nothing_typed(tmp_path: Path) -> None:
    """Gap closure G4 (M109): a click beside the dialog no longer throws away what was typed;
    Escape and Cancel still close it."""
    steps = (
        FORM_DIALOG
        + "outside(); const untouched = ov.innerHTML === '';\n"
        + FORM_DIALOG
        + "typed(); outside(); const kept = ov.innerHTML !== '';\n"
        "key('Escape', inside({})); const escaped = ov.innerHTML === '';\n"
        + FORM_DIALOG
        + "outside(); out([untouched, kept, escaped, ov.innerHTML === '']);"
    )
    assert _dialog_run(steps, tmp_path) == [True, True, True, True]


def test_the_page_behind_a_dialog_is_inert(tmp_path: Path) -> None:
    """Gap closure G4 (M109): the bar, the page and the status bar cannot be reached while a
    dialog is open, and are back when it closes with the focus where it was."""
    steps = (
        FORM_DIALOG + "const open = behind.map((el) => el.inert);\n"
        "closeDialog(); out([open, behind.map((el) => el.inert)]);"
    )
    assert _dialog_run(steps, tmp_path) == [[True, True, True], [False, False, False]]


_M137_PRELUDE = r"""
const MQ = { matches: false, listeners: [], addEventListener(type, f) { this.listeners.push(f); } };
globalThis.matchMedia = () => MQ;
const REPLIES = { run_checks: { readiness: { state: 'ready',
  counts: { errors: 0, failed: 0, warnings: 0, skipped: 0 } }, problems: [], checks: [] } };
globalThis.pywebview = { api: new Proxy({}, { get: (_, name) => (...args) => {
  T.calls.push([name, ...args]);
  return Promise.resolve({ ok: true, data: REPLIES[name] === undefined ? null : REPLIES[name] });
} }) };
"""
_M137_DRIVER = r"""
const out = {};
const tick = async () => {
  for (let i = 0; i < 10; i++) await new Promise((r) => setTimeout(r, 0));
};
// a new page takes the old one's focused element away, so the focus is on the body
const visit = (hash) => {
  T.active = null; location.hash = hash; (T.winL.hashchange || []).forEach((f) => f());
};
const page = (title) => () => `<div class="page"><h1>${title}</h1></div>`;
App.SCREENS.home = page('Home'); App.SCREENS.parts = page('Parts');
App.SCREENS.project = page('Project');
const open = (sub) => {
  App.S.backend = 'yes';
  App.S.project = { file: 'C:/p/project.yaml', real: true, name: 'Demo', path: 'C:/p',
    status: 'ok', statusText: '',
    substations: [{ id: 'gis01', name: 'GIS 01', file: 'gis01/substation.yaml', panels: 2 }] };
  App.S.sub = sub;
};
"""


def _m137_shell(steps: str, tmp_path: Path) -> Any:
    """Runs bridge.js, icons.js and ui.js in node on the stand-in page of ``_FAKE_DOM``, with a
    ``matchMedia`` the steps can turn (``MQ``) and a bridge that records each call with its
    arguments. ``steps`` is JavaScript that fills ``out``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    sources = [(UI_DIR / n).read_text(encoding="utf-8") for n in ("bridge.js", "icons.js", "ui.js")]
    script = tmp_path / "m137.js"
    script.write_text(
        _FAKE_DOM
        + _M137_PRELUDE
        + "\n".join(sources)
        + _M137_DRIVER
        + f"(async () => {{ {steps}\n"
        + "process.stdout.write(JSON.stringify(out) + '\\n', () => process.exit(0)); })();\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def test_c10_the_fix_button_names_the_field_and_its_place_for_a_screen_reader(
    tmp_path: Path,
) -> None:
    """polish-v07 C10 (M145): "Go to the field" alone says nothing to a screen reader; the
    button on Settings, Parts and every other page names what it leads to. A problem with
    nothing to name keeps its visible text as its name."""
    steps = """
      open('gis01');
      const at = { level: 'error', file: 'gis01/substation.yaml', message: 'm' };
      const button = (p) => {
        const m = /<button[^>]*data-action="fix-first"([^>]*)>([^<]*)</.exec(App.fixButtons([p]));
        return [(/aria-label="([^"]*)"/.exec(m[1]) || [])[1] || null, m[2]];
      };
      out.field = button({ ...at, location: 'spares.sfp_per_l1', label: 'Spare SFPs',
        where: 'Settings, Design basis' });
      out.noLabel = button({ ...at, location: 'not_a_field', line: 142, label: null,
        where: 'substation.yaml, line 142' });
      out.nothing = button({ ...at, location: '' });
    """

    out = _m137_shell(steps, tmp_path)

    name, text = out["field"]
    assert name == f"{text}: Spare SFPs, Settings, Design basis"
    name, text = out["noLabel"]
    assert name == f"{text}: substation.yaml, line 142"
    assert out["nothing"][0] is None


def test_c14_the_import_checklist_reads_skipped_and_not_checked(tmp_path: Path) -> None:
    """polish-v07 C14 (M145), in the words of states.md section 3."""
    steps = """
      const text = (checks) => App.checkList(checks).replace(/<svg.*?<\\/svg>/g, '')
        .replace(/<[^>]+>/g, '|').split('|').filter(Boolean);
      const sig = { id: 'signature', status: 'skipped', label: 'Signature', detail: '' };
      out.unsigned = text([{ id: 'format', status: 'ok', label: 'Format' }, sig]);
      out.one = text([{ id: 'format', status: 'failed', label: 'Format' }, sig]);
      out.two = text([{ id: 'format', status: 'failed', label: 'Format' }, sig,
        { id: 'parts', status: 'skipped', label: 'Parts' }]);
    """

    assert _m137_shell(steps, tmp_path) == {
        "unsigned": ["Format", "Signature: Skipped. Packages are not signed."],
        "one": ["Format", "1 later check: Not checked"],
        "two": ["Format", "2 later checks: Not checked"],
    }


def test_l1_14_the_help_stub_is_gone_until_its_dialog_is_built(tmp_path: Path) -> None:
    """polish-v07 L1.14 (M145), decision D7 (a): a button that only says "not written yet" is
    not shown; the keys and words dialog (M140) brings it back."""
    steps = """
      App.S.backend = 'yes'; App.render();
      out.button = T.els.bar.innerHTML.includes('data-action="help"');
      out.action = typeof App.ACTIONS.help;
    """

    assert _m137_shell(steps, tmp_path) == {"button": False, "action": "undefined"}


def test_l1_19_the_rails_project_name_has_its_full_text_and_library_no_version(
    tmp_path: Path,
) -> None:
    """polish-v07 L1.19 (M145): a name cut by an ellipsis can be read in full, and the rail
    does not repeat the library version the top bar shows."""
    steps = """
      open('gis01');
      App.S.project.name = 'JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS';
      App.render();
      const label = /<a href="#\\/project"[^>]*>.*?<span title="([^"]*)">/;
      out.project = label.exec(T.els.nav.innerHTML)[1];
    """

    assert _m137_shell(steps, tmp_path) == {
        "project": "JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS"
    }
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    assert "navItem('#/library', 'library', 'Library', '', '', false, r === 'library')" in ui


def test_n17_10_a_derived_value_shows_it_can_be_pressed() -> None:
    """polish-v07 N17.10 (M145): a dotted underline at rest, the box on hover."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    rest = next(line for line in css.splitlines() if line.startswith(".dv-btn {"))
    hover = next(line for line in css.splitlines() if line.startswith(".dv-btn:hover {"))

    assert "border-bottom: 1px dotted var(--color-border-control);" in rest
    assert "border-color: var(--color-border-control);" in hover
    assert "border-bottom-style: solid;" in hover


# A screen's style attributes may only go down (polish-v07 L1.22): use a class.
_STYLE_ATTRIBUTES = {
    "drag.js": 9,  # the rack both screens draw (plan N9): sizes computed from rack units
    "screens-device-preview.js": 1,  # the drag ghost, sized from rack units
    "screens-libcsv.js": 24,
    "screens-libedit.js": 29,
    "screens-library.js": 61,
}


@pytest.mark.parametrize("script", sorted(p.name for p in UI_DIR.glob("*.js")))
def test_l1_22_a_screens_style_attributes_only_go_down(script: str) -> None:
    js = (UI_DIR / script).read_text(encoding="utf-8")

    assert js.count('style="') <= _STYLE_ATTRIBUTES.get(script, 0)


def test_l1_22_the_shared_spacing_classes_exist() -> None:
    """polish-v07 L1.22 (M145): the classes a screen uses in place of a style attribute."""
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")

    for name in ("mt-2", "mt-3", "mt-4", "mt-5", "mt-6", "mb-3", "mb-4"):
        side = "top" if name.startswith("mt") else "bottom"
        assert f".{name} {{ margin-{side}: var(--space-{name[-1]}) !important; }}" in css
    assert ".lede-block { max-width: 68ch; margin-bottom: var(--space-4); }" in css
    assert ".table-wrap--tall { max-height: calc(100vh - 320px); }" in css


def test_n16_the_theme_follows_windows_until_one_is_chosen(tmp_path: Path) -> None:
    """Gap closure N16 (M137, UI 24): with no theme chosen the app takes Windows' light or dark
    setting, and follows it when Windows changes while the app is open."""
    steps = """
      App.S.backend = 'yes'; App.render();
      out.start = [App.S.theme, document.documentElement.dataset.theme];
      MQ.matches = true; MQ.listeners.forEach((f) => f());
      out.windowsWentDark = document.documentElement.dataset.theme;
    """

    assert _m137_shell(steps, tmp_path) == {"start": ["system", "light"], "windowsWentDark": "dark"}


def test_n16_a_saved_theme_is_used_and_a_change_is_saved(tmp_path: Path) -> None:
    steps = """
      MQ.matches = true;
      App.setAppInfo({ version: '0.0.0', libraries: [], project_file: null, workspace: 'C:/w',
        theme: 'light' });
      App.render();
      out.saved = [App.S.theme, document.documentElement.dataset.theme];
      T.calls.length = 0;
      App.ACTIONS.theme(); await tick();
      out.chosen = App.S.theme;
      out.calls = T.calls.filter((c) => c[0] === 'set_theme');
      out.said = T.toasts.at(-1);
      out.button = /data-action="theme" aria-label="([^"]*)"/.exec(T.els.bar.innerHTML)[1];
    """

    out = _m137_shell(steps, tmp_path)

    assert out["saved"] == ["light", "light"]  # the saved one, though Windows is dark
    assert out["chosen"] == "dark"
    assert out["calls"] == [["set_theme", "dark"]]
    assert "Theme: Dark" in out["said"]
    assert out["button"] == "Theme: Dark. Change theme"


def test_n16_the_theme_that_follows_windows_is_named_in_words(tmp_path: Path) -> None:
    steps = """
      App.S.backend = 'yes'; App.render();
      out.button = /data-action="theme" aria-label="([^"]*)"/.exec(T.els.bar.innerHTML)[1];
    """

    assert _m137_shell(steps, tmp_path) == {"button": "Theme: Follows Windows. Change theme"}


def test_n16_greyed_rail_items_say_why(tmp_path: Path) -> None:
    """Gap closure N16 (M137, UI 25): a rail item that cannot be opened says what it waits
    for, in text everyone can read."""
    steps = """
      open(''); App.render(); out.none = T.els.nav.innerHTML;
      open('gis01'); App.sub = { peek: () => ({ equipment: [] }) }; App.render(); await tick();
      out.noParts = T.els.nav.innerHTML;
      App.sub = { peek: () => ({ equipment: [{}] }) }; App.render();
      out.ready = T.els.nav.innerHTML;
    """

    out = _m137_shell(steps, tmp_path)

    assert (
        '<div class="nav-why" id="nav-why">Choose a substation to open these pages.</div>'
        in (out["none"])
    )
    greyed = re.findall(r"<a [^>]*aria-disabled=\"true\"[^>]*>", out["none"])
    assert len(greyed) == 9
    assert all('aria-describedby="nav-why"' in a for a in greyed)
    layout = re.search(r"<a [^>]*aria-disabled=\"true\"[^>]*>.*?</a>", out["noParts"], re.S)
    assert layout is not None
    assert out["noParts"].count('aria-disabled="true"') == 1
    assert "<span>Panel layout</span>" in layout.group(0)
    assert ">Needs parts</span>" in layout.group(0)
    assert "nav-why" not in out["noParts"]
    assert "aria-disabled" not in out["ready"]
    assert "Needs parts" not in out["ready"]


def test_g9_the_rails_project_item_says_its_count_in_words(tmp_path: Path) -> None:
    """Gap closure G9 (states.md 5.2): the Project item's tail reads "1 warning" or "2 errors",
    not a bare number, and its tick is named for a screen reader."""
    steps = """
      const tail = () => /<a href="#\\/project"[^>]*>.*?<span class="tail[^>]*>(.*?)<\\/span><\\/a>/
        .exec(T.els.nav.innerHTML)[1].replace(/<svg.*?<\\/svg>/g, '');
      const show = (status, statusText) => {
        open('gis01'); Object.assign(App.S.project, { status, statusText }); App.render();
        return tail();
      };
      out.warn = show('warn', '1 warning');
      out.bad = show('bad', '2 errors');
      out.ok = show('ok', 'No errors');
    """

    assert _m137_shell(steps, tmp_path) == {
        "warn": "1 warning",
        "bad": "2 errors",
        "ok": '<span class="sr-only">No errors</span>',
    }


def test_n16_a_screen_change_names_the_page_in_the_title_and_focuses_its_heading(
    tmp_path: Path,
) -> None:
    """Gap closure N16 (M137, UI 28): a screen reader hears where it now is. A tab inside the
    same screen leaves the focus on the tab, and the first page takes no focus."""
    steps = """
      open('gis01'); App.render(); await tick();
      out.first = [document.title, T.focused.splice(0)];
      visit('#/parts'); await tick();
      out.parts = [document.title, T.focused.splice(0)];
      visit('#/parts/ied'); await tick();
      out.sameScreen = [document.title, T.focused.splice(0)];
      visit('#/project'); await tick();
      out.project = [document.title, T.focused.splice(0)];
    """

    assert _m137_shell(steps, tmp_path) == {
        "first": ["Home \N{MIDDLE DOT} BOM Generator", []],
        "parts": ["Parts \N{MIDDLE DOT} GIS 01 \N{MIDDLE DOT} BOM Generator", ["h1"]],
        "sameScreen": ["Parts \N{MIDDLE DOT} GIS 01 \N{MIDDLE DOT} BOM Generator", []],
        "project": ["Project \N{MIDDLE DOT} Demo \N{MIDDLE DOT} BOM Generator", ["h1"]],
    }


def test_n16_every_screen_has_the_title_its_rail_item_shows(tmp_path: Path) -> None:
    steps = """
      open('gis01'); App.sub = { peek: () => ({ equipment: [{}] }) }; App.render(); await tick();
      const item = /<a href="#\\/([\\w-]+)"[^>]*>.*?<span[^>]*>([^<]*)<\\/span>/g;
      out.rail = [...T.els.nav.innerHTML.matchAll(item)].map((m) => [m[1], m[2]]);
      out.titles = {};
      for (const [screen] of out.rail) {
        App.SCREENS[screen] = page('x'); visit('#/' + screen); await tick();
        out.titles[screen] = document.title.split(' \N{MIDDLE DOT} ')[0];
      }
    """

    out = _m137_shell(steps, tmp_path)

    assert len(out["rail"]) == 12
    assert out["titles"] == {
        screen: ("Project" if screen == "project" else label) for screen, label in out["rail"]
    }


def test_a_search_that_matches_an_alternative_shows_it(tmp_path: Path) -> None:
    parts = _shipped_library_rows()

    rows = _library_js(
        "libraryRows(all, (d) => d.id === 'SEL-2730M-EXT.MOXA-MID')", parts, tmp_path
    )

    # its original opens on it, and only on it
    assert _shown(rows) == [("SEL-2730M-EXT", 0), ("SEL-2730M-EXT.MOXA-MID", 1)]
    assert (rows[0]["kids"], rows[0]["open"]) == (1, True)


def test_every_part_can_be_listed_flat(tmp_path: Path) -> None:
    parts = _shipped_library_rows()

    rows = _library_js(
        "libraryRows(all, () => true, { flat: true }).map((r) => ({ ...r, sub: rowSub(r) }))",
        parts,
        tmp_path,
    )

    assert _shown(rows) == [(p["id"], 0) for p in parts]
    moxa = next(r for r in rows if r["d"]["id"] == "SEL-2730M-EXT.MOXA-LOW")
    assert moxa["sub"] == "EXT switch · Low tier"


def test_a_library_row_is_named_by_make_and_model_not_by_its_id(tmp_path: Path) -> None:
    """Ali's v0.5.0 point 4 (Q82): "SEL-2730M-EXT" is a key with a role, not a part number;
    the role is the label beside the name, and it tells the two RST-2228 parts apart."""
    parts = {p["id"]: p for p in _shipped_library_rows()}
    ids = ["SEL-2730M-EXT", "RST2228-L2", "RST2228-L1-24MM", "SEL-3555-GW", "SEL-3555-RTAC"]

    named = _library_js(
        "all.map((d) => [partName(d), rowSub({ d, depth: 0 })])",
        [parts[i] for i in [*ids, "ANN-USB-CABLE-10M"]],
        tmp_path,
    )

    assert named == [
        ["SEL-2730M", "EXT switch"],
        ['Siemens <span class="muted">RST-2228</span>', "L2 switch"],
        ['Siemens <span class="muted">RST-2228</span>', "L1 switch"],
        ["SEL-3555", "Gateway"],
        ["SEL-3555", "RTAC"],
        # no make: its description leads, so the two 10 m cables differ
        ['USB cable for Annunciator <span class="muted">10m</span>', "Cable"],
    ]
    js = LIBRARY.read_text(encoding="utf-8")
    assert "<th>Part ID</th>" not in js
    assert "${sortHead('device')}" in js  # plan N2: the Device heading sorts
    assert "of: p.original" in js  # the list keeps the original (plan N19: no overview rows)
    assert "<dt>Part ID</dt>" in js  # the id is in the detail pane


def test_m86_every_switch_row_shows_its_sfp_rows_or_says_why_not() -> None:
    """plan M86 (Ali's v0.5.0 point 2, Q76 (a)): a sized L1 shows the picked switch's SFPs
    read-only with one pin control; missing rows say why; the Spare editor opens on the
    automatic value; the automatic choice names its part by make and model."""
    js = PARTS.read_text(encoding="utf-8")
    rows = js[js.index("function sfpRows(r)") : js.index("function sfpCounts(")]
    # the reason comes from the API; the JS only shows it, before anything else
    assert rows.index("if (r.sfp_reason)") < rows.index("if (r.pin) return sizedSfpRows(r);")
    assert "${esc(r.sfp_reason)}" in rows
    # the automatic option and every other option are named by make and model (Q82)
    assert "(f.auto ? `Automatic: ${nameOf(sfpOpt(f.auto))}` : 'Automatic')" in js
    assert "sub().page().parts.options.sfp" in js  # the API's names, never the id alone
    # plan N19: a part field whose first option is the automatic one
    assert "none: { text: autoText(f)," in rows
    assert "f.candidates.map(sfpOpt)" in rows
    assert "Automatic: same make first" not in js
    sized = js[js.index("function sizedSfpRows(r)") : js.index("function sfpRows(r)")]
    assert "select(" not in sized  # read-only
    assert "pp-edit" not in sized
    assert "Pin this switch to change its SFPs" in sized
    assert "the row then keeps this switch when the IED count changes" in sized
    assert "Save or discard the changes first" not in sized  # plan N10: it works with a draft
    pin = js[js.index("ACTIONS['pp-pin']") :]
    assert "Bridge.call('set_equipment_part', S.project.file, S.sub, r.index, r.pin.part_id)" in pin
    # the Spare editor opens on the automatic value, as the switch-count editor does
    counts = js[js.index("function sfpCounts(") : js.index("function linkRow(r)")]
    assert "input(id, v === '' ? String(auto) : v, " in counts


def test_m89_the_ports_tab_offers_an_allocation_only_where_the_page_says() -> None:
    """Plan M89, Ali's v0.5.0 point 5: a monitor gets no *Add allocation*, no serial ports
    and no "No SFPs" line; the page decides (``offered``), and a device with no link has
    ``l2`` null, so nothing reads its ports, speed or media."""
    js = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    section = js[js.index("function portSection(r, p)") : js.index("const ports = (p) =>")]
    plain = section.index("if (!r.offered)")
    assert plain < section.index('data-action="pe-alloc-add"')
    assert plain < section.index("'Serial ports'")
    assert "Not on the network, so it has no port plan." in section
    assert "r.l2 && r.l2.ports ? `Linked to the L2 switch: ${r.l2.ports}" in js
    assert '${r.l2 ? ` <a href="#/parts" data-action="pe-parts"' in js
    assert "const link = row.l2 || {};" in js
    assert "speed: link.speed || '1G', media: link.media || 'MM'" in js
    assert "row.l2.speed" not in js


def _ports_tab(page: dict[str, Any], tmp_path: Path) -> str:
    """The Port plans tab's HTML for ``page``, from screens-panel-editor.js in node, with the
    form helpers stubbed to bare controls that carry their ids."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    source = js[js.index("  /* ---------- Port plans:") : js.index("  /* Adding or removing an")]
    script = tmp_path / "ports-tab.js"
    script.write_text(
        "const esc = (s) => String(s == null ? '' : s), icon = () => '';\n"
        "const devName = (d) => d.label;\n"
        "const PD = { dirty: () => false, errors: {}, draft: {}, shown: () => '' };\n"
        'const select = (id) => `<select id="${id}"></select>`;\n'
        'const text = (k) => `<input id="pe-${k}" class="input">`, num = text;\n'
        "const edit = (k, label, control) => control;\n"
        f"{source}\nconsole.log(JSON.stringify(ports({json.dumps(page)})));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)  # type: ignore[no-any-return]


def _port_row(device: str, tag: str, equipment: int, **kw: Any) -> dict[str, Any]:
    plan = {"uplinks_l3": [], "uplinks": [], "downlinks": [], "serial_ports": 1}
    used = {"uplinks_l3": [], "uplinks": [{"count": 2, "speed": "1G", "media": "MM", "spare": 0}]}
    return {
        "device": device,
        "role": "other",
        "part_id": "SEL-3555-RTAC",
        "tag": tag,
        "editable": True,
        "offered": True,
        "equipment": equipment,
        "own": plan,
        "used": used | {"downlinks": [], "serial_ports": 1},
        "l2": {"ports": 2, "speed": "1G", "media": "MM"},
        "lines": [{"description": f"{tag} SFP", "part_id": "SFP-1G-SX-MM", "qty": "2"}],
    } | kw


def test_r3_q97_a_devices_second_row_reads_edited_above_with_its_own_lines(
    tmp_path: Path,
) -> None:
    """Plan Q97 (a): each section's heading names its row's BOM tag; a device's rows share
    its port plan, so only its first section edits it and no element id repeats."""
    page = {
        "devices": [{"device": d, "label": d.upper()} for d in ("rtac", "gw")],
        "ports": [
            _port_row("rtac", "PSA1-L2-RTAC-A01", 7),
            _port_row("gw", "PSA1-L2-GW-A01", 3),
            _port_row("rtac", "PSA1-L2-RTAC-B01", 7),
        ],
    }

    html = _ports_tab(page, tmp_path)

    sections = html.split('<section class="section"')[1:]
    assert len(sections) == 3
    for section, tag in zip(sections, ("RTAC-A01", "GW-A01", "RTAC-B01"), strict=True):
        assert f"PSA1-L2-{tag}</span>" in section[: section.index("</h3>")]
    assert 'data-action="pe-alloc-add"' in sections[0]
    assert 'data-action="pe-alloc-add"' in sections[1]  # another device: its own plan
    assert "Edited above" in sections[2]
    assert 'data-action="pe-alloc-add"' not in sections[2]
    assert "PSA1-L2-RTAC-B01 SFP" in sections[2]  # its own engine lines
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(ids) == len(set(ids)), ids


def test_r3_q97_a_sized_switch_rows_each_keep_their_own_table(tmp_path: Path) -> None:
    """The sized switches' plans are read-only and differ per row: both rows show theirs."""
    rows = [
        _port_row("l1", tag, 1, role="l1_switch", editable=False, offered=False)
        for tag in ("PSA1-L1-ESW-A11 to A13", "PSA1-L1-ESW-B11")
    ]
    page = {"devices": [{"device": "l1", "label": "L1"}], "ports": rows}

    html = _ports_tab(page, tmp_path)

    assert html.count("Worked out by the switch sizing") == 2
    assert "Edited above" not in html


def test_l1_27_the_panel_editor_has_no_inline_style_and_each_of_its_classes_is_styled() -> None:
    """polish-v07 L1.27: the panel editor's 78 ``style="..."`` attributes became classes in
    styles.css; a class the screen writes (``pe-w-${w}`` for each width it passes) has a rule."""
    js = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert "style=" not in js
    used = {
        c
        for attr in re.findall(r'class="([^"]*)"', js)
        for c in attr.split()
        if c.startswith("pe-") and "$" not in c
    }
    used |= {f"pe-w-{w}" for w in re.findall(r"tagCell\([^;]*?, (\d+)(?:, true)?\)", js)}
    assert {"pe-w-110", "pe-w-150", "pe-w-220", "pe-ports", "pe-area"} <= used
    for name in sorted(used):
        assert re.search(rf"\.{re.escape(name)}\b[^-]", css), name


def test_m87_the_sfp_total_is_the_derived_value_the_engineer_types() -> None:
    """plan M87 (Ali's v0.5.0 point 2, Q77 (a)): on an editable SFP row the quantity on each
    BOM row is a derived value: typed, checked and written by the API as the spare it
    implies, marked when set and reset to automatic; the spare has no editor of its own."""
    js = PARTS.read_text(encoding="utf-8")
    counts = js[js.index("function sfpCounts(") : js.index("function linkRow(r)")]
    assert "const label = f.agree ? 'Each BOM row' : `Row in ${esc(f.on)}`;" in counts
    assert "dv(tk, label, f.quantity.value, { always: true" in counts
    assert "${total}${dv(xk, 'Extra', 0)}" in counts
    assert "'Spare'" not in counts  # folded under the total
    assert "overridden: v !== '' && (o.always || v !== String(auto))" in counts
    assert "${esc(f.quantity.rule)}." in counts  # the automatic total with its rule
    # the saved value is the typed total, empty when the spare is automatic
    assert "if (d === 'total') return f.quantity.override == null ? '' : f.quantity.override;" in js
    # the API refuses a total below the links, before Save and on Save
    assert (
        "Bridge.call('check_sfp_total', S.project.file, S.sub, path[1], path[3], path[4], "
        "value, draftExtra(path))" in js
    )
    assert (
        "Bridge.call('set_sfp_total', f, sid, path[1], path[3], path[4], value, "
        "draftExtra(path))" in js
    )
    # reset to automatic clears the total, as the other derived values do
    assert "PF.set(key, kind === 'f' ? (key.endsWith('.extra') ? '0' : '') :" in js
    # a sized L1 that is not pinned stays read-only (M86)
    sized = js[js.index("function sizedSfpRows(r)") : js.index("function sfpRows(r)")]
    assert "pp-edit" not in sized
    assert "${f.total}" in sized


def test_m87_hand_written_panels_show_their_sfp_rows_read_only_with_why() -> None:
    """plan M87: on hand-written panels the BOM takes the files' port plans, so the switch
    rows are the read-only ones, with the API's sentence where the Pin button would be."""
    js = PARTS.read_text(encoding="utf-8")
    rows = js[js.index("function sfpRows(r)") : js.index("function sfpCounts(")]
    assert rows.index("if (r.sfp_hand) return sizedSfpRows(r);") < rows.index(
        "if (r.pin) return sizedSfpRows(r);"
    )
    sized = js[js.index("function sizedSfpRows(r)") : js.index("function sfpRows(r)")]
    hand = sized.index("if (r.sfp_hand) return")
    assert '<span class="muted small">${esc(r.sfp_hand)}</span>' in sized[hand:]
    assert hand < sized.index("Pin this switch to change its SFPs")


def test_m88_an_sfp_rows_links_say_where_they_come_from() -> None:
    """plan M88, ADR 0041: SFP rows show on any row with fibre, edited and read-only as on
    a switch; the Links value names its source, which the API words: the switch sizing, or
    the row's own ports and external links."""
    js = PARTS.read_text(encoding="utf-8")
    sized = js[js.index("function sizedSfpRows(r)") : js.index("function sfpRows(r)")]
    counts = js[js.index("function sfpCounts(") : js.index("function linkRow(r)")]
    for part in (sized, counts):
        assert '<span class="dv" title="${esc(f.links_from)}"><span class="dv-label">Links' in part
        assert 'title="From the switch sizing"' not in part
    # read-only (hand-written panels): a spare the row's port plan writes is the one shown
    spare = "${f.spare.override == null ? f.spare.value : f.spare.override}"
    assert f'<span class="dv-label">Spare</span><span class="dv-val">{spare}</span>' in sized


def test_m87_sfp_rows_that_differ_by_cabinet_show_each_cabinets_row() -> None:
    """plan M87: when one switch entry's BOM rows differ (an L1 entry spread over two
    cabinets of a side), each cabinet's row is shown with what it prints, read-only, and the
    typed total names the row it is set on; when they agree nothing more is drawn."""
    js = PARTS.read_text(encoding="utf-8")
    rows = js[js.index("const cabinetRows = ") : js.index("function sizedSfpRows(r)")]
    assert "(f.agree ? '' : f.rows.map((x) =>" in rows
    assert '<span class="dv-label">${esc(x.cabinet)}</span>' in rows
    assert "${esc(x.rule)} = ${x.quantity}" in rows
    assert "pp-edit" not in rows  # read-only
    sized = js[js.index("function sizedSfpRows(r)") : js.index("function sfpRows(r)")]
    assert ": cabinetRows(r, f)}" in sized
    counts = js[js.index("function sfpCounts(") : js.index("function linkRow(r)")]
    assert "${cabinetRows(r, f)}" in counts
    assert (
        "you set the total of the row in ${esc(f.on)}, which has the most links, and the spare "
        "it implies is added to every cabinet's row." in counts
    )


def test_m90_a_parts_row_draws_only_the_controls_the_page_offers() -> None:
    """Plan M90: the API decides which controls a row has (``ab``, ``placement``,
    ``bom_text``, ``cable_manager``, ``alarm``); the screen draws only what it is sent
    and never decides by role or height itself."""
    js = PARTS.read_text(encoding="utf-8")
    row = js[js.index("function partRow(p, r, last)") : js.index("  /* A Parts list for a field")]
    assert "${empty || !r.ab ? '' : `<label class=\"check prow-ab\">" in row
    assert "${r.alarm ? `<label" in row
    fresh = js[js.index("function freshRow(p, d, j)") : js.index("function setupCard(")]
    assert '${opts.length && d.ab ? `<label class="check prow-ab">' in fresh
    place = js[js.index("function placeRow(p, r)") : js.index("function partRow(")]
    assert "if (!r.part_id || !r.placement) return '';" in place
    text = js[js.index("function bomText(r)") : js.index("const PRIORITIES")]
    assert "if (!r.part_id || !r.bom_text) return '';" in text
    # a choice written on a 0 U part still shows, with what the BOM does with it
    assert "r.cable_manager.zero_u" in row
    assert "0 U: none in the BOM" in row
    assert "This part is 0 U, so the BOM has no cable manager for it." in row
    # the rules stay in the API
    assert "'annunciator'" not in js
    assert "height_u" not in row


def test_m91_add_a_device_draws_the_entries_the_page_offers() -> None:
    """Plan M91: the API lists Add a device's entries, by role then by category; several
    share a category (the workstations), so the menu and the dialog name an entry by its
    place. The row takes the entry's role and, for a role, the set-up card's id; the
    dialog offers A and B only where the entry does."""
    js = PARTS.read_text(encoding="utf-8")
    menu = js[js.index("function addDevice(p)") : js.index("let goRow = null;")]
    assert "p.parts.add_categories.map((c, i) =>" in menu
    assert 'data-action="pp-add-cat" data-i="${i}"' in menu
    assert "${n ? '' : `disabled title=\"The library has no ${esc(c.label)} parts yet.\"`}" in menu
    add = js[js.index("ACTIONS['pp-add-cat'] = ") : js.index("const looseReply = ")]
    assert "add_categories.find(" not in add
    assert "c = p.parts.add_categories[+el.dataset.i]" in add
    assert (
        '${c.ab ? \'<label class="check"><input type="checkbox" id="pa-red">'
        "A and B units (redundant)</label>' : ''}" in add
    )
    assert 'data-action="pp-add-do" data-i="${+el.dataset.i}"' in add
    assert "const base = c.id || part.toLowerCase()" in add
    assert "role: c.role };" in add
    assert "if (c.ab && v('pa-red').checked) row.redundant = true;" in add
    assert "time_server" not in js  # which roles are offered is the API's rule


def test_the_library_detail_pane_shows_a_parts_function_tags(tmp_path: Path) -> None:
    """plan M81: the detail pane's Overview lists the part's function tags, read-only, as
    plain badges; a part without tags shows no row."""
    shown = _library_js(
        "(globalThis.badge = (kind, text) => `<${kind}>${text}`,"
        " [tagRow({ tags: ['RTAC', 'SFP'] }), tagRow({ tags: [] })])",
        [],
        tmp_path,
    )

    assert shown == [
        '<dt>Function tags</dt><dd class="row lib-gap-4px"><plain>RTAC<plain>SFP</dd>',
        "",
    ]
    js = LIBRARY.read_text(encoding="utf-8")
    start, end = js.index("if (t === 'overview') body ="), js.index("else if (t === 'datasheet')")
    overview = js[start:end]
    assert "<dd>${esc(catName(d.cat))}</dd>${tagRow(d)}<dt>Tag</dt>" in overview


def _library_pane_js(
    call: str, parts: list[dict[str, Any]], tmp_path: Path, usage: Any = None
) -> Any:
    """Runs `call` against the detail pane's figures and Where used in screens-library.js, in
    node (plan N19, M168), with `all` the given `library_list` parts and `usage` the reply of
    `library_part_usage` (None: still reading)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = LIBRARY.read_text(encoding="utf-8")
    helpers = js[js.index('  /* "SEL SEL-2730M" reads') : js.index("  const F = {")]
    pane = js[
        js.index("  /* ---------- the detail pane's part (plan N19)") : js.index(
            "  ACTIONS['lib-used'] ="
        )
    ]
    rows = js[js.index("  const once = ") : js.index("  const listParts = () => listOf(LIB.list);")]
    script = tmp_path / "library-pane.js"
    script.write_text(
        "const esc = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')"
        ".replace(/\"/g, '&quot;');\n"
        "const badge = (kind, text) => `<badge ${kind}>${text}</badge>`;\n"
        "const icon = (n) => `<i ${n}>`;\n"
        "const banner = (k, t) => t, window = { addEventListener() {} }, S = {};\n"
        "const App = { route: () => ({ a: 'library' }), render() {} };\n"
        "const Bridge = { call: () => new Promise(() => {}) };\n"
        f"{helpers}\n{rows}\n"
        f"const LIB = {{ list: {{ parts: {json.dumps(parts)} }},"
        " projects: [{ substations: [1, 2] }] };\n"
        "const listParts = () => listOf(LIB.list), all = listParts();\n"
        f"{pane}\n"
        f"const reply = {json.dumps(usage)};\n"
        "if (reply) Object.assign(USE, { state: 'loaded', data: reply });\n"
        "const part = (id, brought) =>"
        " ({ ...all.find((d) => d.id === id), brought: brought || [] });\n"
        f"process.stdout.write(JSON.stringify({call}), () => process.exit(0));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _figures(part_id: str) -> list[dict[str, Any]]:
    from bomgen.app.library_detail import part_figures
    from bomgen.io.loader import load_library

    device = load_library(REPO / "data" / "library" / "psa-devices.yaml").get(part_id)
    assert device is not None
    return part_figures(device)


def _fig_rows(html: str) -> list[str]:
    return [
        r.split('<span class="lib-fig-label">', 1)[1]
        for r in html.split('<div class="lib-fig-row')[1:]
    ]


def test_n19_the_pane_shows_each_figure_with_its_source_in_the_designs_words(
    tmp_path: Path,
) -> None:
    """components.md "Figures the engine uses": a web address as its host with a copy button,
    a repeated source written once, the Assumed badge with its reason, no badge where the model
    records no source, "Not given" muted."""
    html = _library_pane_js(f"figuresBlock({json.dumps(_figures('RST2228-L2'))})", [], tmp_path)

    rows = dict(r.split("</span>", 1) for r in _fig_rows(html))
    host = '<span title="https://assets.new.siemens.com/siemens/'
    assert host in rows["Rated power"]
    assert ">assets.new.siemens.com</span>" in rows["Rated power"]
    assert 'aria-label="Copy the source of rated power"' in rows["Rated power"]
    assert "<badge plain>Datasheet</badge>" in rows["Rated power"]
    assert (
        "<span>Same source as rated power</span><span>· for the highest value</span>"
        in rows["Input range"]
    )
    assert "<span>Same source as rated power</span>" in rows["Mounting"]
    assert "<badge warn>Assumed</badge>" in rows["Ports"]
    assert "<span>the spec's example workbook</span>" in rows["Ports"]
    assert "<badge" not in rows["Supply"]
    assert "<badge" not in rows["Temperature"]
    assert (
        '<span>Not given</span></span><span class="lib-fig-badge"></span></div>' in rows["Inrush"]
    )
    assert 'role="list" aria-label="Figures the engine uses, with their sources"' in html
    assert (
        "The library records where power, inrush, the highest input voltage, mounting and ports"
        " come from." in html
    )
    assert html.count('class="lib-fig-row is-missing"') == 1


def test_n19_a_figure_with_no_source_says_so_and_a_date_follows_the_reference(
    tmp_path: Path,
) -> None:
    figures = [
        {
            "key": "power",
            "label": "Rated power",
            "value": ["20 W, continuous"],
            "source": None,
            "sized": True,
            "missing": False,
            "note": None,
        },
        {
            "key": "inrush",
            "label": "Inrush",
            "value": ["3 A for 10 ms"],
            "source": {
                "kind": "contractor",
                "ref": "Cabinet vendor return, sheet DS-2210",
                "date": "2026-10-31",
            },
            "sized": False,
            "missing": False,
            "note": None,
        },
    ]

    html = _library_pane_js(f"figuresBlock({json.dumps(figures)})", [], tmp_path)

    power, inrush = _fig_rows(html)
    assert "<badge plain>No source</badge>" in power
    assert "<badge plain>Contractor</badge>" in inrush
    assert "<span>Cabinet vendor return, sheet DS-2210</span><span>· 31 Oct 2026</span>" in inrush
    assert 'data-action="copy"' not in inrush  # a sentence has nothing to copy


def _example_usage(tmp_path: Path) -> dict[str, Any]:
    from bomgen.app.library_detail import part_usage
    from bomgen.library_store.store import LibraryStore

    shutil.copytree(REPO / "examples", tmp_path / "ws" / "example")
    return part_usage(
        [tmp_path / "ws" / "example" / "project.yaml"], LibraryStore(tmp_path / "lib"), None
    )


def test_n19_where_used_says_how_many_substations_and_opens_on_each_place(
    tmp_path: Path,
) -> None:
    usage = _example_usage(tmp_path)
    call = (
        "{ closed: usedSection(part('RST2228-L1-24MM'), all),"
        " open: (USE.open['RST2228-L1-24MM'] = true, usedSection(part('RST2228-L1-24MM'), all)) }"
    )

    out = _library_pane_js(call, _shipped_list_parts(), tmp_path, usage)

    assert '<span role="status">Used in <b>1 substation</b> of 1 project.</span>' in out["closed"]
    assert (
        'aria-expanded="false" aria-controls="lib-used-RST2228-L1-24MM">Show where</button>'
        in out["closed"]
    )
    assert "Counts the" not in out["closed"]  # the foot shows with the list
    opened = out["open"]
    assert "<h4>JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS</h4>" in opened
    assert " · built with its own library file</p>" in opened
    assert 'data-go="#/parts/l1">Parts: L1 switch</button>' in opened
    assert (
        'data-go="#/panels/psa1/devices">PSA Cabinet - 001, hand-written: 1 device</button>'
        in opened
    )
    assert 'aria-label="Open GIS Substation, Parts: L1 switch">Open</button>' in opened
    assert (
        "Counts the 1 project Home lists, 1 substation. A project in a folder the app has not"
        " listed is not counted. Nothing here changes a project." in opened
    )


def test_n19_where_used_reads_while_scanning_and_says_when_nothing_uses_a_part(
    tmp_path: Path,
) -> None:
    usage = {
        "projects": [
            {
                "name": "Training",
                "file": "C:/t/project.yaml",
                "folder": "C:/t",
                "library": None,
                "problem": None,
                "substations": [
                    {
                        "id": "t01",
                        "name": "Training substation",
                        "problem": "Its files have 2 errors, so its rows were not read."
                        " Open Checks there.",
                        "uses": None,
                    }
                ],
            }
        ],
        "counted": {"projects": 1, "substations": 1, "unreadable": 1},
    }
    call = (
        "{ none: usedSection(part('RST2228-L2'), all),"
        " brought: (USE.open['LPA37-696'] = true,"
        " usedSection(part('LPA37-696', ['NAP-K55']), all)) }"
    )

    out = _library_pane_js(call, _shipped_list_parts(), tmp_path, usage)
    reading = _library_pane_js(
        "usedSection(part('RST2228-L2'), all)", _shipped_list_parts(), tmp_path
    )

    assert 'aria-busy="true">Reading 2 substations in 1 project…</p>' in reading
    assert '<span role="status">No project on this PC uses this part.</span>' in out["none"]
    assert "Show where" in out["none"]
    assert '<span role="status">No project uses this part directly.</span>' in out["brought"]
    assert "<h4>Brought by other parts</h4>" in out["brought"]
    assert (
        'data-action="lib-select" data-id="NAP-K55">'
        'Ultraview <span class="muted">NAP-K55</span></button>' in out["brought"]
    )
    assert '</button> <span class="muted">comes with it</span>' in out["brought"]
    assert (
        "<span>Its files have 2 errors, so its rows were not read. Open Checks there.</span>"
        in out["brought"]
    )
    assert "; 1 could not be read." in out["brought"]


def test_n19_a_part_no_project_uses_says_so_with_what_was_counted(tmp_path: Path) -> None:
    usage = {"projects": [], "counted": {"projects": 0, "substations": 0, "unreadable": 0}}

    html = _library_pane_js(
        "usedSection(part('RST2228-L2'), all)", _shipped_list_parts(), tmp_path, usage
    )

    assert '<span role="status">No project on this PC uses this part.</span>' in html
    assert "Show where" not in html
    assert "Counts the 0 projects Home lists, 0 substations." in html


def test_n19_the_lists_assumed_mark_names_the_assumed_figures_in_its_tooltip() -> None:
    js = LIBRARY.read_text(encoding="utf-8")
    assert (
        "title=\"${esc(cap(`assumed: ${d.assumed.join(', ')}`))}\">"
        "${badge('warn', 'Assumed', 'warn')}" in js
    )
    assert "(!F.assumed || d.assumed.length)" in js  # the filter keeps the parts that have one
    assert "Bridge.call('library_overview')" in js  # the facts and the catalogues only (C3)
    assert "o.devices" not in js
    assert ".records[" not in js


def _kit_section(
    page: dict[str, Any], own: bool, tmp_path: Path, call: str = "kitSection(page, 'all.', own)"
) -> Any:
    """The Cabinet housekeeping section's HTML for ``page`` (or what ``call`` gives), from
    screens-panel-editor.js in node, with the form helpers stubbed to bare controls."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    start, end = "  /* ---------- Cabinet housekeeping", "  /* ---------- Miscellaneous"
    script = tmp_path / "kit-section.js"
    script.write_text(
        "const esc = (s) => String(s == null ? '' : s), str = esc, badge = (k, t) => t;\n"
        "const dig = (o, path) => path.reduce((x, k) => (x == null ? x : x[k]), o);\n"
        'const num = (k) => `<input id="${k}">`, stripQty = () => "";\n'
        "const field = (label, control) => `<label>${label}</label>${control}`;\n"
        "const edit = (k, label, control, help) => field(label, control) + (help || '');\n"
        'const choice = (k, opts) => `<select id="${k}">${opts.map(([v, t]) => '
        '`<option value="${v}">${t}</option>`).join("")}</select>`;\n'
        f"{js[js.index(start) : js.index(end)]}\n"
        f"const page = {json.dumps(page)}, own = {json.dumps(own)};\n"
        f"console.log(JSON.stringify({call}));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def _socket_select(html: str) -> str:
    select = html[html.index('<select id="hk.all.socket">') :]
    return select[: select.index("</select>")]


def test_the_socket_is_picked_from_the_librarys_sockets(tmp_path: Path) -> None:
    """M56's open end: the panel's socket from the library's sockets (the API's list);
    empty is the catalogue's, or the shared choice for a panel with no kit of its own."""
    kit = {"own": False, "value": {}, "shared": {}}
    page: dict[str, Any] = {
        "panel": {"generated": True},
        "options": [{"key": "housekeeping"} | kit],
        "housekeeping": {
            "defaults": dict.fromkeys(
                ("lamps", "fans", "thermostats_forced", "thermostats_natural", "filters"), 1
            ),
            "unavailable": {},
            "ratings": {},
            "sockets": [
                {"part_id": "SOCKET-730076", "label": "Legrand 730076"},
                {"part_id": "SOCKET-B", "label": "Schneider Lisse"},
            ],
            "socket_default": "SOCKET-730076",
        },
    }

    html = _kit_section(page, False, tmp_path)

    select = _socket_select(html)
    assert '<option value="">Default: Legrand 730076</option>' in select
    assert '<option value="SOCKET-B">Schneider Lisse</option>' in select
    assert "Fitted when the panel has an auxiliary socket (Options above)." in html
    page["options"] = [{"key": "housekeeping"} | kit | {"shared": {"socket": "SOCKET-B"}}]
    select = _socket_select(_kit_section(page, True, tmp_path))
    assert '<option value="">Shared: Schneider Lisse</option>' in select


ADD_ONE = "Add one under Library \u203a Catalogues \u203a Housekeeping."


def _kit_page(unavailable: dict[str, str]) -> dict[str, Any]:
    return {
        "panel": {"generated": False},
        "options": [{"key": "housekeeping", "own": False, "value": {}, "shared": {}}],
        "housekeeping": {
            "defaults": dict.fromkeys(
                ("lamps", "fans", "thermostats_forced", "thermostats_natural", "filters"), 1
            ),
            "unavailable": unavailable,
            "ratings": {},
            "sockets": [],
            "socket_default": "SOCKET-730076",
        },
    }


def _select(html: str, key: str) -> str:
    select = html[html.index(f'<select id="{key}">') :]
    return select[: select.index("</select>")]


def test_a_housekeeping_part_the_library_lacks_is_offered_greyed_with_the_reason(
    tmp_path: Path,
) -> None:
    """Plan M124: the heater and hygrostat stay on the form, their Yes greyed so it cannot be
    chosen, and the page's reason is the help; with the parts, Yes is offered as before."""
    lacking = {
        "heater": "This library has no heater part",
        "hygrostat": "This library has no hygrostat part",
    }
    html = _kit_section(_kit_page(lacking), False, tmp_path)

    for role in ("heater", "hygrostat"):
        select = _select(html, f"hk.all.{role}")
        assert '<option value="true" disabled>Yes</option>' in select
        assert '<option value="false">No</option>' in select
        assert f"This library has no {role} part." in html
    assert ADD_ONE in html

    html = _kit_section(_kit_page({}), False, tmp_path)
    assert "disabled" not in html
    assert "This library has no" not in html
    assert '<option value="true">Yes</option>' in _select(html, "hk.all.heater")
    assert "Adds its row, its own breaker and its strips." in html


def test_a_smoke_detector_the_library_lacks_cannot_be_supplied_with_the_panel(
    tmp_path: Path,
) -> None:
    """Plan M124: Options offers "Supplied with the panel" greyed, with the page's reason, when
    the library has no smoke detector part; which parts are lacking is the page's, never the
    screen's."""
    smoke = (
        '<select id="o.all.smoke_detector"><option value="terminals">Terminals only</option>'
        '<option value="supplied">Supplied with the panel</option></select>'
    )
    call = f"offer(page, 'smoke_detector', {json.dumps(smoke)}, '')"
    lacking = {"smoke_detector": "This library has no smoke detector part"}

    ctl, help_ = _kit_section(_kit_page(lacking), False, tmp_path, call)
    assert '<option value="supplied" disabled>Supplied with the panel</option>' in ctl
    assert '<option value="terminals">Terminals only</option>' in ctl
    assert help_ == f"This library has no smoke detector part. {ADD_ONE}"
    assert _kit_section(_kit_page({}), False, tmp_path, call) == [smoke, ""]

    js = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    rows = js[js.index("  function options(p) {") : js.index("  /* ADR 0040: what the engine")]
    assert "offer(p, k, opts ? choice(key, opts)" in rows
    hand = js[js.index("  function handOptions(p) {") : js.index("  function options(p) {")]
    assert "offer(p, k, Array.isArray(kind) ? choice(key" in hand
    assert "This library has no" not in js  # the reason is the page's


def test_design_basis_sets_the_nameplate_text_of_a_redbox_and_a_media_converter(
    tmp_path: Path,
) -> None:
    """ADR 0038's open end: the Design basis nameplate patterns (plan M75) include the two
    new network categories, after the gateways as "Add a device" offers them, and every
    key is a category the model's tagging takes."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    js = (UI_DIR / "screens-substation.js").read_text(encoding="utf-8")
    start = js.index("  const PLATES = [")
    script = tmp_path / "plates.js"
    script.write_text(
        f"{js[start : js.index(chr(10), start)]}\nconsole.log(JSON.stringify(PLATES));\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    plates = [tuple(p) for p in json.loads(run.stdout)]
    keys = [c for c, _ in plates]
    gateway = keys.index("gateway")
    assert plates[gateway + 1 : gateway + 3] == [
        ("redbox", "RedBoxes"),
        ("media_converter", "Media converters"),
    ]
    assert Tagging.model_validate({"nameplate_pattern": dict.fromkeys(keys, "{tag}")})


def test_a_refused_mcb_rating_is_shown_on_its_field_when_the_panel_opens() -> None:
    """Plan M106: the page's refused ratings become the field messages of the panel's form,
    the hand-written one's or the generated panels' (scoped all or by number), keyed as the
    form keys the option and the housekeeping branch rating."""
    editor = (UI_DIR / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "PE.page = p; seedRefused(p);" in editor
    assert "D = gen ? PD : HD" in editor
    assert "`${all ? 'all' : r.path[2]}.`" in editor
    assert "`hk.${scope}${f.slice(1).join('.')}` : `o.${scope}${f[0]}`" in editor
    assert "D.errors[k] = r.message" in editor


# Design rulings 2 and 4 of M135 on the rack screens (M139; docs/ui/components.md "Rack",
# "Two marks, two meanings", and "Part row", "Names of rows")

_M139_WAIST = '<path d="M2.5 12h4.5M9.75 12h4.5M17 12h4.5"/>'


def _m139_kvm(**kw: Any) -> dict[str, Any]:
    """A 1 U KVM at waist height, U 15, on Panel layout."""
    kvm: dict[str, Any] = {
        "device": "kvm",
        "role": "kvm",
        "tag": "PSA1-KVM-01",
        "label": "KVM",
        "name": "KVM",
        "part_name": "Raritan DKX4",
        "side": None,
        "waist": True,
        "top_u": 15,
        "cable_manager_u": 0,
    }
    return _preview_unit(**(kvm | kw))


def _m139_tile(html: str, uid: str) -> str:
    start = html.rindex("<button", 0, html.index(f'data-uid="{uid}"'))
    return html[start : html.index("</button>", start)]


def test_m135_ruling_2_the_check_marks_only_the_selected_unit(tmp_path: Path) -> None:
    page = _layout_with_units(True, _m139_kvm())
    rest = _m139_tile(_layout_screen(page, tmp_path), "1:kvm#1:")
    assert 'data-icon="check"' not in rest
    assert (
        '<span class="eu-flag eu-flag--waist" title="Bottom edge at waist height">'
        '<svg data-icon="waist"></svg></span>'
    ) in rest
    assert "eu-flag--ok" not in rest
    assert 'aria-label="KVM, Raritan DKX4, common, U 15, 1 U, at waist height"' in rest

    steps = "ACTIONS['dp-sel']({ dataset: { uid: '1:kvm#1:' }, tagName: 'TR' });"
    chosen = _m139_tile(_layout_screen(page, tmp_path, steps), "1:kvm#1:")
    assert chosen.count('data-icon="check"') == 1
    assert chosen.index('data-icon="check"') < chosen.index('class="eu-name"')
    assert chosen.index('class="eu-name"') < chosen.index('data-icon="waist"')
    assert 'aria-label="KVM, Raritan DKX4, common, U 15, 1 U, at waist height, selected"' in chosen


def test_m135_ruling_2_a_kvm_away_from_waist_height_keeps_the_warning_flag(
    tmp_path: Path,
) -> None:
    page = _layout_with_units(True, _m139_kvm(away_from_waist=True, pinned=True, top_u=20))
    tile = _m139_tile(_layout_screen(page, tmp_path), "1:kvm#1:")
    assert 'data-icon="waist"' not in tile
    assert '<svg data-icon="warn"></svg>' in tile
    assert ", away from waist height" in tile


def test_m135_ruling_2_the_waist_glyph_is_a_short_dashed_rule_in_action_text() -> None:
    assert _g9_icon("waist") == _M139_WAIST
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert re.search(r"^\.eu-flag--waist \{ color: var\(--color-action-text\); \}", css, re.M)
    js = DEVICE_PREVIEW.read_text(encoding="utf-8")
    assert "eu-flag--ok" not in js


def test_m135_ruling_4_a_panel_layout_unit_is_named_by_its_row_and_its_tag_describes_it(
    tmp_path: Path,
) -> None:
    unit = _preview_unit(n=2, name="L1 switch (2 of 3)", of=3, tag="PSA1-L1-ESW-A12")
    html = _layout_screen(_layout_with_units(True, unit), tmp_path)
    tile = _m139_tile(html, "1:l1#2:a")
    name = re.search(r'aria-label="([^"]*)"', tile)
    assert name is not None
    assert name.group(1).startswith("L1 switch (2 of 3), Siemens RST-2228, side A, U 29 to 30,")
    assert "PSA1-L1-ESW-A12" not in name.group(1)
    assert 'aria-describedby="rack-tag-1-l1-2-a dp-keys"' in tile
    assert '<span class="sr-only" id="rack-tag-1-l1-2-a">PSA1-L1-ESW-A12</span>' in tile
    row = html[html.index('<tr data-uid="1:l1#2:a"') :]
    assert (
        '<td class="nowrap">L1 switch (2 of 3)<span class="cell-sub mono">PSA1-L1-ESW-A12</span>'
        "</td>"
    ) in row


def test_m135_ruling_4_a_board_unit_is_named_n_of_count_with_its_part(
    tmp_path: Path,
) -> None:
    steps = "ACTIONS['pv-select-dev']({ dataset: { uid: '1:l1#2:A' } }); out(board());"
    html = _board_run(_n16_board(tmp_path, ("l1", 2)), steps, tmp_path)
    tile = html[html.rindex("<button", 0, html.index('data-uid="1:l1#2:A"')) :]
    tile = tile[: tile.index(">", tile.index("aria-label"))]
    assert (  # N9: the accessible name Panel layout gives the same unit
        'aria-label="L1 switch (2 of 3), Siemens RST-2228, side A, U 23 to 24, 1 U and a 1 U '
        'cable manager, selected"'
    ) in tile


def test_m135_ruling_4_the_boards_changes_name_a_unit_n_of_count(tmp_path: Path) -> None:
    replies = _n16_board(tmp_path, ("l1", 2))
    page = replies["set_layout_removed"]["page"] | {
        "removed": [{"device": "l1", "unit": 2, "side": None}],
        "overrides": [{"pair": "l1", "unit": 3, "panel": [1, 2], "position": None}],
    }
    steps = "ACTIONS['pv-changes'](); out(board());"
    html = _board_run(replies | {"substation_layout": page}, steps, tmp_path)
    assert "Pinned L1 switch (3 of 3, pair) to panels 1 and 2</span>" in html
    assert "Deleted L1 switch (2 of 3)</span>" in html


# Plan M152, Q156 (3) option (a): the board draws the waist mark and the warning flag as
# Panel layout does (docs/ui/components.md "Rack", "Two marks, two meanings")


def _m152_board_kvm(tmp_path: Path, **marks: bool) -> tuple[dict[str, Any], str]:
    """The example's board with its GPS clock drawn as a KVM, and that unit's uid."""
    replies = _n16_board(tmp_path, ("l1", 2))
    found = ""
    for p in replies["substation_layout"]["panels"]:
        for u in p["units"]:
            if u["device"] == "gps":
                u.update({"name": "KVM", "row": "KVM", "waist": True} | marks)
                found = f"{p['number']}:{u['key']}:"
    return replies, found


def _m152_tile(html: str, uid: str) -> str:
    start = html.rindex("<button", 0, html.index(f'data-uid="{uid}"'))
    return html[start : html.index("</button>", start)]


def test_q156_the_board_marks_a_kvm_at_waist_height(tmp_path: Path) -> None:
    replies, uid = _m152_board_kvm(tmp_path, away_from_waist=False)
    tile = _m152_tile(_board_run(replies, "out(board());", tmp_path), uid)
    waist = (
        '<span class="eu-flag eu-flag--waist" title="Bottom edge at waist height">'
        '<svg data-icon="waist"></svg></span><span class="eu-h">1 U</span>'
    )
    assert waist in tile  # the mark, then the height, at the right
    assert 'data-icon="warn"' not in tile
    assert 'data-icon="check"' not in tile  # the check means selected, and only that
    assert 'aria-label="KVM, SEL SEL-2488, common, U 32, 1 U, at waist height"' in tile

    steps = f"ACTIONS['pv-select-dev']({{ dataset: {{ uid: '{uid}' }} }}); out(board());"
    chosen = _m152_tile(_board_run(replies, steps, tmp_path), uid)
    assert chosen.index('data-icon="check"') < chosen.index('<span class="eu-name">KVM</span>')
    assert chosen.index('<span class="eu-name">KVM</span>') < chosen.index('data-icon="waist"')
    assert 'aria-label="KVM, SEL SEL-2488, common, U 32, 1 U, at waist height, selected"' in chosen


def test_q156_the_board_flags_a_kvm_away_from_waist_height(tmp_path: Path) -> None:
    replies, uid = _m152_board_kvm(tmp_path, away_from_waist=True, pinned=True)
    tile = _m152_tile(_board_run(replies, "out(board());", tmp_path), uid)
    assert (
        '<span class="eu-flag eu-flag--warn" title="Pinned away from waist height">'
        '<svg data-icon="warn"></svg></span>'
    ) in tile
    assert 'data-icon="waist"' not in tile
    assert tile.index('data-icon="pin"') < tile.index('data-icon="warn"')
    assert ", pinned, away from waist height" in tile


def test_q156_a_board_unit_that_is_no_kvm_has_no_waist_mark(tmp_path: Path) -> None:
    replies, _uid = _m152_board_kvm(tmp_path, away_from_waist=False)
    html = _board_run(replies, "out(board());", tmp_path)
    assert html.count('data-icon="waist"') == 1
    assert html.count("waist height") == 2  # the KVM's tooltip and its accessible name


def test_q156_the_boards_warning_flag_is_in_the_warning_colour() -> None:
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".eu-flag--warn { color: var(--color-warning); }" in css  # N9: the rack's flag


# M169: the Keys and words dialog (docs/ui/screens.md "Keys and words"; D7, the rest of N16).

_M169_KEY = r"""
const key = (k, target) => (T.docL.keydown || []).forEach((f) => f({ key: k, target,
  ctrlKey: false, altKey: false, metaKey: false, shiftKey: false, preventDefault() {} }));
const page_ = { closest: () => null };
const field_ = { tagName: 'INPUT', type: 'text',
  closest: (sel) => (/(^|, )input/.test(sel) ? {} : null) };
const heads = () => [...T.els.overlay.innerHTML.matchAll(/<h3[^>]*>([^<]*)<\/h3>/g)]
  .map((m) => m[1]);
"""


def _m169_shell(steps: str, tmp_path: Path) -> Any:
    """Runs the shell with keys.js on the stand-in page; ``steps`` fills ``out``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    names = ("bridge.js", "icons.js", "ui.js", "keys.js")
    sources = [(UI_DIR / n).read_text(encoding="utf-8") for n in names]
    script = tmp_path / "m169.js"
    script.write_text(
        _FAKE_DOM
        + _M137_PRELUDE
        + "\n".join(sources)
        + _M137_DRIVER
        + _M169_KEY
        + f"(async () => {{ {steps}\n"
        + "process.stdout.write(JSON.stringify(out) + '\\n', () => process.exit(0)); })();\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


def test_m169_keys_js_loads_after_the_shell_and_before_the_screens() -> None:
    """A screen registers its keys as it loads, so the registry is there first."""
    index = (UI_DIR / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r'<script src="([^"]+)"></script>', index)
    assert scripts.index("keys.js") == scripts.index("ui.js") + 1
    assert all(
        scripts.index(s) > scripts.index("keys.js") for s in scripts if s.startswith("screens-")
    )


def test_m169_the_top_bar_has_a_button_named_keys_and_words(tmp_path: Path) -> None:
    out = _m169_shell(
        "open('gis01'); visit('#/parts'); await tick(); out.bar = T.els.bar.innerHTML;", tmp_path
    )
    assert (
        '<button class="bar-btn bar-btn--icon" data-action="help" aria-label="Keys and words"'
        ' title="Keys and words" aria-keyshortcuts="?">'
    ) in out["bar"]


def test_m169_the_question_mark_opens_and_closes_the_dialog(tmp_path: Path) -> None:
    """`?` opens it from any screen and `?` again closes it; it does nothing while the focus is
    in a field (a "?" must be typeable) nor while another dialog is open."""
    steps = """
      open('gis01'); visit('#/home'); await tick();
      key('?', field_); out.inField = T.els.overlay.innerHTML;
      key('?', page_); out.opened = T.els.overlay.innerHTML;
      key('?', page_); out.closed = T.els.overlay.innerHTML;
      App.dialog({ title: 'Delete the substation?', body: '', actions: '' });
      key('?', page_); out.other = T.els.overlay.innerHTML;
    """
    out = _m169_shell(steps, tmp_path)
    assert out["inField"] == ""
    assert '<h2 id="dlg-title">Keys and words</h2>' in out["opened"]
    assert 'class="dialog dialog--ref"' in out["opened"]
    assert out["closed"] == ""
    assert "Delete the substation?" in out["other"]
    assert "Keys and words" not in out["other"]


def test_m169_the_keys_tab_lists_every_registered_row_with_this_screens_block_first(
    tmp_path: Path,
) -> None:
    steps = """
      App.registerKeys({ id: 'parts-rows', title: 'Parts: the rows', route: 'parts',
        note: 'A note.', rows: [{ keys: ['\u2191', '\u2193'], join: 'or', does: 'Move a row.' },
          { keys: ['Tab', 'Shift+Tab'], does: 'Leave the table.' }] });
      open('gis01'); visit('#/parts'); await tick();
      App.ACTIONS.help(); out.onParts = heads(); out.html = T.els.overlay.innerHTML;
      App.closeDialog(); visit('#/home'); await tick();
      App.ACTIONS.help(); out.onHome = heads(); out.home = T.els.overlay.innerHTML;
    """
    out = _m169_shell(steps, tmp_path)
    assert out["onParts"] == [
        "On this screen: Parts: the rows",
        "Everywhere",
        "Dialogs",
        "Tabs and tables",
    ]
    assert out["onHome"] == ["Everywhere", "Dialogs", "Tabs and tables", "Parts: the rows"]
    html = out["html"]
    assert "The keys of this screen come first." in html
    assert "The keys that work everywhere come first." in out["home"]
    assert (
        '<tr><td><kbd class="kbd">\u2191</kbd><span class="or">or</span><kbd class="kbd">\u2193'
        "</kbd></td><td>Move a row.</td></tr>"
    ) in html
    assert (
        '<tr><td><kbd class="kbd">Tab</kbd><kbd class="kbd">Shift+Tab</kbd></td>'
        "<td>Leave the table.</td></tr>"
    ) in html
    assert '<p class="kw-note">A note.</p>' in html
    # the shell's own rows: each key it lists has its handler in ui.js or index.html
    for shown in ("F6", "Ctrl+O", "Ctrl+S", "Esc", "?", "Enter", "\u2190", "\u2192"):
        assert f'<kbd class="kbd">{shown}</kbd>' in html, shown
    assert 'id="kw-tab-keys" aria-selected="true"' in html
    assert 'role="tabpanel" aria-labelledby="kw-tab-keys"' in html
    assert 'Press <kbd class="kbd">?</kbd> to open or close this window.' in html
    assert '<button class="btn btn--primary" data-action="close">Close</button>' in html
    assert "style=" not in html


def test_m169_a_block_registered_again_replaces_the_earlier_one(tmp_path: Path) -> None:
    """Plan N9 turns the boards' two blocks into one: a block is known by its id."""
    steps = """
      const row = (does) => ({ keys: ['Enter'], does });
      App.registerKeys({ id: 'racks', title: 'Panels', route: 'panels', rows: [row('Old.')] });
      App.registerKeys({ id: 'racks', title: 'Panels and Panel layout',
        route: ['panels', 'device-preview'], rows: [row('New.')] });
      App.SCREENS['device-preview'] = page('Panel layout');
      open('gis01'); visit('#/device-preview'); await tick();
      App.ACTIONS.help(); out.heads = heads(); out.html = T.els.overlay.innerHTML;
    """
    out = _m169_shell(steps, tmp_path)
    assert out["heads"][0] == "On this screen: Panels and Panel layout"
    assert out["heads"].count("Panels") == 0
    assert "New." in out["html"]
    assert "Old." not in out["html"]


def test_m169_the_words_tab_holds_the_twenty_words_with_the_state_badges(tmp_path: Path) -> None:
    steps = """
      open('gis01'); visit('#/home'); await tick();
      App.ACTIONS.help(); App.ACTIONS['kw-tab']({ dataset: { v: 'words' } });
      out.html = T.els.overlay.innerHTML; out.heads = heads();
    """
    out = _m169_shell(steps, tmp_path)
    html = out["html"]
    assert out["heads"] == [
        "What a check says",
        "Whether you can issue",
        "Panels",
        "Parts and the library",
    ]
    words = re.findall(r"<dt>(.*?)</dt>", html)
    assert len(words) == 20
    assert [re.sub(r"<[^>]+>", "", w) for w in words[:8]] == [
        "Error",
        "Failed",
        "Warning",
        "Passed",
        "Skipped",
        "Not checked",
        "Accepted",
        "Assumed",
    ]
    assert words[0].startswith('<span class="badge badge--bad">')  # the badge the screens use
    assert words[4].startswith('<span class="badge badge--plain">')
    assert re.sub(r"<[^>]+>", "", words[-1]) == "Local library version"
    assert 'id="kw-tab-words" aria-selected="true"' in html
    assert "style=" not in html


# -- M174 (plan Q183 (2)): Tab out of a changed field of the device editor --------------------


def _m174_replies(tmp_path: Path, part: str) -> dict[str, Any]:
    """The library endpoints the device editor calls, answered by the bridge over a copy of
    the example library."""
    from bomgen.library_store.package import pack
    from bomgen.library_store.store import LibraryStore

    package = tmp_path / "psa.bomlib"
    pack(REPO / "examples" / "library.yaml", package, name="psa-devices", version="1.0.0")
    LibraryStore(tmp_path / "libraries").import_package(package)
    api = Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )
    answers = {
        "library_overview": api.library_overview(),
        "library_list": api.library_list(),
        "library_versions": api.library_versions(),
        "library_pending": api.library_pending(),
        "library_device": api.library_device(part),
        "library_alternatives": api.library_alternatives(part),
        "library_part_usage": api.library_part_usage(),  # the In use banner's scan (M184)
    }
    replies: dict[str, Any] = {}
    for name, envelope in answers.items():
        assert envelope["ok"] is True, (name, envelope)
        replies[name] = json.loads(json.dumps(envelope["data"]))
    return replies


def test_m174_tab_out_of_a_changed_editor_field_lands_on_the_next_field(tmp_path: Path) -> None:
    """Plan Q183 (2): a changed field fires `change` as Tab leaves it, the browser ends that
    task (its microtasks run) and only then moves the focus. The editor redraws after the move,
    so the redraw gives the focus to the field the Tab went to, three fields in a row."""
    part = "SEL-3555-RTAC"
    # picker.js holds App.partField, which Successor on Identity draws (M184)
    scripts = ("picker.js", "screens-library.js", "screens-libcsv.js", "screens-libedit.js")
    steps = f"""
      await visit('#/library/device/{part}');
      const shown = main().includes('id="de-make"') && main().includes('id="de-model"');
      const path = ['de-make', 'de-model', 'de-ordering_code', 'de-description_template'];
      const seen = [];
      for (let i = 0; i < 3; i++) {{
        T.active = focusable(path[i]); T.focused.length = 0;
        const target = {{ id: path[i], value: 'changed ' + i, type: 'text', dataset: {{}},
          closest: () => null }};
        (T.docL.change || []).forEach((f) => f({{ target }}));
        await Promise.resolve();  // the change listener's task ends before the focus moves
        const during = T.focused.slice();
        T.active = focusable(path[i + 1]);
        await tick();
        seen.push({{ during, after: [...new Set(T.focused)] }});
      }}
      out({{ shown, seen }});
    """
    result = _m141_run(tmp_path, scripts, _m174_replies(tmp_path, part), steps)
    assert result["shown"] is True
    assert result["seen"] == [
        {"during": [], "after": ["de-model"]},
        {"during": [], "after": ["de-ordering_code"]},
        {"during": [], "after": ["de-description_template"]},
    ]


def test_q183_the_device_editor_redraws_through_the_shells_delayed_redraw() -> None:
    """Plan Q183 (2), M174: a field's change redraws once the key or the press that made it is
    over. The shell's `renderSoon` waits for the pointer to come up (G5), so a click on Save
    device right after typing still finds its button; the editor reaches it through `App`."""
    ui = (UI_DIR / "ui.js").read_text(encoding="utf-8")
    export = ui[ui.index("window.App = {") :]
    assert " renderSoon," in export[: export.index("};")]
    editor = (UI_DIR / "screens-libedit.js").read_text(encoding="utf-8")
    assert "const redrawSoon = () => App.renderSoon();" in editor
    assert "queueMicrotask(App.render)" not in editor
    assert "setTimeout(App.render, 0)" not in editor


def test_m175_spares_reads_its_list_again_when_the_page_is_opened_again(tmp_path: Path) -> None:
    """A save on another page changes the list (the spares policy on Settings, Design basis,
    a part on Parts). The page read it once and kept it, so it showed the old policy after a
    save; leaving the page now drops what it read."""
    snaps = _failed_load(
        tmp_path,
        ("screens-spares.js",),
        "#/spares",
        {"spares": [_M143_SPARES]},
        ("open", "leave", "open"),
    )
    assert "spares" in snaps["open"]["calls"]  # the first visit reads the list
    assert "spares" in snaps["open-last"]["calls"]  # and so does the second


def test_m186_loose_material_redraws_through_the_shells_delayed_redraw() -> None:
    """A changed field redraws once the key or the press that made it is over (the shell's
    `renderSoon`, G5). Loose material redrew in a microtask of the change event: a click on
    Save changes straight after typing lost its button, and Tab left the focus on the page
    (seen in Edge on v0.8.0, as the device editor before M174)."""
    loose = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")
    assert "if (r || t.id === 'lm-host') App.renderSoon();" in loose
    assert "queueMicrotask(App.render)" not in loose


def test_m187_loose_material_adds_a_library_part_with_the_one_part_picker() -> None:
    """Plan N19, the last place of the lead's: Add from library… is the part picker, open with
    the dialog, over every library part and the parts as ordered on Parts (the older list had
    both: it read the substation's resolved library). Its own search box and radio list are
    gone, with the data-quality key only they read; an empty field is refused in the words the
    panel editor uses."""
    loose = (UI_DIR / "screens-loose.js").read_text(encoding="utf-8")
    assert (
        "App.partField('lm-part', { label: 'Library part', value: '', "
        "load: App.substationParts," in loose
    )
    assert "App.openPartPicker('lm-part');" in loose
    add = loose[loose.index("ACTIONS['lm-add-lib-do'] = ") :]
    add = add[: add.index("ACTIONS['lm-add-free'] = ")]
    assert "const id = $('#lm-part').value" in add
    assert "banner('bad', 'Pick a part from the library.')" in add
    assert "$('#lm-part').focus();" in add
    for gone in ('id="lm-q"', "pickRows", 'name="lm-part"', "data_quality", "pick-list"):
        assert gone not in loose, gone
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    for rule in (".pick-row", ".pick-list", ".lm-none"):
        assert rule not in css, rule
    page = (UI_DIR.parent / "loose.py").read_text(encoding="utf-8")
    assert "data_quality" not in page
