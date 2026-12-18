import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
const source = readFileSync(new URL('../src/lib/rehearsals.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.ESNext },
}).outputText;
const { selectedPassage, withoutStep } = await import(
  'data:text/javascript;base64,' + Buffer.from(js).toString('base64')
);

test('selecting a repeated line after a surrogate pair preserves CRLF and blank lines', () => {
  const saved = '🚪\r\n\r\nGolpea.\r\n  Golpea.\r\n\r\nSale.';
  const input = saved.replaceAll('\r\n', '\n');
  const { text, start } = selectedPassage(saved, input.indexOf('  '), input.indexOf('Sale.'));
  assert.equal(text, 'Golpea.');
  assert.equal(Array.from(saved).slice(start).join(''), 'Golpea.\r\n\r\nSale.');
});

test('callbacks and consequences stay separate when removing an action', () => {
  const steps = [
    { depende: [], retoma: [] },
    { depende: [1], retoma: [] },
    { depende: [], retoma: [1] },
    { depende: [2], retoma: [] },
    { depende: [3], retoma: [] },
  ];
  assert.deepEqual(withoutStep(steps, 1), { choices: [2, 4], callbacks: [3] });
  assert.deepEqual(withoutStep(steps, 2), { choices: [4], callbacks: [] });
});
