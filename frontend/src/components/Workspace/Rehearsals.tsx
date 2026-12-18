import { useState, useRef } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../lib/api';
import { selectedPassage, withoutStep } from '../../lib/rehearsals';

type Beat = {
  actor: string;
  accion: string;
  perciben: string[];
  motivo: string;
  si_se_niega: string;
  cambia: string;
  depende: number[];
  retoma: number[];
  cita: string;
};
export type Plan = {
  reparto: { nombre: string; quiere: string; sabe: string; supone: string }[];
  pasos: Beat[];
};
type Card = {
  name: string;
  source: string;
  location?: string;
  operation: string;
  test: string;
  limit: string;
  symptom: string;
};
type Round = {
  id: string;
  scene: number;
  revision: string;
  start: number;
  original: string;
  fixed: string;
  model: string;
  plan: Plan;
  card: Card | null;
  options: { texto: string; prueba: string; maniobra: string; costo: string }[];
};
type Hit = { tipo: string; origen: string | number; linea: number; texto: string; via?: string };
type State = {
  revision: string;
  pages: string[];
  history: Round[];
  memory: boolean;
  interventions: boolean;
  books: boolean;
  signals: Record<string, string>;
  edits: { key: string; before: string; after: string }[];
  saved: {
    id: string;
    signal: string;
    scope: string;
    active: boolean;
    operation: string;
    local: boolean;
    after?: string;
  }[];
  outcomes: { option: number; manual: boolean; card?: Card; retained: boolean }[];
};
const axes: Record<string, string> = {
  descubrimiento: 'Descubrimiento',
  decision: 'Decisión',
  cierre: 'Cierre',
  filmar: 'Filmaría',
};
type Pair = { votes: (Record<string, string> & { motivo: string; orden: string })[]; changed: string[] };
const field = 'rounded-md border border-border bg-background p-2 text-sm';
const btn =
  'rounded-md border border-border px-3 py-2 enabled:hover:bg-foreground/10 disabled:opacity-50';
const go = btn + ' bg-amber-400 text-black enabled:hover:bg-amber-300 font-semibold';
const row = 'flex flex-wrap gap-2 items-center';
const box = 'rounded-md border border-border p-3 space-y-3';
const muted = 'text-muted-foreground';
const script = 'w-full whitespace-pre-wrap font-mono text-sm leading-6 break-words';
const label = (i: number) => (i ? 'Variante ' + i : 'Original');
const problemNames: Record<string, string> = {
  descubrimiento: 'Cómo se entera',
  presion: 'Cómo aumenta la presión',
  decision: 'Por qué se decide',
  cierre: 'Dónde cortar',
  voz: 'Cómo habla',
};

export function ActionMap({ plan }: { plan: Plan }) {
  const [who, setWho] = useState('');
  const [until, setUntil] = useState(plan.pasos.length);
  const [omit, setOmit] = useState(0);
  const skip = !who && omit <= until ? omit : 0;
  const effect = withoutStep(plan.pasos.slice(0, until), skip);
  const actor = plan.reparto.find((a) => a.nombre === who);
  const shown = plan.pasos
    .map((b, i) => ({ ...b, n: i + 1 }))
    .filter(
      (b) => b.n <= until && b.n !== skip && (!who || b.actor === who || b.perciben.includes(who)),
    );
  return (
    <div className="space-y-2 mt-2 text-xs">
      <div className={row}>
        <select
          aria-label="Punto de vista"
          value={who}
          className={field}
          onChange={(e) => {
            setWho(e.target.value);
            setOmit(0);
          }}
        >
          <option value="">Autor · todas las acciones</option>
          <option value="público">Público</option>
          {plan.reparto.map((a) => (
            <option key={a.nombre}>{a.nombre}</option>
          ))}
        </select>
        <label className={row}>
          Hasta el paso {until} de {plan.pasos.length}
          <input
            type="range"
            min={0}
            max={plan.pasos.length}
            value={until}
            onChange={(e) => setUntil(Number(e.target.value))}
          />
        </label>
        {!who && (
          <select
            className={field}
            aria-label="Probar sin un paso"
            value={skip}
            onChange={(e) => setOmit(Number(e.target.value))}
          >
            <option value={0}>Todos los pasos</option>
            {plan.pasos.slice(0, until).map((_, i) => (
              <option key={i} value={i + 1}>
                Probar sin el paso {i + 1}
              </option>
            ))}
          </select>
        )}
      </div>
      {skip > 0 && (
        <p className="text-amber-300">
          Sin el paso {skip}, revisá las decisiones que dependen de él (
          {effect.choices.join(', ') || 'ninguna marcada'}) y las acciones que lo retoman (
          {effect.callbacks.join(', ') || 'ninguna marcada'}). El guion queda intacto.
        </p>
      )}
      {actor && (
        <p>
          Quiere {actor.quiere || '—'} · Sabe {actor.sabe || '—'} · Supone {actor.supone || '—'}
        </p>
      )}
      {!shown.length && <p className={muted}>Aún no hay una acción visible en este punto de vista.</p>}
      {shown.map((b) => (
        <div key={b.n} className="border-l border-amber-400/60 pl-3 leading-5">
          <strong>
            {b.n} · {b.actor}
          </strong>{' '}
          {b.accion}
          {!who && (
            <>
              {b.cita && <p className={muted}>«{b.cita}»</p>}
              <p>
                Lo ven {b.perciben.join(', ')} · {b.motivo}
              </p>
              <p>Si se niega · {b.si_se_niega || 'Sin costo identificado'}</p>
              <p className="text-amber-300">Cambio · {b.cambia}</p>
              {!!b.depende.length && <span>Depende de {b.depende.join(', ')}. </span>}
              {!!b.retoma.length && <span>Retoma {b.retoma.join(', ')}.</span>}
            </>
          )}
        </div>
      ))}
    </div>
  );
}

