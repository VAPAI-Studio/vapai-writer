import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../lib/api';

type Source = { name: string; source: string; location?: string };
type Vote = { choice: string; note: string; signals: string[]; external?: boolean };
type Finding = { aspect: string; quote: string; note: string };
type Round = {
  id: string;
  brief: string;
  time: string;
  status: string;
  texts?: string[];
  fingerprint?: string;
  vote?: Vote;
  redrafts?: number;
  collisions?: string[][];
  key?: { route?: string; model?: string; references?: Source[] }[];
  reviews?: { model: string; vote: string; reason: string; issues?: Record<string, Finding[]> }[];
};
type Dashboard = {
  rounds: Round[];
  active?: { round_id: string; letter: string; text: string; draft_model?: string; development_note?: string };
  idea: string;
  memory: boolean;
  books: string;
  models: string[];
  signals: Record<string, string>;
  profile: Record<string, number>;
};
type ImportFile = Vote & { schema_id: string; texts: string[]; brief: string; fingerprint: string };
const letters = 'ABCDE';
const button = 'rounded-md border border-border px-3 py-2 hover:bg-muted disabled:opacity-50';
const primary = 'rounded-md bg-amber-400 px-4 py-2 font-semibold text-black disabled:opacity-50';
const input = 'w-full rounded-md border border-border bg-background px-3 py-2 text-sm';

