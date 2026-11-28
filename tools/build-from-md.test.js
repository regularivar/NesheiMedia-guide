// node --test tools/  — friendly markdown blocks expand to the same HTML as the hand-written source.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { build } = require('./build-from-md.js');

const CHAPTERS = ['rutiner', 'workflows', 'edittips', 'editassets', 'grade', 'ai', 'prosjekter', 'gear'];
const SHELL = CHAPTERS.map((id) => `<div id="${id}" class="page"><div class="accordion"></div></div>`).join('\n');

// Builds one section (chapter 01) and returns the HTML inside it.
function section(body) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bibel-'));
  ['01', '02', '03', '04', '05', '06', '07', '08'].forEach((n) =>
    fs.writeFileSync(path.join(dir, `${n}-x.md`), n === '01' ? `# K\n\n## 1.1 T\n\n${body}\n` : `# K\n\n## ${+n}.1 T\n\nx\n`));
  const html = build(SHELL, dir, dir);
  fs.rmSync(dir, { recursive: true });
  const m = /<div class="acc-content">\n([\s\S]*?)\n<\/div><\/div>/.exec(html);
  return m[1];
}

const same = (friendly, handWritten) => assert.equal(section(friendly), section(handWritten));

test('regler: ok/info/advarsel, ikon, grå tekst på linja under', () => {
  same('- ok 📸 **Etter innspilling**\n  Last inn kortet.\n- advarsel ⚠ Ikke slett',
    '<div class="rules">\n\n<div class="rule ok">\n\n<div class="icon">📸</div>\n\n' +
    '<div>**Etter innspilling**<br><span style="color:var(--text3)">Last inn kortet.</span></div>\n\n</div>\n\n' +
    '<div class="rule warn">\n\n<div class="icon">⚠</div>\n\n<div>Ikke slett</div>\n\n</div>\n\n</div>');
  assert.match(section('- info A) **a**\n- info B) **b**'), /class="rules abc"/);
  assert.throws(() => section('- ok 📸 a\n- feil 📸 b'), /ok, info eller advarsel/);
});

test('vanlige lister er uendret', () => {
  assert.equal(section('- en\n- to'), '<ul><li>en</li><li>to</li></ul>');
});

test('farger, steg, lydkort, kommer', () => {
  same('> [!farger]\n> - #3b82f6 **Blå** – 25 fps',
    '<div class="color-grid">\n\n<div class="color-item">\n\n<div class="color-swatch" style="background:#3b82f6"></div>\n\n' +
    '<div class="color-label">**Blå** – 25 fps</div>\n\n</div>\n\n</div>');
  same('> [!steg]\n> Node 1 – **Eksponering**\n> Lift og gain.\n>\n> Node 2 – LUT',
    '<div class="steps">\n\n<div class="step">\n\n<div class="step-num">Node 1</div>\n\n' +
    '<div class="step-content">**Eksponering**<br><span style="color:var(--text3)">Lift og gain.</span></div>\n\n</div>\n\n' +
    '<div class="step">\n\n<div class="step-num">Node 2</div>\n\n<div class="step-content">LUT</div>\n\n</div>\n\n</div>');
  const lyd = section('> [!lydkort]\n> **🧹 Steg 1**\n> Styrke :: 20\n> Ikke 100% :: !Robot');
  assert.match(lyd, /<h4>🧹 Steg 1<\/h4>/);
  assert.match(lyd, /<span class="param-name">Styrke<\/span><span class="param-val">20<\/span>/);
  assert.match(lyd, /style="color:#f87171[^"]*">Robot<\/span>/);
  // removing a line just removes that row
  assert.doesNotMatch(section('> [!lydkort]\n> **🧹 Steg 1**\n> Ikke 100% :: !Robot'), /Styrke/);
  assert.match(section('> [!kommer] ⌨️'), /\/\/ INNHOLD KOMMER<\/div>/);
  assert.match(section('> [!kommer] ⌨️ fila kommer'), /\/\/ INNHOLD KOMMER – fila kommer<\/div>/);
});

test('notion og lenker, med tydelige feilmeldinger', () => {
  assert.match(section('> [!notion] 💡 IDEER\n> Beskrivelse\n> https://a.site/x\n> https://notion.so/x'), /href="https:\/\/notion\.so\/x"/);
  assert.throws(() => section('> [!notion] 💡 IDEER\n> Bare én linje'), /tre linjer/);
  assert.match(section('> [!lenker]\n> 🎞️ [Film Grab](https://f.com/) – Frames'), /href="https:\/\/f\.com\/"[\s\S]*Film Grab[\s\S]*Frames/);
  assert.throws(() => section('> [!lenker]\n> Film Grab uten lenke'), /lenke-linja/);
  assert.throws(() => section('> [!farger]\n> - blå Blå'), /farge-linja/);
  assert.throws(() => section('> [!steg]\n> Uten tankestrek'), /Navn – tittel/);
});

test('feilmeldinger for bokser er på norsk og forklarer', () => {
  assert.throws(() => section('> [!lydkort]\n> **A**\n> X :: 1\nløs linje\n> Y :: 2'), /står løsrevet fra boksen.*Mangler det «>»/);
  assert.throws(() => section('> [!lydkrot]\n> x'), /ukjent boks «\[!lydkrot\]»/);
});
