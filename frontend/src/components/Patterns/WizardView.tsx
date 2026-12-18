import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Loader2, Wand2, CheckCircle2, AlertCircle, Sparkles, Check, CheckSquare, Square, Info, Upload } from 'lucide-react';
import { api } from '../../lib/api';
import { QUERY_KEYS, DEBOUNCE_DELAY } from '../../lib/constants';
import { ActionMap, type Plan } from '../Workspace/Rehearsals';
import { FieldRenderer } from '../Shared/FieldRenderer';
import type { SubsectionConfig, TemplateConfig, ListItemResponse } from '../../types/template';

interface WizardViewProps {
  subsection: SubsectionConfig;
  projectId: string;
  phase: string;
  phaseData: any;
  templateConfig: TemplateConfig;
  withChat?: boolean;
  isImport?: boolean;
  onApplySuccess?: (key: string) => void;
}

export function WizardView({ subsection, projectId, phase, phaseData, templateConfig, withChat, isImport, onApplySuccess }: WizardViewProps) {
  const queryClient = useQueryClient();
  const wizardConfig = subsection.wizard_config;
  const approaches = wizardConfig?.approaches || [];
  const countOptions = wizardConfig?.count_options || [];
  const readinessChecks = wizardConfig?.readiness_checks || [];
  const maxSelectable = wizardConfig?.episode_selector_max || 10;

  const [selectedApproach, setSelectedApproach] = useState(approaches[0]?.key || '');
  const [selectedCount, setSelectedCount] = useState<string | number>(wizardConfig?.default_count || countOptions[0]?.value || '');
  const [selectedItemIds, setSelectedItemIds] = useState<Set<string>>(new Set());
  const [customGuidance, setCustomGuidance] = useState('');
  // Craft doctrine from the user's processed books; per-run toggle so the user
  // can compare generations with/without it (visibility-first evaluation).
  const [useDoctrine, setUseDoctrine] = useState(true);
  const [wizardRunId, setWizardRunId] = useState<string | null>(null);
  const [formData, setFormData] = useState<Record<string, string>>({});
  const [saveTimer, setSaveTimer] = useState<ReturnType<typeof setTimeout> | null>(null);

  // Sync form data from phaseData (including AI action mode updates)
  useEffect(() => {
    if (phaseData?.content) {
      setFormData(phaseData.content as Record<string, string>);
    }
  }, [phaseData]);

  const fieldSaveMutation = useMutation({
    mutationFn: (content: Record<string, string>) =>
      api.updateSubsectionData(projectId, phase, subsection.key, content),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.SUBSECTION_DATA(projectId, phase, subsection.key) });
    },
  });

  const handleFieldChange = useCallback((key: string, value: string) => {
    setFormData(prev => {
      const updated = { ...prev, [key]: value };
      if (saveTimer) clearTimeout(saveTimer);
      const timer = setTimeout(() => {
        fieldSaveMutation.mutate(updated);
      }, DEBOUNCE_DELAY * 3);
      setSaveTimer(timer);
      return updated;
    });
  }, [saveTimer, fieldSaveMutation, projectId, phase, subsection.key]);

  const { data: readiness } = useQuery({
    queryKey: QUERY_KEYS.READINESS(projectId, phase),
    queryFn: () => api.getReadiness(projectId, phase),
    enabled: readinessChecks.length > 0,
  });

  const { data: wizardRun } = useQuery({
    queryKey: QUERY_KEYS.WIZARD_RUN(wizardRunId || ''),
    queryFn: () => api.getWizardRun(wizardRunId!),
    enabled: !!wizardRunId,
    refetchInterval: (query) => {
      const data = query.state.data;
      return data && (data.status === 'completed' || data.status === 'failed') ? false : 2000;
    },
  });

  // ── Fetch Idea phase runtime_target ──────────────────────────────────
  const ideaSubsectionKey = useMemo(() => {
    if (!templateConfig) return null;
    for (const p of templateConfig.phases) {
      if (p.id === 'idea') {
        for (const sub of p.subsections) {
          if (sub.key === 'idea_wizard') return { phase: p.id, key: sub.key };
        }
      }
    }
    return null;
  }, [templateConfig]);

  const { data: ideaPhaseData } = useQuery({
    queryKey: QUERY_KEYS.SUBSECTION_DATA(projectId, ideaSubsectionKey?.phase || '', ideaSubsectionKey?.key || ''),
    queryFn: () => api.getSubsectionData(projectId, ideaSubsectionKey!.phase, ideaSubsectionKey!.key),
    enabled: !!ideaSubsectionKey,
  });

  const runtimeTarget = (ideaPhaseData?.content as Record<string, string>)?.runtime_target || '';

  // ── Episode/Scene selector: find source list ──────────────────────────
  const sourceList = useMemo(() => {
    if (!wizardConfig?.episode_selector || !templateConfig) return null;
    // Search all phases for an ordered_list subsection
    for (const p of templateConfig.phases) {
      for (const sub of p.subsections) {
        if (sub.ui_pattern === 'ordered_list') {
          return { phase: p.id, subsectionKey: sub.key, itemLabel: sub.list_config?.item_type || 'item' };
        }
      }
    }
    return null;
  }, [wizardConfig?.episode_selector, templateConfig]);

  // Fetch the PhaseData record for the source list (to get its id)
  const { data: sourcePhaseData } = useQuery({
    queryKey: QUERY_KEYS.SUBSECTION_DATA(projectId, sourceList?.phase || '', sourceList?.subsectionKey || ''),
    queryFn: () => api.getSubsectionData(projectId, sourceList!.phase, sourceList!.subsectionKey),
    enabled: !!sourceList,
  });

  // Fetch the actual list items
  const { data: sourceItems = [], isLoading: itemsLoading } = useQuery({
    queryKey: QUERY_KEYS.LIST_ITEMS(sourcePhaseData?.id || ''),
    queryFn: () => api.getListItems(sourcePhaseData!.id),
    enabled: !!sourcePhaseData?.id,
  });

  const toggleItem = (id: string) => {
    setSelectedItemIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else if (next.size < maxSelectable) {
        next.add(id);
      }
      return next;
    });
  };

  const toggleAll = () => {
    if (selectedItemIds.size === Math.min(sourceItems.length, maxSelectable)) {
      setSelectedItemIds(new Set());
    } else {
      setSelectedItemIds(new Set(sourceItems.slice(0, maxSelectable).map(i => i.id)));
    }
  };

  // ── File import (PDF/TXT → screenplay editor) ─────────────────────────
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const fileImportMutation = useMutation({
    mutationFn: (file: File) => api.importScreenplayFile(projectId, file),
    onSuccess: () => {
      queryClient.invalidateQueries({queryKey:['editorial',projectId]});
      queryClient.invalidateQueries({
        queryKey: QUERY_KEYS.SUBSECTION_DATA(projectId, 'write', 'screenplay_editor'),
      });
    },
  });

  const handleFileSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) fileImportMutation.mutate(file);
    e.target.value = '';
  };

  // ── Mutations ─────────────────────────────────────────────────────────
  const [runError, setRunError] = useState<string | null>(null);

  const runMutation = useMutation({
    mutationFn: () => {
      // Build episodes array from selected items
      const selectedEpisodes = sourceItems
        .filter(item => selectedItemIds.has(item.id))
        .map(item => item.content);

      const payload = {
        project_id: projectId,
        wizard_type: subsection.key,
        phase,
        config: {
          approach: selectedApproach,
          count: selectedCount,
          episodes: selectedEpisodes,
          source_ids: sourceItems.filter(item => selectedItemIds.has(item.id)).map(item => item.id),
          runtime_target: runtimeTarget,
          custom_guidance: customGuidance,
          use_doctrine: useDoctrine,
          ...formData,
        },
      };
      console.log('[WizardView] runWizard payload:', JSON.stringify(payload, null, 2));
      return api.runWizard(payload);
    },
    onSuccess: (data) => {
      console.log('[WizardView] runWizard SUCCESS:', JSON.stringify(data, null, 2));
      setRunError(null);
      setWizardRunId(data.id);
    },
    onError: (err: Error) => {
      console.error('[WizardView] runWizard ERROR:', err.message, err);
      setRunError(err.message === 'Request timeout'
        ? 'Generation timed out. Try again — generating multiple screenplays may take up to 5 minutes.'
        : `Generation failed: ${err.message}`
      );
    },
  });

  const partial = Boolean((wizardRun?.result as any)?.screenplays?.some((s:any)=>s.error));
  const ending = (wizardRun?.result as any)?._meta?.rubric_scores?.find(
    (item: { closure_note?: string }) => Boolean(item.closure_note)
  );
  type ActionCheck = {
    label: string; status: 'gap' | 'earned'; anchor: string; cause: string; note: string;
  };
  type SceneReading = {
    episode_index: number;
    action_checks?: Record<string, ActionCheck>;
    rewrote_axes?: string[];
    kept_original?: boolean;
  };
  const readings: SceneReading[] = (wizardRun?.result as any)?._meta?.rubric_scores ?? [];
  const retryMutation = useMutation({
    mutationFn: () => api.retryFailed(wizardRunId!),
    onSuccess: () => queryClient.invalidateQueries({queryKey:QUERY_KEYS.WIZARD_RUN(wizardRunId!)}),
  });
  const applyMutation = useMutation({
    mutationFn: () => api.applyWizardResults(wizardRunId!,partial),
    onSuccess: () => {
      setWizardRunId(null);
      // Applied wizard results land as ListItems (e.g. scenes) — refresh any
      // mounted list so surfaces like SceneWorkspaceView pick them up live.
      queryClient.invalidateQueries({ queryKey: ['list-items'] });
      queryClient.invalidateQueries({queryKey:['editorial',projectId]});
      queryClient.invalidateQueries({queryKey:QUERY_KEYS.SUBSECTION_DATA(projectId,'write','screenplay_editor')});
      if (subsection.key === 'script_writer_wizard') {
        onApplySuccess?.('screenplay_editor');
      }
    },
  });

  const isRunning = wizardRun?.status === 'pending' || wizardRun?.status === 'running';
  const isCompleted = wizardRun?.status === 'completed';
  const isFailed = wizardRun?.status === 'failed';

  // Disable generate if episode selector is active but nothing selected
  const needsEpisodes = wizardConfig?.episode_selector && sourceList;
  const canGenerate = !needsEpisodes || selectedItemIds.size > 0;
  const generateLabel = wizardConfig?.generate_button || 'Generate';

  return (
    <div className="p-8 max-w-2xl mx-auto animate-fade-in">
      {/* Header */}
      <div className="mb-8">
        <h2 className="font-display text-2xl font-semibold text-foreground">{subsection.name}</h2>
        {subsection.description && (
          <p className="mt-2 text-sm text-muted-foreground leading-relaxed">{subsection.description}</p>
        )}
      </div>

      {/* Import: upload a screenplay file (PDF/TXT) straight to the editor */}
      {isImport && (
        <div className="mb-6">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt"
            onChange={handleFileSelected}
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={fileImportMutation.isPending}
            className="w-full border border-dashed border-border rounded-xl p-6 flex flex-col items-center gap-2 text-muted-foreground hover:border-amber-500/40 hover:text-foreground transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {fileImportMutation.isPending ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                <span className="text-sm">Importing screenplay...</span>
              </>
            ) : (
              <>
                <Upload className="h-5 w-5" />
                <span className="text-sm font-medium">Upload screenplay (.pdf or .txt)</span>
                <span className="text-xs text-muted-foreground/70">
                  Scenes are split by INT./EXT. sluglines and saved to the Screenplay Editor
                </span>
              </>
            )}
          </button>

          {fileImportMutation.isSuccess && fileImportMutation.data && (
            <div className="mt-3 bg-card border border-emerald-500/20 rounded-xl p-4 animate-fade-up">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-sm font-medium text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                  Imported {fileImportMutation.data.scene_count} scene(s)
                </span>
                <button
                  onClick={() => navigate(`/projects/${projectId}/write/screenplay_editor`)}
                  className="px-4 py-1.5 text-xs font-medium bg-emerald-500 text-emerald-950 rounded-lg hover:bg-emerald-400 transition-colors"
                >
                  Open Screenplay Editor
                </button>
              </div>
            </div>
          )}

          {fileImportMutation.isError && (
            <div className="mt-3 bg-destructive/5 border border-destructive/20 rounded-xl p-4 animate-fade-up">
              <span className="flex items-center gap-2 text-sm text-destructive">
                <AlertCircle className="h-4 w-4 flex-shrink-0" />
                {(fileImportMutation.error as Error).message}
              </span>
            </div>
          )}

          <div className="flex items-center gap-3 my-6">
            <div className="flex-1 h-px bg-border" />
            <span className="text-xs text-muted-foreground/60 uppercase tracking-wider">or paste below</span>
            <div className="flex-1 h-px bg-border" />
          </div>
        </div>
      )}

      {/* Import fields */}
      {isImport && subsection.fields && (
        <div className="space-y-4 mb-6">
          {subsection.fields.map((field) => (
            <FieldRenderer
              key={field.key}
              field={field}
              value={customGuidance}
              onChange={(_, val) => setCustomGuidance(val)}
            />
          ))}
        </div>
      )}

      {/* Readiness Panel */}
      {readinessChecks.length > 0 && (
        <div className="bg-card border border-border rounded-xl p-5 mb-6">
          <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-4">Readiness</h3>
          <div className="space-y-3">
            {readinessChecks.map((check) => {
              const score = readiness?.[`${check.phase}.${check.subsection_key}`] || 0;
              const total = check.field_count;
              const pct = total > 0 ? Math.round((score / total) * 100) : 0;

              return (
                <div key={check.label}>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-muted-foreground">{check.label}</span>
                    <span className={`font-mono ${pct >= 75 ? 'text-emerald-400' : pct >= 40 ? 'text-amber-400' : 'text-muted-foreground'}`}>
                      {score}/{total}
                    </span>
                  </div>
                  <div className="h-1 bg-muted rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${
                        pct >= 75 ? 'bg-emerald-500' : pct >= 40 ? 'bg-amber-500' : 'bg-muted-foreground/30'
                      }`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Approach Selector */}
      {approaches.length > 0 && (
        <div className="mb-6">
          <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">Approach</h3>
          <div className="space-y-2">
            {approaches.map((approach) => {
              const isSelected = selectedApproach === approach.key;
              return (
                <button
                  key={approach.key}
                  onClick={() => setSelectedApproach(approach.key)}
                  className={`
                    w-full text-left p-4 rounded-xl border transition-all duration-200
                    ${isSelected
                      ? 'border-amber-500/30 bg-amber-500/5 glow-amber'
                      : 'border-border bg-card/50 hover:bg-card hover:border-muted-foreground/20'
                    }
                  `}
                >
                  <div className="flex items-center gap-3">
                    <div className={`w-3 h-3 rounded-full border-2 flex-shrink-0 transition-colors ${
                      isSelected ? 'border-amber-500 bg-amber-500' : 'border-muted-foreground/40'
                    }`}>
                      {isSelected && <div className="w-full h-full rounded-full bg-amber-500" />}
                    </div>
                    <div>
                      <div className="text-sm font-medium text-foreground">{approach.name}</div>
                      <div className="text-xs text-muted-foreground mt-0.5">{approach.description}</div>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Count Selector */}
      {countOptions.length > 0 && (
        <div className="mb-6">
          <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">Scene Count</h3>
          <div className="flex gap-2 flex-wrap">
            {countOptions.map((option) => {
              const optionValue = typeof option === 'object' ? option.value : option;
              const optionLabel = typeof option === 'object' ? option.label : option;
              return (
                <button
                  key={optionValue}
                  onClick={() => setSelectedCount(optionValue)}
                  className={`
                    px-4 py-2 text-sm rounded-lg transition-all duration-200
                    ${selectedCount === optionValue
                      ? 'bg-amber-500 text-amber-950 font-semibold shadow-md shadow-amber-900/20'
                      : 'bg-card text-muted-foreground border border-border hover:border-muted-foreground/30 hover:text-foreground'
                    }
                  `}
                >
                  {optionLabel}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Runtime Target from Idea Phase */}
      {runtimeTarget && (
        <div className="mb-6 bg-card border border-amber-500/15 rounded-xl p-4 flex items-start gap-3">
          <Info className="h-4 w-4 text-amber-400 flex-shrink-0 mt-0.5" />
          <div>
            <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-1">
              Target Runtime
              <span className="text-muted-foreground/60 font-normal normal-case tracking-normal ml-1">(from Idea)</span>
            </h3>
            <p className="text-sm text-foreground">{runtimeTarget}</p>
          </div>
        </div>
      )}

      {/* Episode/Scene Selector with per-scene durations */}
      {needsEpisodes && (
        <div className="mb-6">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Select {sourceList.itemLabel.replace('_', ' ')}s
              {selectedItemIds.size > 0 && (
                <span className="ml-2 text-amber-400 normal-case tracking-normal">
                  ({selectedItemIds.size}/{Math.min(sourceItems.length, maxSelectable)})
                </span>
              )}
            </h3>
            {sourceItems.length > 0 && (
              <button
                onClick={toggleAll}
                className="text-xs text-amber-400 hover:text-amber-300 transition-colors"
              >
                {selectedItemIds.size === Math.min(sourceItems.length, maxSelectable) ? 'Deselect All' : 'Select All'}
              </button>
            )}
          </div>

          {itemsLoading ? (
            <div className="flex items-center gap-2 p-4 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading items...
            </div>
          ) : sourceItems.length === 0 ? (
            <div className="border border-dashed border-border rounded-xl p-6 text-center">
              <p className="text-sm text-muted-foreground">
                No {sourceList.itemLabel.replace('_', ' ')}s found. Create them first using the{' '}
                {sourceList.itemLabel === 'scene' ? 'Scene' : 'Episode'} Wizard.
              </p>
            </div>
          ) : (
            <div className="space-y-1 max-h-80 overflow-y-auto rounded-xl border border-border">
              {sourceItems.map((item: ListItemResponse, index: number) => {
                const isSelected = selectedItemIds.has(item.id);
                const summary = (item.content as Record<string, string>).summary || `${sourceList.itemLabel} ${index + 1}`;
                const atLimit = selectedItemIds.size >= maxSelectable && !isSelected;

                return (
                  <button
                    key={item.id}
                    onClick={() => toggleItem(item.id)}
                    disabled={atLimit}
                    className={`
                      w-full text-left flex items-center gap-3 px-4 py-2.5 text-sm transition-colors
                      ${isSelected
                        ? 'bg-amber-500/10 text-foreground'
                        : atLimit
                          ? 'opacity-40 cursor-not-allowed text-muted-foreground'
                          : 'hover:bg-muted/30 text-muted-foreground hover:text-foreground'
                      }
                    `}
                  >
                    {isSelected
                      ? <CheckSquare className="h-4 w-4 text-amber-400 flex-shrink-0" />
                      : <Square className="h-4 w-4 flex-shrink-0" />
                    }
                    <span className="text-xs font-mono text-muted-foreground/60 w-5">{index + 1}</span>
                    <span className="truncate">{summary}</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Custom Guidance */}
      {!isImport && (
        <div className="mb-8">
          <label className="block text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2">
            Custom Guidance
            <span className="text-muted-foreground/60 font-normal normal-case tracking-normal ml-1">(optional)</span>
          </label>
          <textarea
            value={customGuidance}
            onChange={(e) => setCustomGuidance(e.target.value)}
            placeholder="Any additional direction for the AI..."
            rows={3}
            className="w-full bg-input border border-border rounded-xl px-3.5 py-2.5 text-sm text-foreground placeholder:text-muted-foreground/50 focus:outline-none focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500/30 resize-y transition-all"
          />
          {subsection.key === 'script_writer_wizard' && (
            <label className="flex items-center gap-2 mt-3 text-xs text-muted-foreground cursor-pointer select-none">
              <input
                type="checkbox"
                checked={useDoctrine}
                onChange={(e) => setUseDoctrine(e.target.checked)}
                className="rounded border-border accent-amber-500"
              />
              Usar doctrina de mis libros
              <span className="text-muted-foreground/60">— desactivalo para comparar el resultado sin ella</span>
            </label>
          )}
        </div>
      )}

      {/* Wizard with chat fields */}
      {withChat && subsection.fields && (
        <div className="space-y-4 border-t border-border pt-6 mb-8">
          {subsection.fields.map((field) => (
            <FieldRenderer
              key={field.key}
              field={field}
              value={formData[field.key] || ''}
              onChange={handleFieldChange}
            />
          ))}
          {/* Save status */}
          <div className="flex justify-end">
            <div className="flex items-center gap-1.5 text-xs">
              {fieldSaveMutation.isPending && <span className="text-muted-foreground animate-pulse-warm">Saving...</span>}
              {fieldSaveMutation.isSuccess && (
                <span className="flex items-center gap-1 text-emerald-400"><Check className="h-3 w-3" /> Saved</span>
              )}
              {fieldSaveMutation.isError && (
                <span className="flex items-center gap-1 text-destructive"><AlertCircle className="h-3 w-3" /> Failed</span>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Generate Button - only show for non-chat wizards or import mode */}
      {(isImport || !withChat) && (
        <button
          onClick={() => runMutation.mutate()}
          disabled={runMutation.isPending || isRunning || !canGenerate}
          className="w-full py-3.5 bg-gradient-to-r from-amber-500 to-amber-600 text-amber-950 font-semibold rounded-xl shadow-lg shadow-amber-900/20 hover:from-amber-400 hover:to-amber-500 transition-all duration-200 disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none"
        >
          {runMutation.isPending || isRunning ? (
            <span className="flex items-center justify-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin" />
              Generating...
            </span>
          ) : isImport ? (
            <span className="flex items-center justify-center gap-2">
              <Sparkles className="h-4 w-4" />
              Import & Align
            </span>
          ) : (
            <span className="flex items-center justify-center gap-2">
              <Wand2 className="h-4 w-4" />
              {generateLabel}
            </span>
          )}
        </button>
      )}

      {/* Run error (timeout, network, etc.) */}
      {runError && (
        <div className="mt-4 bg-destructive/5 border border-destructive/20 rounded-xl p-4 animate-fade-up">
          <span className="flex items-center gap-2 text-sm text-destructive">
            <AlertCircle className="h-4 w-4 flex-shrink-0" />
            {runError}
          </span>
        </div>
      )}

      {applyMutation.isError && <p role="alert" className="mt-3 text-red-300">{applyMutation.error.message}</p>}
      {retryMutation.isError && <p role="alert" className="text-red-300">{retryMutation.error.message}</p>}
      {partial && <button className="p-3 text-amber-300" disabled={retryMutation.isPending||applyMutation.isPending} onClick={()=>retryMutation.mutate()}>
        {retryMutation.isPending?'Reintentando…':'Reintentar solo escenas fallidas'}</button>}
      {/* Results */}
      {isCompleted && wizardRun && (
        <div className="mt-6 bg-card border border-emerald-500/20 rounded-xl p-5 animate-fade-up">
          <div className="flex items-center justify-between mb-3">
            <span className="flex items-center gap-2 text-sm font-medium text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
              {(wizardRun.result as any)?.screenplays?.some((s:any)=>s.error) ? "Hay escenas pendientes" : "Generación terminada"}
            </span>
            <button
              onClick={() => applyMutation.mutate()}
              disabled={applyMutation.isPending || retryMutation.isPending}
              className="px-4 py-1.5 text-xs font-medium bg-emerald-500 text-emerald-950 rounded-lg hover:bg-emerald-400 transition-colors disabled:opacity-50"
            >
              {applyMutation.isPending ? 'Aplicando…' : partial ? 'Aplicar solo las escenas válidas' : 'Aplicar propuesta'}
            </button>
          </div>
          {(() => {
            const meta = (wizardRun.result as any)?._meta;
            if (!meta) return null;
            const doctrine = (meta.doctrine_used ?? []) as { name: string; source: string }[];
            const agents = (meta.agents_consulted ?? []) as { name?: string }[];
            if (doctrine.length === 0 && agents.length === 0) return null;
            return (
              <div className="mb-3 space-y-1.5 text-[11px] text-muted-foreground border-b border-border/40 pb-3">
                {doctrine.length > 0 && (
                  <p>
                    <span className="text-amber-400/80">📚 Fichas enviadas al modelo ·</span>{' '}
                    {doctrine.map((d) => `${d.name} (${d.source})`).join(' · ')}
                  </p>
                )}
                {doctrine.length === 0 && (
                  <p className="text-muted-foreground/60">📚 Generado sin doctrina de libros.</p>
                )}
                {agents.length > 0 && (
                  <p>
                    <span className="text-indigo-300/80">🤖 Revisado por:</span>{' '}
                    {agents.map((a) => a.name ?? '?').join(', ')}
                    {meta.review_applied ? ' — el review ajustó el resultado' : ' — sin cambios del review'}
                  </p>
                )}
              </div>
            );
          })()}
          {Array.isArray((wizardRun.result as any)?.screenplays) ? <div className="space-y-3">
             {((wizardRun.result as any).rehearsals || []).map((entry:{number:number;plan:Plan|null}) =>
              <details key={entry.number} className="border-l border-amber-500/60 pl-3 text-sm">
                <summary className="cursor-pointer">Ensayo previo · Escena {entry.number}</summary>
                {entry.plan ? <ActionMap plan={entry.plan}/> : <p>Se escribió sin mapa porque la simulación no pasó los controles.</p>}
              </details>)}
            {ending && !partial && (
              <div className="border-l-2 border-amber-500/60 pl-3 text-sm">
                <p className="font-medium">Cierre del primer borrador</p>
                <p className="mt-1 text-muted-foreground">{ending.closure_note}</p>
                {ending.rewrote_axes?.includes('closure') && (
                  <p className="mt-1 text-xs">La versión de abajo incluye una reescritura del cierre.</p>
                )}
              </div>
            )}
            {((wizardRun.result as any).final_checks || []).map((warning:string) =>
              <p key={warning} className="text-xs text-amber-300">{warning}</p>)}
            {readings.filter(r => r.action_checks).map(r => (
              <details key={r.episode_index} className="rounded-md border border-border p-3 text-sm">
                <summary className="cursor-pointer">
                  Acción del primer borrador · Escena {r.episode_index + 1}
                  {Object.values(r.action_checks!).some(c => c.status === 'gap') && ' · Para revisar'}
                </summary>
                {Object.entries(r.action_checks!).map(([key, check]) => (
                  <div key={key} className="mt-3 space-y-1 border-l-2 border-border pl-3">
                    <strong>{check.label}{check.status === 'gap' && ' · Para revisar'}</strong>
                    <blockquote className="text-muted-foreground">
                      {check.cause && <>«{check.cause}» → </>}«{check.anchor}»
                    </blockquote>
                    <p>{check.note}</p>
                    {r.rewrote_axes?.includes(key) && <p className="text-xs">Se reescribió este punto.</p>}
                  </div>
                ))}
                {r.kept_original && (
                  <p className="mt-2 text-xs">Se conservó el borrador al no poder confirmar la mejora.</p>
                )}
              </details>
            ))}
            {(wizardRun.result as any).screenplays.map((s:any, i:number) => <details className="border-t border-border pt-2" key={i}>
              <summary className="cursor-pointer text-sm">{i+1} · {s.title}{s.error ? ' · Pendiente' : ''}</summary>
              <pre className="mt-2 whitespace-pre-wrap font-screenplay text-xs leading-relaxed">{s.error ? 'No se pudo generar esta escena.' : s.content}</pre>
            </details>)}
            <details><summary className="cursor-pointer text-xs text-muted-foreground">Diagnóstico inicial y registro técnico</summary>
              <pre className="max-h-48 overflow-auto whitespace-pre-wrap text-xs">{JSON.stringify((wizardRun.result as any)._meta,null,2)}</pre>
            </details>
          </div> : <pre className="text-xs text-muted-foreground max-h-48 overflow-y-auto whitespace-pre-wrap font-screenplay leading-relaxed">
            {JSON.stringify(wizardRun.result, null, 2)}
          </pre>}
        </div>
      )}

      {isFailed && wizardRun && (
        <div className="mt-6 bg-destructive/5 border border-destructive/20 rounded-xl p-5 animate-fade-up">
          <span className="flex items-center gap-2 text-sm font-medium text-destructive mb-1">
            <AlertCircle className="h-4 w-4" />
            Generation Failed
          </span>
          <p className="text-sm text-destructive/80">{wizardRun.error_message || 'An error occurred'}</p>
        </div>
      )}
    </div>
  );
}
