const $ = id => document.getElementById(id);
const model = $('model'), rev = $('rev'), q = $('query'), compare = $('compare');
const out = $('results');
let scopes, sequence = 0;

function add(parent, tag, text, cls) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (cls) el.className = cls;
  parent.append(el);
  return el;
}

function page(parent, url, label) {
  const link = add(parent, 'a');
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener';
  const img = add(link, 'img');
  img.alt = label;
  img.src = url;
}

function render(data) {
  out.replaceChildren();
  add(out, 'div', data.trace.join('   /   '), 'trace');
  if (data.choices) {
    const box = add(out, 'article');
    add(box, 'h2', data.choices.length ? 'Choose a component' : 'No match in this revision');
    for (const item of data.choices) {
      const btn = add(box, 'button', item.name + ' · ' + item.number, 'choice');
      btn.onclick = () => { q.value = item.number; run(); };
    }
    if (!data.choices.length) add(box, 'p', 'Check the model and identifier, or crop the image around one label.');
    return;
  }
  const p = data.part;
  const grid = add(out, 'div', '', 'grid');
  const box = add(grid, 'article');
  add(box, 'small', data.model + ' / REV ' + data.revision + ' · ' + data.status);
  add(box, 'h2', p.name);
  add(box, 'p', data.answer);
  const dl = add(box, 'dl');
  for (const key of ['number','system','drawing','callout']) {
    const group = add(dl, 'div');
    add(group, 'dt', key === 'number' ? 'Part number' : key);
    add(group, 'dd', p[key]);
  }
  const fig = add(grid, 'article');
  add(fig, 'small', 'Drawing / ' + p.drawing);
  if (data.preview) page(fig, data.preview, p.name + ' drawing');
  else add(fig, 'p', 'No unique drawing with matching identifiers.');
  if (data.comparison) {
    const c = data.comparison;
    const diff = add(out, 'article');
    add(diff, 'h3', 'Compared with revision ' + c.revision);
    add(diff, 'small', c.row || 'No corresponding row');
    if (c.row && !Object.keys(c.changes).length) add(diff, 'p', 'No changes in the compared fields.');
    for (const [field, value] of Object.entries(c.changes))
      add(diff, 'p', field + ' · ' + value + ' → ' + p[field]);
  }
  const header = add(out, 'div', '', 'head');
  add(header, 'h3', 'Source evidence');
  add(header, 'button', 'Export JSON').onclick = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)], {type:'application/json'}));
    a.download = 'evidence.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  };
  const row = add(out, 'details');
  add(row, 'summary', '[1] ' + p.row);
  add(row, 'p', [p.key,p.name,p.aliases,p.system,p.number,p.drawing,p.callout].join(' · '));
  p.sources.forEach((s,i) => {
    const d = add(out, 'details');
    add(d, 'summary', '[' + (i+2) + '] ' + s.file + ' · p. ' + s.page + (s.ocr ? ' · OCR' : ''));
    add(d, 'p', s.text);
    page(d, s.url, s.file + ' page ' + s.page);
  });
}

async function run(image) {
  const current = ++sequence;
  const params = new URLSearchParams({model:model.value, rev:rev.value, compare:compare.value});
  if (!image && !q.value.trim()) { out.textContent = "Enter a name or identifier."; return; }
  if (!image) params.set('q', q.value);
  out.textContent = image ? 'Reading image…' : 'Searching…';
  try {
    const response = await fetch('/lookup?' + params, {method:'POST', body:image});
    const data = await response.json();
    if (current !== sequence) return;
    if (!response.ok) throw new Error(data.detail);
    if (image) q.value = data.part?.number || '';
    render(data);
  } catch (err) {
    if (current === sequence) out.textContent = err.message;
  }
}

function revisions() {
  const rows = scopes.filter(s => s.model === model.value);
  rev.replaceChildren(...rows.map(s => new Option(s.rev, s.rev)));
  rev.selectedIndex = rows.length - 1;
  comparison();
}

function comparison() {
  const others = scopes.filter(s => s.model === model.value && s.rev !== rev.value);
  compare.replaceChildren(new Option('Off',''), ...others.map(s => new Option(s.rev,s.rev)));
  run();
}

document.querySelector('form').onsubmit = e => { e.preventDefault(); run(); };
$('upload').onclick = () => $('file').click();
$('file').onchange = e => {
  const image = e.target.files[0];
  if (image) run(image);
  e.target.value = '';
};
model.onchange = revisions;
rev.onchange = comparison;
compare.onchange = () => run();
fetch('/scopes').then(r => r.json()).then(data => {
  scopes = data.scopes;
  $('count').textContent = scopes.reduce((n,s) => n+s.count,0) + ' catalogue rows · Local index';
  $('warning').textContent = (data.demo ? 'Synthetic Boeing 787 examples. ' : 'Local research archive. ') +
    'Never use for maintenance or parts selection.';
  model.replaceChildren(...[...new Set(scopes.map(s => s.model))].map(m => new Option(m,m)));
  if (!data.demo) { q.value = ''; q.placeholder = 'Search catalogue'; }
  revisions();
}).catch(err => { out.textContent = err.message; });
