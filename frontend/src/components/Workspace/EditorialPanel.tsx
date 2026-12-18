import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Check, Clock, History, X } from 'lucide-react';
import { api } from '../../lib/api';
import { SocraticPanel } from '../Editor/SocraticPanel';
import { Rehearsals } from './Rehearsals';
import { Treatments } from './Treatments';

const fields = {
  locale: 'Idioma y variante',
  pov: 'Punto de vista',
  runtime: 'Duración',
  effect: 'Efecto buscado',
  cut: 'Última línea exacta',
  protect: 'Frases protegidas · una por línea',
  forbid: 'Texto prohibido · uno por línea',
  facts: 'Hechos y objetos aprobados',
  reveals: 'Revelaciones · escena | personaje | hecho',
  preferences: 'Preferencias de tono y voz',
  promises: 'Pendientes para episodios futuros',
  references: 'Investigación privada del proyecto',
  decisions: 'Decisiones que quiero recordar en este proyecto',
};
const modes = {
  review: 'Lectura completa',
  develop: 'Desarrollar idea',
  outline: 'Revisar escaleta',
  action: 'Descubrimiento, decisión y cierre',
  voice: 'Diferenciar voces',
  endings: 'Dos finales',
  timing: 'Estimar duración',
  balance: 'Comparar con la revisión anterior',
};
const input =
  'block w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground';
const button = 'rounded-md border border-border px-3 py-2 hover:bg-muted disabled:opacity-50';
const primary = 'rounded-md bg-amber-400 px-4 py-2 font-semibold text-black disabled:opacity-50';
type H = { id: string; time: string; origin: string; count: number; note?: { reason?: string } };
type State = {
  sources: string[];
  legacy: string[];
  legacy_key: string;
  synopsis_stale: boolean;
  receipts: { time: string; hash: string; destination: string; confirmed: boolean }[];
  brief: Record<string, string | boolean>;
  revision: string;
  approved: string;
  issues: string[];
  text: string;
  world?: unknown;
  history: H[];
  answers: { question: string; answer: string }[];
  format: string;
};
type Change = { escena: number; antes: string; despues: string };
type Response = {
  id: string;
  revision: string;
  answer: Record<string, unknown> & { cambios: Change[]; fuentes: string[] };
  reading: unknown[];
  sent: {
    id: string;
    name: string;
    source: string;
    chapter?: string;
    location?: { snippet_id: string };
  }[];
};
const display = (v: unknown): string =>
  Array.isArray(v)
    ? v.map(display).join('\n\n')
    : typeof v === 'object' && v
      ? Object.entries(v)
          .map(([k, x]) => k + ' · ' + display(x))
          .join('\n')
      : String(v ?? '');

function Timer() {
  const [start, setStart] = useState(0),
    [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    if (!start) return;
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 250);
    return () => clearInterval(id);
  }, [start]);
  return (
    <button
      className={button}
      onClick={() => {
        if (!start) setElapsed(0);
        setStart(start ? 0 : Date.now());
      }}
    >
      <Clock size={14} className="inline" /> {start ? 'Detener' : 'Cronometrar lectura'} · {elapsed} s
    </button>
  );
}