export function Treatments({ projectId }: { projectId: string }) {
  const client = useQueryClient();
  const queryKey = ['treatments', projectId];
  const call = <T,>(suffix = '', body?: unknown) =>
    api.editorial<T>(projectId, '/treatments' + suffix, body);
  const query = useQuery({
    queryKey,
    queryFn: () => call<Dashboard>(),
    refetchInterval: (q) => (q.state.data?.rounds.some((r) => r.status === 'running') ? 3000 : false),
  });
  const [idea, setIdea] = useState<string>();
  const [multiple, setMultiple] = useState(true);
  const [books, setBooks] = useState(true);
  const [selected, setSelected] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [file, setFile] = useState<ImportFile>();
  const [rememberImport, setRememberImport] = useState(false);
  const [status, setStatus] = useState('');
  const data = query.data;
  if (!data) return <p>{query.error?.message || 'Cargando las lecturas…'}</p>;
  const round = data.rounds.find((r) => r.id === selected) || data.rounds[0];
  const pending = data.rounds.some((r) => r.status === 'running');
  const brief = idea ?? data.idea;
  async function send(path: string, payload: unknown, message: string) {
    setBusy(true);
    setError('');
    setStatus('');
    try {
      const result = await call<{ id?: string; remembered?: boolean }>(path, payload);
      if (result.id) setSelected(result.id);
      if (path === '/import') setFile(undefined);
      await client.invalidateQueries({ queryKey });
      setStatus(message + (result.remembered ? ' Preferencias guardadas.' : ''));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function readFile(f?: File) {
    setFile(undefined);
    setError('');
    setRememberImport(false);
    if (!f) return;
    try {
      if (f.size > 100000) throw new Error();
      const value = JSON.parse(await f.text());
      if (
        value.schema_id !== 'writer-tratamientos-1' ||
        typeof value.brief !== 'string' ||
        !Array.isArray(value.texts) ||
        value.texts.length !== 5 ||
        value.texts.some((s: unknown) => typeof s !== 'string') ||
        typeof value.choice !== 'string' ||
        !Array.isArray(value.signals) ||
        value.signals.some((s: unknown) => typeof s !== 'string')
      )
        throw new Error();
      setFile(value);
    } catch {
      setError('Elegí el JSON de una lectura de cinco tratamientos.');
    }
  }
  return (
    <div className="space-y-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-medium">Cinco tratamientos a ciegas</h3>
        <span className="text-xs text-muted-foreground">{data.models.join(' · ')}</span>
      </div>
      <p className="text-muted-foreground">
        Una misma premisa, cinco caminos de unas 200 palabras. Votá antes de ver los métodos y las
        lecturas de los modelos.
      </p>
      {data.active && (
        <div className="rounded-md border border-emerald-700/50 p-3">
          <details>
            <summary className="cursor-pointer">
              Tratamiento {data.active.letter} elegido para las próximas generaciones
            </summary>
            <p className="mt-2 text-xs">
              Modelo para escribir escenas · {data.active.draft_model || data.models[0]}
            </p>
            <p className="my-3 whitespace-pre-line leading-6">{data.active.text}</p>
            {data.active.development_note && (
              <p className="mb-3 whitespace-pre-line"><strong>Ajustes del autor</strong>{' '}· {data.active.development_note}</p>
            )}
          </details>
          <button
            disabled={busy}
            className="mt-2 underline"
            onClick={() =>
              send('/select', {}, 'Se desvinculó el tratamiento. Las páginas se conservan.')
            }
          >
            Desvincular
          </button>
        </div>
      )}
      <details open={!round} className="rounded-md border border-border p-3">
        <summary className="cursor-pointer font-semibold">Nueva ronda</summary>
        <textarea
          aria-label="Premisa"
          rows={5}
          maxLength={6000}
          className={input + ' mt-3'}
          value={brief}
          onChange={(e) => setIdea(e.target.value)}
          placeholder="Premisa, tono, duración y qué querés conservar"
        />
        <div className="my-3 flex flex-wrap gap-5 text-xs">
          <label>
            <input
              type="checkbox"
              disabled={data.books === 'off'}
              checked={books && data.books !== 'off'}
              onChange={(e) => setBooks(e.target.checked)}
            />{' '}
            Consultar libros según el problema
          </label>
          <label>
            <input
              type="checkbox"
              disabled={data.models.length < 2}
              checked={multiple && data.models.length > 1}
              onChange={(e) => setMultiple(e.target.checked)}
            />{' '}
            Comparar dos modelos
          </label>
        </div>
        <button
          className={primary}
          disabled={busy || pending || brief.trim().length < 8}
          onClick={() =>
            send('', { idea: brief, multiple, books }, 'Ronda iniciada. Podés seguir trabajando.')
          }
        >
          Generar cinco propuestas
        </button>
        <p className="mt-2 text-xs text-muted-foreground">
          Usa saldo de la API. Incluye el encargo guardado y una lectura por modelo. Si las propuestas
          se parecen, hay saltos en la acción o varía mucho la extensión, puede haber reescrituras y nuevas lecturas.
        </p>
      </details>
      <details>
        <summary className="cursor-pointer">Importar voto del lector local</summary>
        <input
          className="my-3 block max-w-full"
          type="file"
          accept=".json"
          onChange={(e) => readFile(e.target.files?.[0])}
        />
        {file && (
          <div className="space-y-2">
            <p>
              {file.brief.slice(0, 150)} · Voto {file.choice}
            </p>
            <p>{file.signals.join(' · ')}</p>
            {data.memory && file.signals.length > 0 && (
              <label className="block">
                <input
                  type="checkbox"
                  checked={rememberImport}
                  onChange={(e) => setRememberImport(e.target.checked)}
                />{' '}
                Recordar estos criterios en mis proyectos
              </label>
            )}
            <button
              className={button}
              disabled={busy}
              onClick={() =>
                send(
                  '/import',
                  { ...file, remember: rememberImport },
                  'Lectura incorporada sin atribuciones externas.',
                )
              }
            >
              Importar esta lectura
            </button>
          </div>
        )}
      </details>
      <details>
        <summary className="cursor-pointer">
          Mis preferencias {data.memory ? '' : '· Desactivadas en Encargo'}
        </summary>
        <p className="mt-2 text-xs text-muted-foreground">
          Solo cuentan los criterios que decidiste recordar en tus últimas 40 lecturas guardadas. Las
          notas libres quedan en su proyecto.
        </p>
        {Object.keys(data.profile).length ? (
          <>
            <ul className="my-2">
              {Object.entries(data.profile).map(([s, n]) => (
                <li key={s}>
                  {data.signals[s]} · {n}
                </li>
              ))}
            </ul>
            <button
              className={button}
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm(
                    '¿Olvidar todas las preferencias de tratamientos de tu cuenta? Los votos quedan en sus proyectos.',
                  )
                )
                  send('/forget', {}, 'Preferencias eliminadas.');
              }}
            >
              Olvidar preferencias
            </button>
          </>
        ) : (
          <p>Todavía no hay criterios guardados.</p>
        )}
      </details>
      {error && (
        <p role="alert" className="text-red-300">
          {error}
        </p>
      )}
      {status && (
        <p role="status" className="text-emerald-300">
          {status}
        </p>
      )}
      {round && (
        <div className="border-t border-border pt-3">
          <select
            aria-label="Ronda"
            className={input}
            value={round.id}
            onChange={(e) => {
              setSelected(e.target.value);
              setStatus('');
            }}
          >
            {data.rounds.map((r) => (
              <option key={r.id} value={r.id}>
                {new Date(r.time).toLocaleString()} · {r.brief.slice(0, 55)} {r.vote ? '· Votada' : ''}
              </option>
            ))}
          </select>
          {round.status === 'running' && (
            <p className="mt-3" role="status">
              Escribiendo y comparando las cinco propuestas…
            </p>
          )}
          {round.status === 'budget' && <p>Se alcanzó el presupuesto de Writer.</p>}
          {round.status === 'failed' && (
            <p role="alert">
              La ronda quedó incompleta. Revisá el acceso a los modelos o probá otra ronda. Los guiones
              se conservan.
            </p>
          )}
          {round.texts && (
            <Ballot
              key={round.id + (round.vote ? '-revealed' : '-blind')}
              round={round}
              data={data}
              send={send}
              busy={busy}
            />
          )}
        </div>
      )}
    </div>
  );
}