function Exercise({ card }: { card: Card }) {
  return (
    <details className={box}>
      <summary className="cursor-pointer">Ficha · {card.name}</summary>
      <p className={muted}>
        {card.source} {card.location || ''} · {problemNames[card.symptom] || card.symptom}
      </p>
      <p>{card.operation}</p>
      <p className="text-amber-300">{card.test}</p>
      <p>{card.limit}</p>
    </details>
  );
}

function Readings({ pair }: { pair: Pair }) {
  const choice: Record<string, string> = { A: 'Original', B: 'Propuesta', no_aplica: 'No aplica' };
  return (
    <div className={box}>
      <p>
        {pair.changed.length
          ? 'La lectura cambió al invertir el orden en ' + pair.changed.map((k) => axes[k]).join(', ')
          : 'Las dos lecturas coinciden.'}
      </p>
      {pair.votes.map((v) => (
        <div key={v.orden}>
          <b>{v.orden === 'AB' ? 'Primero el original' : 'Primero la propuesta'}</b>
          <p>
            {Object.entries(axes)
              .map(([k, title]) => title + ' · ' + (choice[v[k]] || v[k]))
              .join(' / ')}
          </p>
          <p className={muted}>{v.motivo}</p>
        </div>
      ))}
    </div>
  );
}

type Run = (task: () => Promise<void>, refresh?: boolean) => Promise<void>;
type Call = <T>(path: string, payload: unknown) => Promise<T>;

