/* Keys and words (plan M169; decision D7 and the rest of N16): one dialog behind the top bar's button and the ? key.
   docs/ui/screens.md "Keys and words"; components.md "Keys and words dialog". The dialog formats and owns no key but
   its own: each screen registers the keys it handles with App.registerKeys, in the change that adds the handler, so
   the list never promises a key that does nothing. */
(function () {
  const { $, esc, ACTIONS, dialog, closeDialog, badge, route } = App;

  /* ---------- the registry: a block per screen, known by its id ---------- */
  const BLOCKS = [];
  /* { id, title, route, note, rows }: `route` is the route name, or names, on which the block comes first; a row is
     { keys, join, does }, with join 'or' for keys that do the same. Registering an id again replaces its block. */
  App.registerKeys = (block) => {
    const at = BLOCKS.findIndex((b) => b.id === block.id);
    if (at < 0) BLOCKS.push(block); else BLOCKS[at] = block;
  };
  /* The shell's own: every key here has its handler in ui.js or index.html. */
  App.registerKeys({ id: 'everywhere', title: 'Everywhere', rows: [
    { keys: ['Tab', 'Shift+Tab'], does: 'Move through the controls. The first stop on a page is “Skip to content”, which jumps past the navigation.' },
    { keys: ['F6', 'Shift+F6'], join: 'or', does: 'Move between the navigation, the page and the status bar.' },
    { keys: ['Ctrl+O'], does: 'Open a project.' },
    { keys: ['Ctrl+S'], does: 'Save the changes on a form page: Project, Settings, Parts, Loose material, a device.' },
    { keys: ['?'], does: 'Open or close this window. It does nothing while you are typing in a field.' },
    { keys: ['Esc'], does: 'Close the open dialog, menu or picker. Cancel a drag, or an edit in a field.' }] });
  App.registerKeys({ id: 'dialogs', title: 'Dialogs', rows: [
    { keys: ['Enter'], does: 'In a text field, presses the dialog’s main button. A delete dialog has none, so Enter never deletes.' },
    { keys: ['Esc'], does: 'Cancel. Typed text is not kept.' },
    { keys: ['Tab'], does: 'Stays inside the dialog. When it closes, the focus returns to where you were.' }] });
  App.registerKeys({ id: 'lists', title: 'Tabs and tables', rows: [
    { keys: ['←', '→'], join: 'or', does: 'Switch tab. The tab opens as you move.' },
    { keys: ['Enter', 'Space'], join: 'or', does: 'Open or select the focused row.' }] });

  /* ---------- the words docs/ui/states.md fixes, and the few more an engineer asks about ---------- */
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
  const WORD_ICON = { bad: 'error', warn: 'warn', ok: 'check', info: 'check', plain: 'info' };  // the badges of states.md section 2

  /* ---------- the dialog ---------- */
  let tab = 'keys', here = '';
  const kbd = (x) => `<kbd class="kbd">${esc(x)}</kbd>`;
  const keysOf = (r) => r.keys.map(kbd).join(r.join === 'or' ? '<span class="or">or</span>' : '');
  const onRoute = (b, at) => [].concat(b.route || []).includes(at);
  function keysBody() {
    const first = BLOCKS.find((b) => onRoute(b, here));
    const order = first ? [first, ...BLOCKS.filter((b) => b !== first)] : BLOCKS;
    return `<p class="kw-lead">${first ? 'The keys of this screen come first. Then the keys that work everywhere, and the other screens’.' : 'The keys that work everywhere come first. A screen with keys of its own lists them below.'}</p>
      ${order.map((b) => `<section aria-labelledby="kw-${esc(b.id)}"><h3 id="kw-${esc(b.id)}">${b === first ? 'On this screen: ' : ''}${esc(b.title)}</h3>${b.note ? `<p class="kw-note">${esc(b.note)}</p>` : ''}<table><tbody>${b.rows.map((r) => `<tr><td>${keysOf(r)}</td><td>${esc(r.does)}</td></tr>`).join('')}</tbody></table></section>`).join('')}`;
  }
  const wordsBody = () => `<p class="kw-lead">The words the app uses for a check, for whether you can issue, and for the parts of a substation. Each means one thing wherever it appears.</p>
    ${WORDS.map((g, i) => `<section aria-labelledby="kw-w${i}"><h3 id="kw-w${i}">${esc(g.title)}</h3><dl>${g.items.map(([w, kind, says]) => `<dt>${kind ? badge(kind, w, WORD_ICON[kind]) : esc(w)}</dt><dd>${esc(says)}</dd>`).join('')}</dl></section>`).join('')}`;
  const body = () => `<div class="tabs" role="tablist" aria-label="Keys and words">${[['keys', 'Keys'], ['words', 'Words']].map(([id, text]) => `<button role="tab" id="kw-tab-${id}" aria-selected="${tab === id}" aria-controls="kw-panel" tabindex="${tab === id ? 0 : -1}" data-action="kw-tab" data-v="${id}">${text}</button>`).join('')}</div>
    <div class="kw" id="kw-panel" role="tabpanel" aria-labelledby="kw-tab-${tab}" tabindex="0">${tab === 'keys' ? keysBody() : wordsBody()}</div>`;
  const isOpen = () => $('#overlay').innerHTML.includes('id="kw-panel"');
  const focusTab = () => { const t = document.getElementById(`kw-tab-${tab}`); t && t.focus(); };
  function show() {
    if (isOpen()) closeDialog();  // a tab change: the focus goes back to where it was, so dialog() remembers that again
    dialog({ title: 'Keys and words', cls: 'dialog--ref', body: body(),
      actions: '<span class="muted">Press <kbd class="kbd">?</kbd> to open or close this window.</span><span class="sp"></span><button class="btn btn--primary" data-action="close">Close</button>' });
    focusTab();
  }
  ACTIONS.help = () => { tab = 'keys'; here = route().a; show(); };
  ACTIONS['kw-tab'] = (el) => { tab = el.dataset.v; show(); };
  document.addEventListener('keydown', (e) => {
    if (e.key !== '?' || e.ctrlKey || e.altKey || e.metaKey) return;
    if (e.target && e.target.closest && e.target.closest('input, textarea, select, [contenteditable="true"]')) return;  // a "?" must be typeable
    if (isOpen()) { e.preventDefault(); closeDialog(); return; }
    if ($('#overlay').innerHTML) return;  // another dialog is open
    e.preventDefault(); ACTIONS.help();
  });
})();
