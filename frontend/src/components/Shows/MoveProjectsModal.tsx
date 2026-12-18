import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import * as Dialog from '@radix-ui/react-dialog';
import { Loader2, X } from 'lucide-react';
import { api } from '../../lib/api';
import { QUERY_KEYS } from '../../lib/constants';
import type { ContinuityMode } from '../../types';
import { Button } from '../UI/Button';

interface Props {
  continuityMode: ContinuityMode;
  nextNumber: number;
  onMove: (ids: string[]) => void;
  onClose: () => void;
  pending: boolean;
  error: Error | null;
}

const modeLabel = {
  anthology: 'Antología. Cada historia es independiente.',
  connected: 'Serie conectada. Writer usará la continuidad de los episodios anteriores.',
  standalone: 'Episodios independientes.',
};

export function MoveProjectsModal({
  continuityMode,
  nextNumber,
  onMove,
  onClose,
  pending,
  error,
}: Props) {
  const [selected, setSelected] = useState<string[]>([]);
  const [filter, setFilter] = useState('');
  const {
    data = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: [QUERY_KEYS.PROJECTS],
    queryFn: () => api.getProjects(),
  });
  const projects = data
    .filter((p) => !p.show_id)
    .sort(
      (a, b) =>
        Date.parse(a.created_at) - Date.parse(b.created_at) ||
        a.created_at.localeCompare(b.created_at) ||
        a.id.localeCompare(b.id),
    );
  const visible = projects.filter((p) => p.title.toLowerCase().includes(filter.trim().toLowerCase()));
  const ordered = projects.filter((p) => selected.includes(p.id)).map((p) => p.id);
  const allVisible = visible.every((p) => selected.includes(p.id));

  function toggle(ids: string[], remove: boolean) {
    setSelected((prev) =>
      remove ? prev.filter((id) => !ids.includes(id)) : [...new Set([...prev, ...ids])],
    );
  }

  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open && !pending) onClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 flex w-[94vw] max-w-[550px] max-h-[92dvh] -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-y-auto rounded-xl border border-border bg-card p-5 text-foreground shadow-2xl">
          <div className="flex items-center justify-between">
            <Dialog.Title className="font-display text-xl font-semibold">
              Mover proyectos a la serie
            </Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Cerrar" disabled={pending}>
                <X className="h-4 w-4" />
              </Button>
            </Dialog.Close>
          </div>
          <Dialog.Description className="text-sm text-muted-foreground">
            <span className="mb-1 block font-medium text-foreground">{modeLabel[continuityMode]}</span>
            Se agregan al final, del más antiguo al más reciente. Cada proyecto conserva su ID, su guion
            y su historial.
          </Dialog.Description>
          {isLoading ? (
            <Loader2 className="mx-auto h-5 w-5 animate-spin" aria-label="Cargando proyectos" />
          ) : isError ? (
            <Button variant="outline" onClick={() => refetch()}>
              Reintentar carga de proyectos
            </Button>
          ) : !projects.length ? (
            <p className="text-sm">No hay proyectos fuera de una serie.</p>
          ) : (
            <>
              <input
                type="search"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                aria-label="Buscar por título"
                placeholder="Buscar por título"
                className="w-full rounded-lg border border-border bg-input px-3 py-2 text-sm"
              />
              <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
                <span>
                  {ordered.length} de {projects.length} seleccionados
                </span>
                {visible.length > 0 && (
                  <button
                    type="button"
                    className="font-medium text-foreground hover:underline"
                    disabled={pending}
                    onClick={() =>
                      toggle(
                        visible.map((p) => p.id),
                        allVisible,
                      )
                    }
                  >
                    {allVisible ? 'Desmarcar visibles' : 'Marcar visibles'}
                  </button>
                )}
              </div>
              <div className="min-h-16 max-h-[36dvh] overflow-y-auto rounded-lg border border-border divide-y divide-border">
                {visible.length === 0 && <p className="p-3 text-sm">Ningún título coincide.</p>}
                {visible.map((project) => {
                  const index = ordered.indexOf(project.id);
                  return (
                    <label
                      key={project.id}
                      className="flex cursor-pointer items-center gap-3 px-3 py-2.5 hover:bg-muted/50"
                    >
                      <input
                        type="checkbox"
                        className="h-4 w-4 shrink-0 accent-amber-500"
                        disabled={pending}
                        checked={index >= 0}
                        onChange={() => toggle([project.id], index >= 0)}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm">{project.title}</span>
                        <span className="text-xs text-muted-foreground">
                          {new Date(project.created_at).toLocaleDateString('es-AR')}
                        </span>
                      </span>
                      {index >= 0 && (
                        <span className="text-xs font-medium text-primary">
                          Ep. {nextNumber + index}
                        </span>
                      )}
                    </label>
                  );
                })}
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Si eliminás la serie, también se eliminan sus episodios. Antes podés devolverlos a
                Proyectos.
              </p>
            </>
          )}
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error.message}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <Dialog.Close asChild>
              <Button variant="outline" disabled={pending}>
                Cancelar
              </Button>
            </Dialog.Close>
            <Button disabled={!ordered.length || pending || isError} onClick={() => onMove(ordered)}>
              {pending
                ? 'Moviendo…'
                : ordered.length === 0
                  ? 'Mover a la serie'
                  : ordered.length === 1
                    ? 'Mover 1 proyecto'
                    : `Mover ${ordered.length} proyectos`}
            </Button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
