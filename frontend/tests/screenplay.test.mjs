import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
const src = readFileSync(new URL('../src/lib/screenplay.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(src, {
  compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.ESNext },
}).outputText;
const { buildDocument, splitByHeadings, splitToScreenplays, canonicalLines } = await import(
  'data:text/javascript;base64,' + Buffer.from(js).toString('base64')
);
const text = 'INT. BAR - DÍA\n\nAna entra.\n\nEXT. CALLE - DÍA\n\nSale Leo.';
const original = splitByHeadings(text).map((s, i) => ({ ...s, scene_id: String(i) }));
test('editing a continuous scene preserves linked beats without printing new headings', () => {
  const linked = [
    { title: 'Entrada', content: 'INT. BAR - DÍA\n\nAna entra.', source_id: 'a', episode_index: 0 },
    { title: 'Decisión', content: 'Ana deja las llaves.', source_id: 'b', episode_index: 1, continues_previous: true },
    { title: 'Salida', content: 'Leo sale.', source_id: 'c', episode_index: 2, continues_previous: true },
  ];
  const edit = buildDocument(linked).replace('deja', 'guarda');
  const result = splitToScreenplays(edit, linked);
  assert.deepEqual(result.map((s) => s.source_id), ['a', 'b', 'c']);
  assert.equal(buildDocument(result), edit);
  assert.deepEqual(splitToScreenplays(edit, result), result);
  const split = edit.replace('Leo sale.', 'EXT. BAR - NOCHE\n\nLeo sale.');
  assert.equal(buildDocument(splitToScreenplays(split, linked)), split);
});
test('rename keeps both scenes and identity', () => {
  const edit = text.replace('BAR', 'CAFÉ');
  const saved = splitToScreenplays(edit, original);
  assert.equal(buildDocument(saved), edit);
  assert.equal(saved[0].scene_id, '0');
  assert.deepEqual(
    splitToScreenplays(buildDocument([...original].reverse()), original).map((s) => s.scene_id),
    ['1', '0'],
  );
});
test('no text lost on headings, repeated scenes, preamble, joins and splits', () => {
  for (const s of [
    'FADE IN:\n' + text,
    text + '\n' + text,
    'E/I. AUTO - DÍA\nAna\nINT./EXT. BAR\nLeo',
    'Hola',
    text.replace('EXT. CALLE - DÍA', ''),
    '',
  ]) {
    assert.equal(canonicalLines(buildDocument(splitToScreenplays(s, original))), canonicalLines(s));
  }
  assert.equal(buildDocument([{ title: 'Cena', content: text }]), text);
});