function Ballot({
  round,
  data,
  send,
  busy,
}: {
  round: Round;
  data: Dashboard;
  busy: boolean;
  send: (path: string, body: unknown, message: string) => Promise<void>;
}) {
  const [index, setIndex] = useState(() => Math.max(0, letters.indexOf(round.vote?.choice || '')));
  const [choice, setChoice] = useState('');
  const [note, setNote] = useState('');
  const [labels, setLabels] = useState<string[]>([]);
  const [remember, setRemember] = useState(false);
  const active = data.active?.round_id === round.id ? data.active : undefined;
  const [model, setModel] = useState(
    active?.draft_model && data.models.includes(active.draft_model) ? active.draft_model : data.models[0],
  );
  const [notes, setNotes] = useState<Record<string, string>>(() =>
    active ? { [active.letter]: active.development_note || '' } : {},
  );
  const item = round.key?.[index];
  const letter = letters[index];
  const vote = round.vote;
  return (
    <div className="mt-4 space-y-3">
      <details>
        <summary className="cursor-pointer">Consigna</summary>
        <p className="my-2 whitespace-pre-line">{round.brief}</p>
      </details>
      <div className="flex gap-2">
        {[...letters].map((l, i) => (
          <button
            className={index === i ? primary : button}
            key={l}
            aria-pressed={index === i}
            onClick={() => setIndex(i)}
          >
            {l}
          </button>
        ))}
      </div>
      <p className="max-w-prose whitespace-pre-line text-base leading-7">{round.texts?.[index]}</p>
      {!vote ? (
        <div className="space-y-3 border-t border-border pt-3">
          <p className="font-semibold">¿Cuál filmarías?</p>
          <div className="flex flex-wrap gap-2">
            {[...letters, 'ninguna', 'empate'].map((c) => (
              <button
                key={c}
                className={choice === c ? primary : button}
                aria-pressed={choice === c}
                onClick={() => setChoice(c)}
              >
                {c}
              </button>
            ))}
          </div>
          {!!choice && choice.length === 1 && (
            <fieldset className="grid gap-2 sm:grid-cols-2">
              <legend className="mb-2">¿Qué te convenció? · Opcional</legend>
              {Object.entries(data.signals).map(([s, label]) => (
                <label key={s}>
                  <input
                    type="checkbox"
                    checked={labels.includes(s)}
                    onChange={(e) =>
                      setLabels(e.target.checked ? [...labels, s] : labels.filter((x) => x !== s))
                    }
                  />{' '}
                  {label}
                </label>
              ))}
            </fieldset>
          )}
          <textarea
            className={input}
            rows={2}
            maxLength={1000}
            aria-label="Notas del voto"
            placeholder="Nota privada de esta lectura"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          {data.memory && labels.length > 0 && choice.length === 1 && (
            <label className="block">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
              />{' '}
              Recordar estos criterios en mis proyectos
            </label>
          )}
          <button
            disabled={busy || !choice}
            className={primary}
            onClick={() =>
              send(
                '/' + round.id + '/vote',
                {
                  choice,
                  note,
                  signals: choice.length === 1 ? labels : [],
                  remember,
                  fingerprint: round.fingerprint,
                },
                'Voto registrado.',
              )
            }
          >
            Confirmar voto y revelar
          </button>
        </div>
      ) : (
        <div className="space-y-3 border-t border-border pt-3">
          <p>
            Tu voto · <strong>{vote.choice}</strong> {vote.note}
          </p>
          {vote.signals.map((s) => (
            <span key={s} className="mr-3 text-xs text-amber-300">
              {data.signals[s]}
            </span>
          ))}
          {item?.model && (
            <div>
              <strong>
                {letter} · {item.route} · {item.model}
              </strong>
              <p className="text-xs text-muted-foreground">
                {item.references?.length
                  ? 'Fichas enviadas · ' +
                    item.references.map((r) => r.name + ' (' + r.source + ')').join(' · ')
                  : 'Sin fichas'}
              </p>
            </div>
          )}
          {!!round.redrafts && (
            <p className="text-xs text-muted-foreground">
              Reescrituras antes de la votación · {round.redrafts}
            </p>
          )}
          {round.reviews?.map((j) => (
            <div key={j.model} className="space-y-2">
              <p>{j.model} eligió <b>{j.vote}</b> · {j.reason}</p>
              {j.issues?.[letter]?.map((finding) => (
                <div key={finding.aspect} className="border-l-2 border-amber-500/60 pl-3">
                  <p className="text-xs font-semibold">Para revisar en {letter}</p>
                  <blockquote className="my-1 text-muted-foreground">«{finding.quote}»</blockquote>
                  <p>{finding.note}</p>
                </div>
              ))}
            </div>
          ))}
          {!!round.collisions?.length && (
            <p className="text-amber-300">
              Posibles coincidencias · {round.collisions.map((p) => p.join(' y ')).join(', ')}
            </p>
          )}
          <label className="block">
            Ajustes para desarrollar {letter} · opcional
            <textarea
              rows={4}
              maxLength={1600}
              className={input + ' mt-1'}
              placeholder="Qué preservar, qué descubrimiento mostrar y dónde cortar"
              value={notes[letter] || ''}
              onChange={(e) => setNotes({ ...notes, [letter]: e.target.value })}
            />
          </label>
          <label className="block">
            Modelo para escribir las escenas
            <select className={input + ' mt-1'} value={model} onChange={(e) => setModel(e.target.value)}>
              {data.models.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </label>
          <button
            className={primary}
            disabled={busy}
            onClick={() =>
              send(
                '/select',
                { round_id: round.id, letter, draft_model: model, development_note: notes[letter] || '' },
                'Tratamiento ' + letter + ' vinculado. Generá la escaleta cuando quieras.',
              )
            }
          >
            Usar {letter} para desarrollar el guion
          </button>
          <p className="text-xs text-muted-foreground">
            Se aplicará a las próximas generaciones. La escaleta y las páginas existentes se conservan.
          </p>
        </div>
      )}
    </div>
  );
}
