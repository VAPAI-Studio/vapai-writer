// A textarea uses normalized newlines and UTF-16 offsets. Python slices the saved
// string by Unicode code points. Keep boundary whitespace in the original page.
export function selectedPassage(page: string, from: number, to: number) {
  const units = page.match(/\r\n|[\s\S]/g) || [];
  const raw = units.slice(from, to).join('');
  const prefix = units.slice(0, from).join('') + raw.slice(0, raw.length - raw.trimStart().length);
  return { text: raw.trim(), start: Array.from(prefix).length };
}

// A missing cause can affect a later choice. A lost callback only loses its setup.
export function withoutStep(steps: { depende: number[]; retoma: number[] }[], skip: number) {
  const affected = new Set<number>([skip]);
  const choices: number[] = [],
    callbacks: number[] = [];
  steps.forEach((step, i) => {
    if (i + 1 <= skip) return;
    if (step.depende.some((ref) => affected.has(ref))) {
      affected.add(i + 1);
      choices.push(i + 1);
    }
    if (step.retoma.includes(skip)) callbacks.push(i + 1);
  });
  return { choices, callbacks };
}