export function EditorialPanel({ projectId }: { projectId: string }) {
  const [tab, setTab] = useState(''),
    [draft, setDraft] = useState<State['brief'] | null>(null);
  const [question, setQuestion] = useState(''),
    [mode, setMode] = useState('review'),
    [focus, setFocus] = useState('');
  const [world, setWorld] = useState<string>('');
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [notice, setNotice] = useState('');
  const [reading, setReading] = useState<Response | null>(null),
    [pick, setPick] = useState<number[]>([]);
  const [reason, setReason] = useState(''),
    [books, setBooks] = useState(false);
  const [preview, setPreview] = useState<{ id: string; text: string; archived: string[] } | null>(null);
  const client = useQueryClient();
  const call = <T,>(path = '', body?: unknown) => api.editorial<T>(projectId, path, body);
  const query = useQuery({
    queryKey: ['editorial', projectId],
    queryFn: () => call<State>(),
    enabled: !!tab,
    staleTime: 0,
  });
  const data = query.data;
  const form = draft || data?.brief || {};
  const change = (key: string, value: string | boolean) => setDraft({ ...form, [key]: value });
  async function run(task: () => Promise<void>, refresh = false) {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await task();
      if (refresh) {
        setReading(null);
        setPreview(null);
        await client.invalidateQueries({ queryKey: ['editorial', projectId] });
        await client.invalidateQueries({ queryKey: ['subsection-data'] });
        await client.invalidateQueries({
          predicate: (q) => q.queryKey.includes(projectId) && q.queryKey[0] !== 'editorial',
        });
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const action = (kind: string, target = '') =>
    run(async () => {
      await call('/action', {
        action: kind,
        target: kind === 'keep' ? reading?.id : target,
        base_revision: kind === 'keep' ? reading?.revision : data?.revision,
        reason,
      });
      setNotice(
        kind === 'reconcile'
          ? 'Versiones anteriores archivadas. Revisá el texto antes de aprobarlo.'
          : kind === 'approve'
            ? 'Versión aprobada.'
            : kind === 'keep'
              ? 'Conservaste el original.'
              : 'Versión recuperada.',
      );
    }, true);
  return (
    <section className="shrink-0 border-b border-border bg-card text-xs">
      <div className="flex flex-wrap items-center gap-1 px-4 py-1">
        <BookOpen size={14} className="mr-2 text-amber-400" />
        {['Tratamientos', 'Ensayar este momento', 'Revisar guion', 'Encargo', 'Versiones y entrega'].map(
          (t) => (
            <button
              key={t}
              className={
                'rounded px-3 py-1.5 ' +
                (tab === t ? 'bg-amber-400/10 text-amber-300' : 'hover:bg-muted')
              }
              onClick={() => {
                setTab(tab === t ? '' : t);
                setError('');
                setNotice('');
              }}
            >
              {t}
              {t === 'Encargo' && draft ? ' •' : ''}
            </button>
          ),
        )}
        {tab && (
          <button aria-label="Cerrar" className="ml-auto p-1" onClick={() => setTab('')}>
            <X size={15} />
          </button>
        )}
      </div>
      {tab && (
        <div className="max-h-[55vh] overflow-auto border-t border-border/50 px-6 py-4">
          <div className="mx-auto max-w-4xl space-y-3">
            {(error || query.error) && (
              <p role="alert" className="text-red-300">
                {error || query.error?.message}
              </p>
            )}
            {notice && (
              <p role="status" className="text-emerald-400">
                {notice}
              </p>
            )}
            {query.isLoading && <p>Cargando…</p>}
            {data && (
              <>
                {!!data.issues.length && (
                  <div className="rounded bg-amber-400/10 p-3 text-amber-300">
                    {data.issues.map((m) => (
                      <p key={m}>{m}</p>
                    ))}
                  </div>
                )}
                {tab === 'Ensayar este momento' && <Rehearsals key={projectId} projectId={projectId} />}
                {tab === 'Tratamientos' && <Treatments projectId={projectId} />}
                {tab === 'Encargo' && (
                  <>
                    {data.world ? (
                      <div>
                        <button
                          className={button}
                          onClick={() =>
                            run(async () =>
                              setWorld(
                                display(await call('/world-changes')) ||
                                  'No hay revisiones anteriores de esta pieza.',
                              ),
                            )
                          }
                        >
                          Comparar revisiones de World
                        </button>
                        {world && (
                          <pre className="max-h-48 overflow-auto whitespace-pre-wrap">{world}</pre>
                        )}
                      </div>
                    ) : null}
                    <div className="grid gap-3 sm:grid-cols-2">
                      {Object.entries(fields).map(([key, label]) => (
                        <label key={key} className="space-y-1">
                          <span>{label}</span>
                          <textarea
                            rows={['locale', 'pov', 'runtime', 'effect', 'cut'].includes(key) ? 1 : 2}
                            className={input}
                            value={String(form[key] || '')}
                            onChange={(e) => change(key, e.target.value)}
                          />
                        </label>
                      ))}
                    </div>
                    <div className="flex flex-wrap items-center gap-4">
                      <select
                        aria-label="Biblioteca"
                        className={button + ' bg-background'}
                        value={String(form.books)}
                        onChange={(e) => change('books', e.target.value)}
                      >
                        <option value="off">Sin libros</option>
                        <option value="suggest">Sugerir cuando aporte</option>
                        <option value="source">Elegir fuente</option>
                      </select>
                      {form.books === 'source' && (
                        <select
                          aria-label="Título del libro"
                          className={input}
                          value={String(form.source)}
                          onChange={(e) => change('source', e.target.value)}
                        >
                          <option value="">Elegí una edición activa</option>
                          {data.sources.map((title) => (
                            <option key={title} value={title}>
                              {title}
                            </option>
                          ))}
                        </select>
                      )}
                      {Object.entries({
                        ...(data.format === 'short_movie'
                          ? { simulate: 'Simular decisiones antes de escribir · usa saldo' }
                          : {}),
                        memory: 'Usar decisiones',
                        interventions: 'Sugerir cambios',
                        auto_rewrite: 'Permitir reescritura automática',
                      }).map(([key, label]) => (
                        <label key={key}>
                          <input
                            type="checkbox"
                            checked={!!form[key]}
                            onChange={(e) => change(key, e.target.checked)}
                          />{' '}
                          {label}
                        </label>
                      ))}
                      <button
                        disabled={busy || !draft}
                        className={primary}
                        onClick={() =>
                          run(async () => {
                            await call('/brief', form);
                            setDraft(null);
                            setNotice('Encargo guardado.');
                          }, true)
                        }
                      >
                        Guardar encargo
                      </button>
                    </div>
                    {data.answers.map((a, i) => (
                      <button
                        key={i}
                        className={button + ' text-left'}
                        onClick={() =>
                          change('decisions', [form.decisions, a.answer].filter(Boolean).join('\n'))
                        }
                      >
                        + Fijar respuesta · {a.answer}
                      </button>
                    ))}
                    <details
                      onToggle={(e) => {
                        if (e.currentTarget.open)
                          setNotice('Consultá la pregunta y volvé al encargo para fijar la respuesta.');
                      }}
                    >
                      <summary className="cursor-pointer">
                        Preguntas de desarrollo · generar o ver la pendiente
                      </summary>
                      <Questions projectId={projectId} />
                    </details>
                  </>
                )}
                {tab === 'Revisar guion' && (
                  <>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(modes).map(([k, v]) => (
                        <button
                          key={k}
                          className={mode === k ? primary : button}
                          onClick={() => setMode(k)}
                        >
                          {v}
                        </button>
                      ))}
                    </div>
                    <textarea
                      className={input}
                      placeholder="¿Qué querés resolver? Por ejemplo, las dos hermanas suenan igual."
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                    />
                    <div className="flex flex-wrap gap-3 items-center">
                      <input
                        aria-label="Escena"
                        className={button + ' w-32 bg-background'}
                        type="number"
                        min={1}
                        placeholder="Toda la obra"
                        value={focus}
                        onChange={(e) => setFocus(e.target.value)}
                      />
                      {data.brief.books !== 'off' && (
                        <label>
                          <input
                            type="checkbox"
                            checked={books}
                            onChange={(e) => setBooks(e.target.checked)}
                          />{' '}
                          Consultar biblioteca
                        </label>
                      )}
                      <Timer />
                      <button
                        disabled={busy || !!draft}
                        className={primary}
                        onClick={() =>
                          run(async () => {
                            const r = await call<Response>('/read', {
                              base_revision: data.revision,
                              mode,
                              question,
                              use_books: books,
                              focus: focus ? Number(focus) - 1 : null,
                            });
                            setReading(r);
                            setPick([]);
                            setReason('');
                          })
                        }
                      >
                        {busy ? 'Leyendo…' : 'Pedir lectura'}
                      </button>
                      {draft && <span>Guardá primero el encargo.</span>}
                    </div>
                    {reading && (
                      <>
                        <details>
                          <summary className="cursor-pointer text-amber-300">
                            Primera lectura como espectador
                          </summary>
                          <p className="whitespace-pre-wrap leading-6">{display(reading.reading)}</p>
                        </details>
                        {['nota', 'evidencia', 'proteger', 'costo', 'pregunta', 'alternativas'].map(
                          (key) =>
                            reading.answer[key] ? (
                              <div key={key}>
                                <b className="text-amber-300 uppercase tracking-wide">{key}</b>
                                <p className="mt-1 whitespace-pre-wrap text-sm leading-6">
                                  {display(reading.answer[key])}
                                </p>
                              </div>
                            ) : null,
                        )}
                        {reading.sent.map((c) => (
                          <p key={c.id}>
                            {reading.answer.fuentes.includes(c.id) ? 'Citada' : 'Enviada'} · {c.name} ·{' '}
                            {c.source} · {c.chapter} ·{' '}
                            {c.location
                              ? 'Pasaje cotejado ' + c.location.snippet_id.slice(0, 8)
                              : 'Referencia sin cita literal'}
                          </p>
                        ))}
                        {reading.answer.cambios.map((c, i) => (
                          <div key={i} className="block rounded-md border border-border p-3">
                            <label>
                              <input
                                type="checkbox"
                                checked={pick.includes(i)}
                                onChange={(e) =>
                                  setPick(e.target.checked ? [...pick, i] : pick.filter((x) => x !== i))
                                }
                              />{' '}
                              Escena {c.escena}
                            </label>
                            <pre className="mt-2 whitespace-pre-wrap text-red-300">{c.antes}</pre>
                            <pre className="mt-1 whitespace-pre-wrap text-emerald-300">
                              {c.despues || 'Eliminar fragmento'}
                            </pre>
                            <div className="mt-2 flex flex-wrap gap-2">
                              {Object.entries({
                                intentional_keep: 'Conservar a propósito',
                                false_positive: 'Falso positivo',
                              }).map(([kind, title]) => (
                                <button
                                  key={kind}
                                  className={button}
                                  disabled={busy || reading.revision !== data.revision}
                                  onClick={() =>
                                    run(async () => {
                                      await call('/rehearsals/disposition', {
                                        base_revision: reading.revision,
                                        reading: reading.id,
                                        change: i,
                                        kind,
                                      });
                                      setNotice(
                                        'Decisión registrada para esta escena. No se modificó el texto.',
                                      );
                                    }, true)
                                  }
                                >
                                  {title}
                                </button>
                              ))}
                            </div>
                          </div>
                        ))}
                        <input
                          className={input}
                          placeholder="Motivo de la decisión · opcional"
                          value={reason}
                          onChange={(e) => setReason(e.target.value)}
                        />
                        <button
                          disabled={busy || !pick.length || reading.revision !== data.revision}
                          className={primary}
                          onClick={() =>
                            run(async () => {
                              await call('/apply', {
                                changes: pick.map((i) => reading.answer.cambios[i]),
                                base_revision: reading.revision,
                                reason,
                                reading_id: reading.id,
                              });
                              setNotice('Se guardó una nueva revisión.');
                            }, true)
                          }
                        >
                          Aplicar selección ({pick.length})
                        </button>{' '}
                        <button disabled={busy} className={button} onClick={() => action('keep')}>
                          Conservar original
                        </button>
                      </>
                    )}
                  </>
                )}
                {tab === 'Versiones y entrega' && (
                  <>
                    <div className="flex items-center flex-wrap gap-2">
                      <History size={14} /> {data.format} · {data.revision.slice(0, 8) || 'Sin revisión'}
                      {data.approved === data.revision && data.revision ? (
                        <span className="text-emerald-400">Aprobada</span>
                      ) : (
                        <button
                          disabled={
                            busy ||
                            !data.text ||
                            !!data.issues.length ||
                            !!draft ||
                            !!data.legacy.length ||
                            !!preview
                          }
                          className={primary}
                          onClick={() => action('approve')}
                        >
                          <Check size={14} className="inline" /> Aprobar para Studio
                        </button>
                      )}
                      <button className={button} onClick={() => setPreview(null)}>
                        Ver texto de entrega
                      </button>
                    </div>
                    {data.synopsis_stale && data.text && (
                      <p className="text-amber-300">
                        Sinopsis pendiente de actualización.{' '}
                        <button
                          disabled={busy}
                          className={button}
                          onClick={() =>
                            run(async () => {
                              await api.refreshSynopsis(projectId);
                              setNotice('Sinopsis actualizada.');
                            }, true)
                          }
                        >
                          Actualizar con IA
                        </button>
                      </p>
                    )}
                    {!!data.legacy.length && (
                      <div className="space-y-2 border border-amber-400 rounded p-3">
                        <b>Las filas antiguas difieren del guion visible. Se bloqueó el envío.</b>
                        <pre className="whitespace-pre-wrap">{data.legacy.join('\n\n')}</pre>
                        <button
                          className={button}
                          disabled={busy || !data.text || !!preview}
                          onClick={() => {
                            if (
                              window.confirm(
                                'Se conservará el guion visible y se archivarán todas las filas anteriores. ¿Continuar?',
                              )
                            )
                              action('reconcile', data.legacy_key);
                          }}
                        >
                          Conservar texto del editor y archivar variantes
                        </button>
                      </div>
                    )}
                    {!!data.receipts.length && (
                      <details>
                        <summary>Últimos envíos a Studio</summary>
                        {data.receipts.map((r) => (
                          <p key={r.hash}>
                            {new Date(r.time).toLocaleString()} · {r.destination} · {r.hash.slice(0, 12)}{' '}
                            · {r.confirmed ? 'Confirmado' : 'Pendiente de conciliación'}
                          </p>
                        ))}
                      </details>
                    )}
                    <div className="flex gap-2 overflow-auto">
                      {data.history.map((h) => (
                        <button
                          key={h.id}
                          className={button + ' shrink-0 text-left'}
                          disabled={busy}
                          onClick={() =>
                            run(async () =>
                              setPreview({
                                id: h.id,
                                ...(await call<{ text: string; archived: string[] }>(
                                  '/revision/' + h.id,
                                )),
                              }),
                            )
                          }
                        >
                          {h.id.slice(0, 8)} · {h.origin} · {h.count} esc.
                          <br />
                          {new Date(h.time).toLocaleString()} {h.note?.reason}
                        </button>
                      ))}
                    </div>
                    {preview && preview.id !== data.revision && (
                      <button
                        disabled={busy}
                        className={button}
                        onClick={() => action('restore', preview.id)}
                      >
                        Restaurar como nueva revisión
                      </button>
                    )}
                    <pre className="whitespace-pre-wrap rounded bg-background p-4 leading-6">
                      {preview?.text ?? data.text}
                    </pre>
                    {!!preview?.archived.length && (
                      <details>
                        <summary>Filas antiguas recuperables</summary>
                        <pre className="whitespace-pre-wrap">{preview.archived.join('\n\n')}</pre>
                      </details>
                    )}
                  </>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function Questions({ projectId }: { projectId: string }) {
  const [start, setStart] = useState(false);
  return start ? (
    <SocraticPanel projectId={projectId} />
  ) : (
    <button className={button} onClick={() => setStart(true)}>
      Consultar
    </button>
  );
}
