import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { Globe2, Upload } from 'lucide-react';
import { api } from '../../lib/api';
import { QUERY_KEYS } from '../../lib/constants';
import { Button } from '../UI/Button';

type Preview = Awaited<ReturnType<typeof api.receiveWorldBrief>>;

export function WorldImport() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const file = useRef<HTMLInputElement>(null);
  const [selection, setSelection] = useState<{ document: unknown; preview: Preview }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function inspect(input?: File) {
    setSelection(undefined);
    setError('');
    if (!input) return;
    setBusy(true);
    try {
      if (input.size > 200000) throw new Error('Choose a World JSON file up to 200 KB.');
      const document: unknown = JSON.parse(await input.text());
      const preview = await api.receiveWorldBrief(document, true);
      setSelection({ document, preview });
    } catch (e) {
      setError(e instanceof SyntaxError ? 'Choose a valid JSON file.' : e instanceof Error ? e.message : 'Cannot preview brief.');
    } finally {
      setBusy(false);
      if (file.current) file.current.value = '';
    }
  }

  async function receive() {
    if (!selection || busy) return;
    setBusy(true);
    setError('');
    try {
      const result = await api.receiveWorldBrief(selection.document, false);
      if (!result.project_id || result.sha256 !== selection.preview.sha256) throw new Error('Review this brief again.');
      await queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.PROJECTS] });
      navigate(`/projects/${result.project_id}/idea`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Cannot import brief.');
    } finally {
      setBusy(false);
    }
  }

  const preview = selection?.preview;
  return (
    <section className="mb-10 rounded-xl border border-border bg-card p-5" aria-label="VAPAI World">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="flex items-center gap-2 font-semibold"><Globe2 size={18} className="text-amber-400" /> VAPAI World</h2>
          <p className="mt-1 text-sm text-muted-foreground">Review a script brief before creating its project. No generation runs during import.</p>
        </div>
        <input hidden type="file" ref={file} accept=".json,application/json" aria-label="World JSON" disabled={busy} onChange={e => void inspect(e.target.files?.[0])}/>
        <Button variant="outline" size="sm" disabled={busy} onClick={() => file.current?.click()}><Upload size={15} className="mr-2" />{busy ? 'Working…' : 'Choose World brief'}</Button>
      </div>
      {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
      {preview && <div className="mt-5 space-y-3 border-t border-border pt-4 text-sm">
        <p className="font-medium text-amber-400">{preview.scope === 'sandbox' ? 'Rehearsal · Internal only' : 'Canon'} · {preview.template} · {preview.idea.runtime_target}</p>
        <p className="whitespace-pre-line">{preview.idea.initial_idea}</p>
        <p className="break-all text-xs text-muted-foreground">{preview.key}</p>
        <div className="flex gap-2">
          <Button size="sm" disabled={busy} onClick={() => void receive()}>{preview.reused ? 'Open existing project' : 'Import into Idea'}</Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => setSelection(undefined)}>Cancel</Button>
        </div>
      </div>}
    </section>
  );
}