function Options({
  round: r,
  page,
  run,
  call,
  busy,
  onDone,
}: {
  round: Round;
  page: string;
  run: Run;
  call: Call;
  busy: boolean;
  onDone: () => void;
}) {
  const [index, setIndex] = useState(1);
  const [texts, setTexts] = useState([r.original, ...r.options.map((o) => o.texto)]);
  const [pair, setPair] = useState<Pair | null>(null);
  const active = r.options[index - 1];
  const points = Array.from(page);
  const end = r.start + Array.from(r.original).length;
  const different = texts[index] !== r.original;
  const payload = { base_revision: r.revision, id: r.id, option: index, edited: texts[index] };
  const apply = (keep = false) =>
    run(async () => {
      await call('/apply', keep ? { ...payload, option: 0, edited: r.original } : payload);
      onDone();
    }, true);
  return (
    <section className={box}>
      <p className={muted}>
        Escena {r.scene + 1} · {r.model}
        {r.fixed && ' · ' + r.fixed}
      </p>
      {!!r.options.length && (
        <>
          <div className={row}>
            {texts.map((_, i) => (
              <button
                disabled={busy}
                key={i}
                className={index === i ? go : btn}
                onClick={() => {
                  setIndex(i);
                  setPair(null);
                }}
              >
                {label(i)}
              </button>
            ))}
          </div>
          {active && (
            <>
              <p>{active.maniobra}</p>
              <p className={muted}>Costo · {active.costo}</p>
              <p className={muted}>Indicio en la propuesta inicial · «{active.prueba}»</p>
            </>
          )}
          <div>
            <p className={script + ' ' + muted}>
              {points.slice(Math.max(0, r.start - 240), r.start).join('')}
            </p>
            <textarea
              aria-label="Texto elegido"
              className={field + ' ' + script + ' min-h-44 my-2'}
              readOnly={!index || busy}
              maxLength={4500}
              value={texts[index]}
              onChange={(e) => {
                setTexts(texts.map((t, i) => (i === index ? e.target.value : t)));
                setPair(null);
              }}
            />
            <p className={script + ' ' + muted}>{points.slice(end, end + 240).join('')}</p>
          </div>
          <div className={row}>
            <button
              disabled={busy || !different || !texts[index].trim()}
              className={go}
              onClick={() => apply()}
            >
              Guardar solo este cambio
            </button>
            <button disabled={busy} className={btn} onClick={() => apply(true)}>
              Conservar el original
            </button>
            <button
              disabled={busy || !different || !texts[index].trim()}
              className={btn}
              onClick={() => run(async () => setPair(await call<Pair>('/compare', payload)))}
            >
              Comparar en los dos órdenes con IA
            </button>
          </div>
          {pair && <Readings pair={pair} />}
          {r.card && <Exercise card={r.card} />}
        </>
      )}
      <details open={!r.options.length}>
        <summary className="cursor-pointer">Quién sabe qué en el original</summary>
        <ActionMap plan={r.plan} />
      </details>
    </section>
  );
}

function Memory({ data, run, call, busy }: { data: State; run: Run; call: Call; busy: boolean }) {
  const [signal, setSignal] = useState('');
  const [scope, setScope] = useState('project');
  return (
    <details className={box}>
      <summary className="cursor-pointer">
        Memoria de edición · {data.edits.length} cambios para revisar
      </summary>
      {!data.memory ? (
        <p>La memoria está desactivada en Encargo.</p>
      ) : !data.edits.length ? (
        <p>Cuando guardes una corrección propia, vas a poder elegir si querés recordarla.</p>
      ) : (
        <>
          <p>
            Elegí qué querés conservar de la última edición. En otros proyectos solo se comparte el
            criterio y el tipo de cambio.
          </p>
          <div className={row}>
            <select
              aria-label="Criterio"
              className={field + ' max-w-full'}
              value={signal}
              onChange={(e) => setSignal(e.target.value)}
            >
              <option value="">Elegir criterio…</option>
              {Object.entries(data.signals).map(([value, name]) => (
                <option value={value} key={value}>
                  {name}
                </option>
              ))}
            </select>
            <select
              aria-label="Alcance"
              className={field}
              value={scope}
              onChange={(e) => setScope(e.target.value)}
            >
              <option value="project">Solo este proyecto</option>
              <option value="account">Todos mis proyectos</option>
            </select>
          </div>
          {data.edits.map((e) => (
            <div className={box} key={e.key}>
              <p className="whitespace-pre-wrap text-red-300">{e.before || 'Inserción'}</p>
              <p className="whitespace-pre-wrap text-emerald-300">{e.after || 'Eliminación'}</p>
              <button
                className={btn}
                disabled={!signal || busy}
                onClick={() =>
                  run(async () => {
                    await call('/learn', { base_revision: data.revision, key: e.key, scope, signal });
                    setScope('project');
                    setSignal('');
                  }, true)
                }
              >
                Recordar este cambio
              </button>
            </div>
          ))}
        </>
      )}
      {data.saved.map((s) => (
        <div className={box} key={s.id}>
          <div className={row}>
            <span>
              {data.memory && s.active ? 'Activo' : 'Inactivo'} ·{' '}
              {s.scope === 'project' ? 'Proyecto' : 'Cuenta'} · {data.signals[s.signal]} · {s.operation}
            </span>
            <button
              disabled={busy}
              className={btn}
              onClick={() =>
                run(async () => {
                  await call('/forget', { id: s.id });
                }, true)
              }
            >
              Olvidar
            </button>
          </div>
          {s.local && s.after && <p className={muted}>{s.after}</p>}
        </div>
      ))}
    </details>
  );
}

