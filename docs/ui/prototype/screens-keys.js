/* Keys and words (plans D7 and N16, M140, proposed, not approved): one dialog behind the Help button and the ? key.
   components.md "Keys and words dialog"; screens.md "Keys and words". The keys listed are the ones the app has or the
   accepted designs give it; in the app each screen registers its own rows, so a key is added where it is built. */
(function () {
  const { esc, S, ACTIONS, dialog, closeDialog, badge, go, $ } = App;
  const k = (...ks) => ks.map((x) => `<kbd class="kbd">${esc(x)}</kbd>`).join('');
  const or = (...ks) => ks.map((x) => k(x)).join('<span class="or">or</span>');

  /* ---------- the keys, by screen; "here" names the route that opens a block first ---------- */
  const KEYS = [
    { id: 'all', title: 'Everywhere', rows: [
      [k('Tab') + ' ' + k('Shift+Tab'), 'Move through the controls. The first stop on a page is “Skip to content”, which jumps past the navigation.'],
      [or('F6', 'Shift+F6'), 'Move between the navigation, the page and the status bar.'],
      [k('Ctrl+O'), 'Open a project.'],
      [k('Ctrl+S'), 'Save the changes on a form page: Project, Settings, Parts, Loose material, a device.'],
      [k('Ctrl+Z'), 'Undo a pin, unpin, move or delete on the Panels board and Panel layout. Other screens show an Undo button in the message that follows the action.'],
      [k('?'), 'Open or close this window. It does nothing while you are typing in a field.'],
      [k('Esc'), 'Close the open dialog, menu or picker. Cancel a drag, or an edit in a field.']] },
    { id: 'dialog', title: 'Dialogs', rows: [
      [k('Enter'), 'In a text field, presses the dialog’s main button. A delete dialog has none, so Enter never deletes.'],
      [k('Esc'), 'Cancel. Typed text is not kept.'],
      [k('Tab'), 'Stays inside the dialog. When it closes, the focus returns to where you were.']] },
    { id: 'lists', title: 'Tabs and tables', rows: [
      [or('←', '→'), 'Switch tab. The tab opens as you move.'],
      [or('Enter', 'Space'), 'Open or select the focused row.']] },
    { id: 'library', here: 'library', title: 'Library: the Devices list', rows: [
      [k('Enter') + ' ' + k('Space'), 'On Filters: open or close the filters. On a column heading: sort by it, then reverse, then back to the library’s order.'],
      [or('↑', '↓', 'Home', 'End'), 'On a row: move to the previous, next, first or last row.'],
      [or('Enter', 'Space'), 'On a row: select it. On a narrow window this opens the detail as its own view; Esc returns to the list.'],
      [or('←', '→'), 'In the filters: move between the chips of a group. Tab goes to the next group.'],
      [or('Enter', 'Space'), 'In the filters: turn the chip on or off.'],
      [k('Esc'), 'Close the filters and return to the Filters button.']] },
    { id: 'board', here: 'panels', title: 'Panels and Panel layout: the racks', note: 'The board shows Enter, Space, Alt+arrows, Delete, Ctrl+Z and Esc today; P, U, O and ? come with plan N9.', rows: [
      [k('Tab'), 'Visit the units, panel by panel, left to right.'],
      [or('Enter', 'Space'), 'Select the unit, or clear the selection. The bar above the racks names it.'],
      [or('Alt+↑', 'Alt+↓'), 'Move it up or down one place in its panel, and pin it.'],
      [or('Alt+←', 'Alt+→'), 'Move it to the panel before or after, and pin it.'],
      [k('P'), 'Pin it where it is.'],
      [k('U'), 'Unpin it: the layout places it again.'],
      [k('O'), 'Open its row on Parts.'],
      [k('Delete'), 'Delete it from the BOM (a pair goes together). A message tells you and offers Undo.'],
      [k('Ctrl+Z'), 'Undo the last pin, unpin, move or delete. One history for both screens.'],
      [k('Esc'), 'Cancel a drag. Otherwise clear the selection.']] },
    { id: 'parts', here: 'parts', title: 'Parts: the rows', rows: [
      [or('↑', '↓', 'Home', 'End'), 'Move to the previous, next, first or last row. Nothing opens.'],
      [or('Enter', 'Space'), 'Open or close the row.'],
      [or('Alt+↑', 'Alt+↓'), 'Move the row up or down one place.'],
      [k('Esc'), 'In a row’s details: go back to the row’s summary. In a value you are editing: cancel the edit.']] },
    { id: 'picker', title: 'The part picker', rows: [
      [k('↓'), 'On a part field: open the picker.'],
      [or('↑', '↓') + ' · ' + or('PgUp', 'PgDn'), 'Move the active part by one, or by eight.'],
      [k('Enter'), 'Pick the active part.'],
      [k('Tab'), 'From the search to the filter chips. Leaving the picker closes it without picking.'],
      [k('Esc'), 'Close without picking. A dialog the picker is in stays open.']] }
  ];

  /* ---------- the words states.md fixes, and the few more an engineer asks about ---------- */
  const WORDS = [
    { title: 'What a check says', items: [
      ['Error', 'bad', 'An input is wrong and the build cannot run.'],
      ['Failed', 'bad', 'The check ran and the result is not acceptable, for example a fan too small. You can still build a draft. Do not issue it.'],
      ['Warning', 'warn', 'The check ran and a person needs to read the result. It may be fine. A warning never blocks.'],
      ['Passed', 'ok', 'The check ran and the result is acceptable.'],
      ['Skipped', 'plain', 'The check did not run because something it needs is not stated, for example the design basis. Stating it runs the check.'],
      ['Not checked', 'plain', 'No result exists yet: the checks have not run for these files, or an error upstream stopped them.'],
      ['Accepted', 'info', 'A warning you accepted with a reason. It stays on the record and is no longer counted as a warning. Errors and failed checks cannot be accepted.'],
      ['Assumed', 'warn', 'A value the app filled in, or a library figure with no datasheet or contractor behind it, that nobody has confirmed.']] },
    { title: 'Whether you can issue', items: [
      ['Blocked', 'bad', 'At least one error. The build cannot run.'],
      ['Do not issue', 'bad', 'No error, but a check failed. A draft can be built; an issue cannot be recorded.'],
      ['Partly checked', 'plain', 'Everything that ran is fine, but some checks did not run. It is never shown as ready.'],
      ['Ready', 'ok', 'The checks ran on the saved files and found no error, no failed check and no skipped check. Warnings may remain and are shown beside it.'],
      ['Draft and issue', null, 'A draft is a workbook you build as often as you like. An issue records a revision, who checked it, and the warnings accepted at that time.']] },
    { title: 'Panels', items: [
      ['Generated panel', null, 'A panel the layout writes from the equipment on Parts. Change it there, or pin a device on the board. The next layout writes it again.'],
      ['Hand-written panel', null, 'A panel you write and edit yourself. The layout leaves it alone, and the board shows it read-only.'],
      ['Mirror', null, 'A panel that copies another panel’s kind, enclosure, devices and port plans, so the second side of a redundant pair stays the same as the first. Change the original and the mirror follows.'],
      ['Pinned', null, 'A device you placed on purpose. It stays where you put it when the network changes.']] },
    { title: 'Parts and the library', items: [
      ['Override', null, 'A value you set in place of the one the engine works out. Checks lists every override. One that weakens a check is a warning until you give it a reason.'],
      ['Pending changes', null, 'Edits to the library that are not applied yet. Projects keep using the version they record until you apply them.'],
      ['Local library version', null, 'A library version made on this PC when you apply pending changes, named like 1.4.0+local.1. It is newer than 1.4.0 and older than 1.4.1. A project records the version it was built with.']] }
  ];

  /* ---------- the dialog ---------- */
  let tab = 'keys';
  const screenKey = () => { const a = App.route().a; return ({ network: 'parts', 'device-preview': 'panels' })[a] || a; };
  const keysBody = (here) => {
    const first = KEYS.find((b) => b.here === here);
    const order = first ? [first, ...KEYS.filter((b) => b !== first)] : KEYS;
    return `${first ? `<p class="lead">The keys of this screen come first. Then the keys that work everywhere, and the other screens’.</p>` : `<p class="lead">The keys that work everywhere come first. A screen with keys of its own lists them below.</p>`}
      ${order.map((b) => `<section class="kw-sec" aria-labelledby="kw-${b.id}"><h3 id="kw-${b.id}">${b === first ? 'On this screen: ' : ''}${esc(b.title)}</h3>${b.note ? `<p class="lead" style="margin-bottom:var(--space-1)">${esc(b.note)}</p>` : ''}<table><tbody>${b.rows.map(([a, t]) => `<tr><td>${a}</td><td>${esc(t)}</td></tr>`).join('')}</tbody></table></section>`).join('')}`;
  };
  const wordsBody = () => `<p class="lead">The words the app uses for a check, for whether you can issue, and for the parts of a substation. Each means one thing wherever it appears.</p>
    ${WORDS.map((g, i) => `<section aria-labelledby="kw-w${i}"><h3 id="kw-w${i}">${esc(g.title)}</h3><dl>${g.items.map(([w, kind, t]) => `<dt>${kind ? badge(kind, w, { bad: 'error', warn: 'warn', ok: 'check', info: 'check', plain: 'info' }[kind]) : esc(w)}</dt><dd>${esc(t)}</dd>`).join('')}</dl></section>`).join('')}`;
  function render(here) {
    const body = `<div class="kw-tabs" role="tablist" aria-label="Keys and words">${[['keys', 'Keys'], ['words', 'Words']].map(([id, t]) => `<button role="tab" id="kw-tab-${id}" aria-selected="${tab === id}" aria-controls="kw-panel" tabindex="${tab === id ? 0 : -1}" data-action="kw-tab" data-v="${id}">${t}</button>`).join('')}</div>
      <div class="kw" id="kw-panel" role="tabpanel" aria-labelledby="kw-tab-${tab}" tabindex="0">${tab === 'keys' ? keysBody(here) : wordsBody()}</div>`;
    return { title: 'Keys and words', body, actions: '<span class="muted">Press <kbd class="kbd">?</kbd> to open or close this window.</span><span class="sp"></span><button class="btn btn--primary" data-action="close">Close</button>' };
  }
  function show(here, focusTab) {
    const d = render(here);
    if (!$('#overlay .dialog')) dialog(d); else { $('#overlay .dialog h2').innerHTML = d.title; $('#overlay .dialog .body').innerHTML = d.body; }
    $('#overlay .dialog').classList.add('dialog--ref');
    $('#overlay .dialog').dataset.here = here || '';
    const t = $(`#kw-tab-${tab}`); if (focusTab && t) t.focus();
  }
  ACTIONS.help = () => { tab = 'keys'; show(screenKey()); const t = $('#kw-tab-keys'); if (t) t.focus(); };
  ACTIONS['kw-tab'] = (el) => { tab = el.dataset.v; show($('#overlay .dialog').dataset.here, true); };
  document.addEventListener('keydown', (e) => {
    const t = e.target.closest && e.target.closest('.kw-tabs [role="tab"]');
    if (t && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { e.preventDefault(); e.stopPropagation(); tab = tab === 'keys' ? 'words' : 'keys'; show($('#overlay .dialog').dataset.here, true); }
    if (e.key === '?' && !e.ctrlKey && !e.altKey && !e.metaKey) {
      const inField = e.target.closest && e.target.closest('input, textarea, select, [contenteditable="true"]');
      if (inField) return;
      e.preventDefault();
      if ($('#overlay .dialog--ref')) { closeDialog(); } else if (!$('#overlay .dialog')) { tab = 'keys'; show(screenKey()); const t2 = $('#kw-tab-keys'); if (t2) t2.focus(); }
    }
  }, true);

  App.protoKeys = (v) => {
    S.libN2 = true;
    if (v === 'board') { go('#/panels'); setTimeout(() => { tab = 'keys'; show('panels', true); }, 80); }
    else if (v === 'words') { go('#/library'); setTimeout(() => { tab = 'words'; show('library', true); }, 80); }
    else { go('#/library'); setTimeout(() => { tab = 'keys'; show('library', true); }, 80); }
  };
})();
