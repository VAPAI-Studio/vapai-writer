export interface Screenplay {
  episode_index: number;
  title: string;
  content: string;
  scene_id?: string;
  source_id?: string;
  continues_previous?: boolean;
  error?: string;
}

// Same grammar and examples as app/utils/screenplay_split.py. Editorial names
// belong on the scene rail only. Imported headings live in title, generated
// headings may already be in the body.
const heading = /^\s*(?:INT\.?\/?EXT|EXT\.?\/?INT|INT|EXT|I\/E|E\/I)(?:\.|\s)/i;
const trimLines = (s: string) => s.replace(/^\n+|\n+$/g, '');
export function renderScene(sp: Screenplay): string {
  const body = trimLines(sp.content);
  const title = sp.title?.trim() || '';
  if (!heading.test(title) || body.split('\n')[0].trim() === title) return body;
  return [title, body].filter(Boolean).join('\n\n');
}

export const buildDocument = (scenes: Screenplay[]) => scenes.map(renderScene).join('\n\n');

export function splitByHeadings(text: string): Screenplay[] {
  const result: Screenplay[] = [];
  let title = '';
  let lines: string[] = [];
  function flush() {
    const content = trimLines(lines.join('\n'));
    if (title || content.trim())
      result.push({ episode_index: result.length, title: title || 'Untitled', content });
    lines = [];
  }
  for (const line of text.replace(/\r\n?/g, '\n').split('\n')) {
    if (heading.test(line)) {
      flush();
      title = line.trim();
    } else lines.push(line);
  }
  flush();
  return result;
}

export const canonicalLines = (s: string) =>
  s
    .split(/\r?\n/)
    .map((x) => x.trim())
    .filter(Boolean)
    .join('\n');

// Older outlines can have several linked beats under one printed slugline.
// Recover invisible boundaries only when an adjacent paragraph still anchors
// each one. Otherwise fall through to the normal split and join warning.
function restoreContinuations(next: Screenplay[], originals: Screenplay[]) {
  if (!originals.some((s) => s.continues_previous)) return;
  const groups: Screenplay[][] = [];
  for (const s of originals) {
    if (s.continues_previous && groups.length) groups[groups.length - 1].push(s);
    else groups.push([s]);
  }
  if (groups.length !== next.length) return;
  const restored: Screenplay[] = [];
  for (const [i, group] of groups.entries()) {
    const text = renderScene(next[i]);
    if (text.split('\n')[0] !== renderScene(group[0]).split('\n')[0]) return;
    let start = 0;
    for (const [j, orig] of group.entries()) {
      let end = text.length;
      if (j + 1 < group.length) {
        const left = renderScene(orig).split('\n\n').pop()!;
        const right = renderScene(group[j + 1]).split('\n\n')[0];
        const candidates = new Set<number>();
        for (const [marker, shift] of [[left + '\n\n', left.length], ['\n\n' + right, 0]] as const) {
          const hit = text.indexOf(marker, start);
          if (hit >= 0 && hit === text.lastIndexOf(marker)) candidates.add(hit + shift);
        }
        if (candidates.size !== 1) return;
        end = [...candidates][0];
      }
      const body = text.slice(start, end);
      if (!body.trim()) return;
      const content = heading.test(orig.title) ? trimLines(body.slice(orig.title.length)) : body;
      restored.push({ ...orig, content, episode_index: restored.length });
      start = end + 2;
    }
  }
  if (canonicalLines(buildDocument(restored)) === canonicalLines(buildDocument(next))) return restored;
}

export function splitToScreenplays(text: string, originals: Screenplay[]): Screenplay[] {
  const next = splitByHeadings(text);
  const restored = restoreContinuations(next, originals);
  if (restored) return restored;
  const free = new Set(originals);
  const paired = new Map<Screenplay, Screenplay>();
  // Reserve unchanged scenes before matching renamed ones. Never slice text
  // at a substring (a location may occur inside dialogue or several times).
  for (const key of [
    (s: Screenplay) => canonicalLines(renderScene(s)),
    (s: Screenplay) => s.content.trim(),
    (s: Screenplay) => s.title,
  ]) {
    for (const scene of next) {
      if (paired.has(scene) || !key(scene)) continue;
      const prev = [...free].find((o) => key(splitByHeadings(renderScene(o))[0] || o) === key(scene));
      if (prev) {
        paired.set(scene, prev);
        free.delete(prev);
      }
    }
  }
  return next.map((scene) => {
    const orig = paired.get(scene);
    if (!orig) return scene;
    const editorial = orig.title && orig.title !== 'Untitled' && !heading.test(orig.title);
    return {
      ...scene,
      scene_id: orig.scene_id,
      source_id: orig.source_id,
      ...(editorial ? { title: orig.title, content: renderScene(scene) } : {}),
    };
  });
}