export function Rehearsals({ projectId }: { projectId: string }) {
  const client = useQueryClient();
  const key = ['rehearsals', projectId];
  const endpoint = '/rehearsals';
  const call: Call = (path, payload) => api.editorial(projectId, endpoint + path, payload);
  const query = useQuery({
    queryKey: key,
    queryFn: () => api.editorial<State>(projectId, endpoint),
    staleTime: 0,
  });
  const [scene, setScene] = useState(0);
  const [selection, setSelection] = useState({ revision: '', text: '', start: 0 });
  const [fixed, setFixed] = useState('');
  const [problem, setProblem] = useState('decision');
  const [books, setBooks] = useState(true);
  const [search, setSearch] = useState('');
  const [expand, setExpand] = useState(false);
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [round, setRound] = useState<Round | null>(null);
  const pageRef = useRef<HTMLTextAreaElement>(null);
  const data = query.data;
  const run: Run = async (task, refresh = false) => {
    setError('');
    setNotice('');
    setBusy(true);
    try {
      await task();
      if (refresh)
        await client.invalidateQueries({
          predicate: (q) => q.queryKey.includes(projectId) || q.queryKey[0] === 'subsection-data',
        });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  if (!data) return <p>{query.error?.message || 'Cargando la última versión…'}</p>;
  const i = Math.min(scene, Math.max(0, data.pages.length - 1));
  const body = data.pages[i] || '';
  const clear = () => {
    setRound(null);
    setSelection({ revision: '', text: '', start: 0 });
    setFixed('');
  };
  const valid =
    selection.revision === data.revision &&
    !!selection.text.trim() &&
    Array.from(selection.text).length <= 3800;
  const saved = round?.revision === data.revision && round.scene === i ? round : null;
  const create = (mapOnly: boolean) =>
    run(async () => {
      const item = await call<Round>('', {
        scene: i,
        base_revision: data.revision,
        start: mapOnly ? 0 : selection.start,
        text: mapOnly ? '' : selection.text,
        fixed,
        problem,
        books: data.books && books,
        map_only: mapOnly,
      });
      setRound(item);
      if (!mapOnly && books && data.books && !item.card)
        setNotice('No se encontró una ficha aplicable. Se ensayó sin biblioteca.');
      await client.invalidateQueries({ queryKey: key });
    });
  function jump(hit: Hit) {
    clear();
    const pos = Number(hit.origen) - 1;
    setScene(pos);
    requestAnimationFrame(() => {
      const el = pageRef.current;
      if (!el) return;
      const start = el.value
        .split('\n')
        .slice(0, hit.linea - 1)
        .reduce((sum, line) => sum + line.length + 1, 0);
      el.focus();
      el.setSelectionRange(start, start + hit.texto.length);
      el.scrollTop = (hit.linea - 1) * 24;
    });
  }
  return (
    <section className="space-y-3">
      <div className={row}>
        <b className="text-sm">Ensayar este momento</b>
        <button
          className={btn}
          disabled={busy}
          onClick={() =>
            run(async () => {
              await query.refetch({ throwOnError: true });
              clear();
              setHits(null);
            })
          }
        >
          Actualizar versión
        </button>
      </div>
      <details className={box}>
        <summary className="cursor-pointer">Buscar indicios en el guion y las referencias</summary>
        <form
          className={row}
          onSubmit={(e) => {
            e.preventDefault();
            run(async () => setHits(await call<Hit[]>('/find', { query: search, semantic: expand })));
          }}
        >
          <input
            aria-label="Indicio"
            placeholder="Objeto, gesto o frase"
            className={field}
            maxLength={200}
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setHits(null);
            }}
          />
          <label>
            <input type="checkbox" checked={expand} onChange={(e) => setExpand(e.target.checked)} />{' '}
            Ampliar con IA
          </label>
          <button className={btn} disabled={busy || search.trim().length < 2}>
            Buscar
          </button>
        </form>
        {hits && !hits.length && <p>Sin coincidencias.</p>}
        {hits &&
          ['Guion', 'Referencia'].map((kind) => {
            const group = hits.filter((h) => h.tipo === kind);
            return (
              !!group.length && (
                <div key={kind}>
                  <b>{kind === 'Guion' ? 'En pantalla' : 'Solo como referencia'}</b>
                  {group.map((h, n) => (
                    <p key={n} className="my-2">
                      <button
                        disabled={busy || kind !== 'Guion'}
                        onClick={() => jump(h)}
                        className="text-left enabled:text-amber-300"
                      >
                        {kind === 'Guion' ? 'Escena ' : ''}
                        {h.origen} · Línea {h.linea} {h.via && '· ' + h.via} · {h.texto}
                      </button>
                    </p>
                  ))}
                </div>
              )
            );
          })}
      </details>
      {!data.pages.length ? (
        <p>Guardá una escena en el editor para empezar.</p>
      ) : (
        <>
          <div className={row}>
            <select
              className={field + ' max-w-full'}
              aria-label="Escena"
              disabled={busy}
              value={i}
              onChange={(e) => {
                clear();
                setScene(Number(e.target.value));
              }}
            >
              {data.pages.map((p, n) => (
                <option key={n} value={n}>
                  Escena {n + 1} · {p.trim().split('\n')[0].slice(0, 45)}
                </option>
              ))}
            </select>
            <button className={btn} disabled={busy || !body.trim()} onClick={() => create(true)}>
              Ver quién sabe qué
            </button>
          </div>
          <p className={muted}>
            Usá la última versión guardada. Seleccioná un pasaje sin encabezados. Solo cambia lo
            seleccionado cuando lo confirmás.
          </p>
          <textarea
            ref={pageRef}
            className={field + ' ' + script + ' min-h-48'}
            aria-label="Seleccionar pasaje guardado"
            value={body}
            readOnly
            disabled={busy}
            onSelect={(e) => {
              const el = e.currentTarget;
              setSelection({
                revision: data.revision,
                ...selectedPassage(body, el.selectionStart, el.selectionEnd),
              });
            }}
          />
          {data.interventions ? (
            <>
              <p aria-live="polite">
                {selection.revision === data.revision ? Array.from(selection.text).length : 0} / 3800
                caracteres seleccionados
              </p>
              <input
                aria-label="Restricciones del pasaje"
                maxLength={1500}
                value={fixed}
                className={field + ' w-full'}
                placeholder="¿Qué tiene que quedar igual? Por ejemplo, ella todavía no sabe quién llamó."
                onChange={(e) => setFixed(e.target.value)}
              />
              <div className={row}>
                <select
                  aria-label="Problema"
                  className={field}
                  value={problem}
                  onChange={(e) => setProblem(e.target.value)}
                >
                  {Object.entries(problemNames).map(([k, name]) => (
                    <option key={k} value={k}>
                      {name}
                    </option>
                  ))}
                </select>
                <label>
                  <input
                    type="checkbox"
                    disabled={!data.books}
                    checked={data.books && books}
                    onChange={(e) => setBooks(e.target.checked)}
                  />{' '}
                  Probar una ficha
                </label>
                <button className={go} disabled={busy || !valid} onClick={() => create(false)}>
                  Ensayar tres alternativas
                </button>
              </div>
            </>
          ) : (
            <p>Activá «Sugerir cambios» en Encargo para ensayar alternativas.</p>
          )}
          {data.history.length > 0 && (
            <div className={row}>
              Pendientes
              {data.history.map((r, n) => (
                <button
                  className={btn}
                  disabled={busy}
                  key={r.id}
                  onClick={() => {
                    clear();
                    setScene(r.scene);
                    setRound(r);
                  }}
                >
                  {r.options.length ? 'Ensayo' : 'Mapa'} {data.history.length - n} · Escena {r.scene + 1}
                </button>
              ))}
            </div>
          )}
        </>
      )}
      {busy && <p role="status">Procesando…</p>}
      {error && (
        <p role="alert" className="text-red-300">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="text-emerald-300">
          {notice}
        </p>
      )}
      {saved && (
        <Options
          key={saved.id}
          round={saved}
          page={body}
          run={run}
          call={call}
          busy={busy}
          onDone={() => {
            clear();
            setHits(null);
            setNotice('Elección guardada. Podés revisar el resultado en el editor.');
          }}
        />
      )}
      <Memory data={data} run={run} call={call} busy={busy} />
      {!!data.outcomes.length && (
        <details className={box}>
          <summary className="cursor-pointer">Qué quedó en el guion</summary>
          {data.outcomes.map((o, n) => (
            <p key={n}>
              {label(o.option)} {o.manual ? '· Edición propia' : ''} · {o.card?.name || 'Sin ficha'} ·{' '}
              {o.retained ? 'Texto presente' : 'Ya no aparece igual'}
            </p>
          ))}
        </details>
      )}
    </section>
  );
}
