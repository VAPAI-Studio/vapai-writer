import { EditorialPanel } from './EditorialPanel';
import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Loader2 } from 'lucide-react';
import { api } from '../../lib/api';
import type { WorldReference } from '../../types';
import { STORAGE_KEYS } from '../../lib/constants';
import { PhaseNavigation } from './PhaseNavigation';
import type { YoloProgress } from './PhaseNavigation';
import { SubsectionSidebar } from './SubsectionSidebar';
import { ContentArea } from './ContentArea';
import { EpisodeContextPanel } from './EpisodeContextPanel';
import { SeriesNav } from './SeriesNav';
import { SidebarChat } from '../Shared/SidebarChat';
import type { PhaseConfig, SubsectionConfig, YoloEvent } from '../../types/template';

export function ProjectWorkspace() {
  const { projectId, phase, subsectionKey, itemId } = useParams<{
    projectId: string;
    phase?: string;
    subsectionKey?: string;
    itemId?: string;
  }>();
  const navigate = useNavigate();

  const queryClient = useQueryClient();
  const [selectedPhase, setSelectedPhase] = useState<string>(() => {
    if (phase) return phase;
    try {
      const stored = JSON.parse(localStorage.getItem(STORAGE_KEYS.LAST_PHASE) || '{}');
      return stored[projectId!] || 'idea';
    } catch { return 'idea'; }
  });
  const [selectedSubsection, setSelectedSubsection] = useState<string>(() => {
    if (subsectionKey) return subsectionKey;
    try {
      const stored = JSON.parse(localStorage.getItem(STORAGE_KEYS.LAST_SUBSECTION) || '{}');
      return stored[projectId!] || '';
    } catch { return ''; }
  });
  const [isYoloRunning, setIsYoloRunning] = useState(false);
  const [yoloProgress, setYoloProgress] = useState<YoloProgress | null>(null);

  const { data: project, isLoading: projectLoading } = useQuery<any>({
    queryKey: ['project-v2', projectId],
    queryFn: () => api.getProject(projectId!),
    enabled: !!projectId,
  });

  const { data: templateConfig, isLoading: templateLoading } = useQuery({
    queryKey: ['template', project?.template],
    queryFn: () => api.getTemplate(project!.template!),
    enabled: !!project?.template,
  });

  const currentPhase: PhaseConfig | undefined = templateConfig?.phases?.find(
    (p: PhaseConfig) => p.id === selectedPhase
  );

  const currentSubsection: SubsectionConfig | undefined = currentPhase?.subsections?.find(
    (s: SubsectionConfig) => s.key === selectedSubsection
  );

  const visibleSubsections: SubsectionConfig[] =
    currentPhase?.subsections?.filter((s: SubsectionConfig) => !s.hidden) || [];

  useEffect(() => {
    if (currentPhase && visibleSubsections.length > 0 && !selectedSubsection) {
      const firstKey = visibleSubsections[0].key;
      setSelectedSubsection(firstKey);
      try {
        const subs = JSON.parse(localStorage.getItem(STORAGE_KEYS.LAST_SUBSECTION) || '{}');
        subs[projectId!] = firstKey;
        localStorage.setItem(STORAGE_KEYS.LAST_SUBSECTION, JSON.stringify(subs));
      } catch {}
    }
  }, [currentPhase, selectedSubsection, projectId]);

  // Legacy routes / stale localStorage may point at a hidden subsection
  // (e.g. scenes/scene_detail/:itemId) or at a key from another phase —
  // fold them into the visible surface. Without this, single-surface phases
  // would dead-end on "Select a section" with no sidebar to recover from.
  useEffect(() => {
    const unresolvable = !!selectedSubsection && !!currentPhase && !currentSubsection;
    if ((currentSubsection?.hidden || unresolvable) && visibleSubsections.length > 0) {
      const target = visibleSubsections[0].key;
      setSelectedSubsection(target);
      navigate(
        itemId
          ? `/projects/${projectId}/${selectedPhase}/${target}/${itemId}`
          : `/projects/${projectId}/${selectedPhase}/${target}`,
        { replace: true }
      );
    }
  }, [currentSubsection, currentPhase, selectedSubsection, itemId, projectId, selectedPhase]);

  useEffect(() => {
    if (phase && phase !== selectedPhase) setSelectedPhase(phase);
    if (subsectionKey && subsectionKey !== selectedSubsection) setSelectedSubsection(subsectionKey);
  }, [phase, subsectionKey]);

  const handlePhaseChange = (phaseId: string) => {
    setSelectedPhase(phaseId);
    setSelectedSubsection('');
    navigate(`/projects/${projectId}/${phaseId}`);
    try {
      const phases = JSON.parse(localStorage.getItem(STORAGE_KEYS.LAST_PHASE) || '{}');
      phases[projectId!] = phaseId;
      localStorage.setItem(STORAGE_KEYS.LAST_PHASE, JSON.stringify(phases));
    } catch {}
  };

  const handleSubsectionChange = (key: string) => {
    setSelectedSubsection(key);
    navigate(`/projects/${projectId}/${selectedPhase}/${key}`);
    try {
      const subs = JSON.parse(localStorage.getItem(STORAGE_KEYS.LAST_SUBSECTION) || '{}');
      subs[projectId!] = key;
      localStorage.setItem(STORAGE_KEYS.LAST_SUBSECTION, JSON.stringify(subs));
    } catch {}
  };

  const handleYoloFill = useCallback(async () => {
    if (!projectId || isYoloRunning) return;
    setIsYoloRunning(true);
    setYoloProgress(null);

    try {
      await api.yoloFill(projectId, (event: YoloEvent) => {
        if (event.type === 'start') {
          setYoloProgress({ total: event.total || 0, completed: 0, currentName: 'Starting...' });
        } else if (event.type === 'progress') {
          if (event.status === 'running') {
            setYoloProgress(prev => prev ? { ...prev, currentName: event.name || event.key || '' } : null);
          } else if (event.status === 'done' || event.status === 'skipped' || event.status === 'error') {
            setYoloProgress(prev => prev ? { ...prev, completed: (event.index ?? prev.completed) + 1 } : null);
            if (event.status === 'done') {
              queryClient.invalidateQueries({ queryKey: ['subsection-data'] });
              queryClient.invalidateQueries({ queryKey: ['list-items'] });
              queryClient.invalidateQueries({ queryKey: ['phase-data'] });
            }
          }
        } else if (event.type === 'done') {
          setYoloProgress(null);
        }
      });

      // Invalidate all data queries for this phase so UI refreshes
      queryClient.invalidateQueries({ queryKey: ['subsection-data'] });
      queryClient.invalidateQueries({ queryKey: ['list-items'] });
      queryClient.invalidateQueries({ queryKey: ['phase-data'] });
    } catch (err) {
      console.error('YOLO fill failed:', err);
    } finally {
      setIsYoloRunning(false);
      setYoloProgress(null);
    }
  }, [projectId, isYoloRunning, queryClient]);

  if (projectLoading || templateLoading) {
    return (
      <div className="flex items-center justify-center h-[80vh]">
        <div className="flex flex-col items-center gap-3 animate-fade-up">
          <Loader2 className="h-6 w-6 animate-spin text-amber-500/60" />
          <span className="text-sm text-muted-foreground">Loading workspace...</span>
        </div>
      </div>
    );
  }

  if (!project || !templateConfig) {
    return (
      <div className="flex items-center justify-center h-[80vh]">
        <div className="text-center animate-fade-in">
          <p className="text-foreground font-medium mb-1">Project not found</p>
          <p className="text-sm text-muted-foreground">This project may have been deleted.</p>
        </div>
      </div>
    );
  }

  const brief: WorldReference | undefined = project.template_config?.world_brief;
  return (
    <div className="flex flex-col h-[calc(100vh-56px)]">
      {brief && (
        <details className="max-h-[32vh] shrink-0 overflow-auto border-b border-border bg-card px-5 py-2 text-xs">
          <summary className="cursor-pointer break-words font-medium text-amber-400">
            World · {brief.worldId} v{brief.worldVersion} · {brief.pieceId} r{brief.revision} · {brief.locale} · {brief.scope === 'sandbox' ? 'Rehearsal · Studio delivery blocked' : 'Canon · Internal review'}
          </summary>
          <div className="mt-3 space-y-2 break-words text-muted-foreground">
            {brief.sources.map(source => <p key={source.eventId}>{source.eventId} · {source.origin} · {source.reference}</p>)}
            {brief.withhold.length > 0 && <p>Keep out of the script · {brief.withhold.join(', ')}</p>}
            <p className="break-all">{brief.key}</p>
            <p className="break-all">SHA-256 · {project.template_config.world_sha256}</p>
          </div>
        </details>
      )}
      {/* Series navigation — only for episodes (projects with a show_id) */}
      {project?.show_id && (
        <SeriesNav
          showId={project.show_id}
          episodeNumber={project.episode_number ?? null}
          episodeTitle={project.title}
        />
      )}

      {/* Phase Navigation */}
      <PhaseNavigation
        phases={templateConfig.phases}
        currentPhase={selectedPhase}
        onPhaseChange={handlePhaseChange}
        projectTitle={project.title}
        onYoloFill={handleYoloFill}
        isYoloRunning={isYoloRunning}
        yoloProgress={yoloProgress}
      />

      {projectId && <EditorialPanel key={projectId} projectId={projectId} />}
      {/* Episode context — what the bible/prior episodes carry in (episodes only) */}
      {projectId && <EpisodeContextPanel projectId={projectId} />}

      <div className="flex flex-1 overflow-hidden">
        {/* Subsection Sidebar — omitted when the phase has a single surface */}
        {currentPhase && visibleSubsections.length > 1 && (
          <SubsectionSidebar
            subsections={visibleSubsections}
            currentSubsection={selectedSubsection}
            onSubsectionChange={handleSubsectionChange}
          />
        )}

        {/* Main Content Area */}
        <div className="flex-1 overflow-auto bg-background">
          {currentSubsection && projectId ? (
            <ContentArea
              subsection={currentSubsection}
              projectId={projectId}
              phase={selectedPhase}
              templateConfig={templateConfig}
              itemId={itemId}
              onNavigateTo={handleSubsectionChange}
            />
          ) : (
            <div className="flex items-center justify-center h-full">
              <p className="text-muted-foreground text-sm">Select a section to get started</p>
            </div>
          )}
        </div>

        {/* Chat Sidebar — always visible */}
        {projectId && selectedSubsection && (
          <SidebarChat
            projectId={projectId}
            phase={selectedPhase}
            subsectionKey={selectedSubsection}
            contextItemId={itemId}
            subsection={currentSubsection}
          />
        )}
      </div>
    </div>
  );
}
