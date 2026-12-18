import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Plus, Trash2, Loader2, Film, FolderInput, FolderOutput } from 'lucide-react';
import { api } from '../../lib/api';
import { QUERY_KEYS, ROUTES } from '../../lib/constants';
import { FRAMEWORK_LABELS } from '../../lib/section-config';
import type { ContinuityMode } from '../../types';
import { Button } from '../UI/Button';
import { CreateEpisodeModal } from './CreateEpisodeModal';
import { MoveProjectsModal } from './MoveProjectsModal';

interface EpisodeListProps {
  showId: string;
  continuityMode: ContinuityMode;
}

export function EpisodeList({ showId, continuityMode }: EpisodeListProps) {
  const [createOpen, setCreateOpen] = useState(false);
  const [moveOpen, setMoveOpen] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const {
    data: episodes = [],
    isLoading,
    isError,
    refetch,
  } = useQuery({
    queryKey: QUERY_KEYS.EPISODES(showId),
    queryFn: () => api.getEpisodes(showId),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteProject(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.EPISODES(showId) });
    },
  });

  const move = useMutation({
    mutationFn: ({ ids, action }: { ids: string[]; action: 'attach' | 'detach' }) =>
      api.moveEpisodes(showId, ids, action),
    onSuccess: async (_, { ids, action }) => {
      const keys: (readonly string[])[] = [
        [QUERY_KEYS.PROJECTS],
        QUERY_KEYS.EPISODES(showId),
        ['episode-context'],
        ...ids.flatMap((id) => [QUERY_KEYS.PROJECT(id), QUERY_KEYS.PROJECT_V2(id)]),
      ];
      if (action === 'detach') keys.push(QUERY_KEYS.SEASONS(showId), ['season']);
      await Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
      setMoveOpen(false);
    },
  });

  const nextEpisodeNumber = episodes.reduce(
    (next, ep) => Math.max(next, (ep.episode_number ?? 0) + 1),
    1,
  );
  const busy = move.isPending || deleteMutation.isPending;
  if (isLoading) return <Loader2 className="mx-auto my-10 h-5 w-5 animate-spin text-muted-foreground" />;
  if (isError)
    return (
      <Button variant="outline" onClick={() => refetch()}>
        Reintentar carga de episodios
      </Button>
    );

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="mr-auto text-sm text-muted-foreground">
          {episodes.length} episodio{episodes.length !== 1 ? 's' : ''}
        </span>
        <Button
          variant="outline"
          disabled={busy}
          onClick={() => {
            move.reset();
            setMoveOpen(true);
          }}
          className="gap-1.5"
        >
          <FolderInput className="h-4 w-4" />
          Mover proyectos
        </Button>
        <Button onClick={() => setCreateOpen(true)} disabled={busy} className="gap-1.5">
          <Plus className="h-4 w-4" />
          Crear episodio
        </Button>
      </div>
      {!moveOpen && move.isError && (
        <p role="alert" className="mb-3 text-sm text-destructive">
          {move.error.message}
        </p>
      )}
      {move.isSuccess && (
        <p role="status" className="mb-3 text-sm text-muted-foreground">
          {move.variables.action === 'detach'
            ? 'El episodio volvió a Proyectos.'
            : move.data.moved_count === 1
              ? 'Se movió un proyecto a la serie.'
              : `Proyectos movidos a la serie: ${move.data.moved_count}.`}
        </p>
      )}

      {episodes.length === 0 ? (
        <div className="text-center py-10 border border-dashed border-border rounded-xl">
          <Film className="h-8 w-8 text-muted-foreground/40 mx-auto mb-2" />
          <p className="text-sm text-muted-foreground">
            Creá un episodio o mové un proyecto existente a la serie.
          </p>
        </div>
      ) : (
        <div className="space-y-1">
          {episodes.map((episode) => (
            <div
              key={episode.id}
              className="group flex items-center gap-1 rounded-lg border border-transparent px-2 hover:border-border hover:bg-muted/50"
            >
              <button
                onClick={() =>
                  navigate(
                    episode.template
                      ? `/projects/${episode.id}/${episode.current_phase || 'idea'}`
                      : ROUTES.PROJECT(episode.id),
                  )
                }
                className="flex min-w-0 flex-1 items-center gap-3 px-2 py-3 text-left"
              >
                <span className="shrink-0 text-sm font-medium text-indigo-400">
                  Ep. {episode.episode_number}
                </span>
                <span className="flex-1 text-sm text-foreground truncate">{episode.title}</span>
                {!episode.template && episode.framework && (
                  <span className="hidden sm:inline-flex shrink-0 px-2 py-0.5 rounded-md text-[10px] font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">
                    {FRAMEWORK_LABELS[episode.framework]}
                  </span>
                )}
              </button>
              <Button
                variant="ghost"
                size="sm"
                className="gap-1.5"
                disabled={busy}
                title="Devolver a Proyectos"
                aria-label={`Devolver ${episode.title} a Proyectos`}
                onClick={() => {
                  if (
                    window.confirm(
                      `¿Devolver «${episode.title}» a Proyectos? Conserva su guion e historial. Si estaba vinculado al mapa, su plan queda libre.`,
                    )
                  ) {
                    move.mutate({ ids: [episode.id], action: 'detach' });
                  }
                }}
              >
                <FolderOutput className="h-4 w-4" />
                <span className="hidden sm:inline">Devolver a Proyectos</span>
              </Button>
              <Button
                variant="ghost"
                size="icon"
                disabled={busy}
                onClick={() => {
                  if (
                    window.confirm(
                      `¿Eliminar «${episode.title}» y su historial para siempre? Si querés conservarlo, usá Devolver a Proyectos.`,
                    )
                  ) {
                    deleteMutation.mutate(episode.id);
                  }
                }}
                className="shrink-0 hover:!text-destructive"
                aria-label={`Eliminar episodio ${episode.episode_number}`}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          ))}
        </div>
      )}

      {moveOpen && (
        <MoveProjectsModal
          continuityMode={continuityMode}
          nextNumber={nextEpisodeNumber}
          pending={move.isPending}
          error={move.error}
          onClose={() => {
            move.reset();
            setMoveOpen(false);
          }}
          onMove={(ids) => move.mutate({ ids, action: 'attach' })}
        />
      )}
      <CreateEpisodeModal
        showId={showId}
        nextEpisodeNumber={nextEpisodeNumber}
        open={createOpen}
        onOpenChange={setCreateOpen}
      />
    </>
  );
}
