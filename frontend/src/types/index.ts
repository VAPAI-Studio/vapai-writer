// frontend/src/types/index.ts

export enum SectionType {
  INCITING_INCIDENT = "inciting_incident",
  PLOT_POINT_1 = "plot_point_1",
  MIDPOINT = "midpoint",
  PLOT_POINT_2 = "plot_point_2",
  CLIMAX = "climax",
  RESOLUTION = "resolution"
}

export enum ChecklistStatus {
  PENDING = "pending",
  COMPLETE = "complete"
}

export enum Framework {
  THREE_ACT = "three_act",
  SAVE_THE_CAT = "save_the_cat",
  HERO_JOURNEY = "hero_journey"
}

export interface ChecklistItem {
  id: string;
  section_id: string;
  prompt: string;
  answer: string;
  status: ChecklistStatus;
  order: number;
}

export interface AIFeedback {
  issues: string[];
  suggestions: string[];
}

export interface Section {
  id: string;
  project_id: string;
  type: SectionType;
  user_notes: string;
  ai_suggestions: AIFeedback;
  updated_at: string | null;
  checklist_items: ChecklistItem[];
}

export interface WorldReference {
  worldId: string;
  worldVersion: number;
  pieceId: string;
  revision: number;
  scope: 'sandbox' | 'canon';
  locale: string;
  key: string;
  sources: { eventId: string; origin: string; reference: string }[];
  withhold: string[];
}

export interface Project {
  id: string;
  template?: string | null;
  current_phase?: string | null;
  template_config?: { world_brief?: WorldReference; world_sha256?: string };
  owner_id: string;
  title: string;
  framework: Framework;
  storyboard_style?: string | null;
  created_at: string;
  updated_at: string | null;
  show_id?: string | null;
  episode_number?: number | null;
  sections: Section[];
}

export interface User {
  id: string;
  email: string;
  display_name: string | null;
  created_at: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  display_name?: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}

export interface UserUpdate {
  display_name?: string;
}

export interface ReviewRequest {
  section_id: string;
  text: string;
  framework: Framework;
}

export interface ReviewResponse {
  issues: string[];
  suggestions: string[];
}

// ============================================================
// Book types
// ============================================================

export type BookStatus = 'pending' | 'extracting' | 'analyzing' | 'embedding' | 'completed' | 'failed' | 'paused';

export interface Book {
  active?: boolean;
  index_entries?: number;
  id: string;
  title: string;
  author: string | null;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  status: BookStatus;
  processing_step: string | null;
  processing_error: string | null;
  progress: number;
  chapters_total: number;
  chapters_processed: number;
  total_chunks: number;
  total_concepts: number;
  uploaded_at: string;
  processed_at: string | null;
}

export interface Concept {
  id: string;
  name: string;
  definition: string;
  chapter_source: string | null;
  page_range: string | null;
  examples: Array<{ film: string; description: string; page?: string | null }>;
  actionable_questions: string[];
  section_relevance: Record<string, number>;
  tags: string[];
}

// ============================================================
// Agent types
// ============================================================

export type AgentType = 'book_based' | 'tag_based' | 'orchestrator';

export interface Agent {
  id: string;
  name: string;
  description: string | null;
  personality: string | null;
  color: string;
  icon: string;
  is_active: boolean;
  is_default: boolean;
  agent_type: AgentType;
  tags_filter: string[];
  created_at: string;
  book_count: number;
}

// ============================================================
// Chat types
// ============================================================

export interface ChatSession {
  id: string;
  agent_id: string;
  project_id: string;
  title: string | null;
  agent_name?: string;
  agent_color?: string;
  agent_icon?: string;
  created_at: string;
  updated_at: string | null;
}

export interface BookReference {
  concept_name?: string;
  book_title?: string;
  chapter?: string;
  page?: string;
}

export interface ConsultedAgent {
  agent_id: string;
  name: string;
  color: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  message_type: 'chat' | 'review' | 'system';
  book_references: BookReference[];
  consulted_agents: ConsultedAgent[];
  created_at: string;
}

// ============================================================
// Multi-agent review types
// ============================================================

export interface AgentReviewResult {
  agent_id: string;
  agent_name: string;
  agent_color: string;
  agent_icon: string;
  issues: string[];
  suggestions: string[];
  book_references: BookReference[];
  status: 'completed' | 'error';
  error?: string;
}

// ============================================================
// Pipeline Map types (Phase 7)
// ============================================================

export interface PipelineMapEntry {
  id: string;
  owner_id: string;
  agent_id: string;
  phase: string;
  subsection_key: string;
  confidence: number;
  rationale: string | null;
  pipeline_dirty: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface PipelineMapResponse {
  owner_id: string;
  entries: PipelineMapEntry[];
  total_mappings: number;
}

// Re-export template types
export * from './template';

// ============================================================
// Snippet Manager (Phase 2)
// ============================================================

export interface Snippet {
  id: string;
  book_id: string;
  chapter_title: string | null;
  page_number: number | null;
  content: string;
  justification: string | null;
  concept_ids: string[];
  concept_names: string[];
  token_count: number;
  is_deleted: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface SnippetListResponse {
  items: Snippet[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
  book_status: string;
}

// ============================================================
// Breakdown types (v2.0 — Phase 13)
// ============================================================

export type BreakdownCategory = 'character' | 'location' | 'prop' | 'wardrobe' | 'vehicle' | 'set_dressing' | 'animal' | 'sfx' | 'makeup_hair' | 'extras';

export interface SceneLink {
  id: string;
  scene_item_id: string;
  context: string;
  source: 'ai' | 'user';
  scene_title?: string;
}

export interface BreakdownElement {
  id: string;
  project_id: string;
  category: BreakdownCategory;
  name: string;
  description: string;
  metadata: Record<string, unknown>;
  source: 'ai' | 'user';
  user_modified: boolean;
  is_deleted: boolean;
  sort_order: number;
  scene_links: SceneLink[];
  synced_to_characters: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface BreakdownRun {
  id: string;
  project_id: string;
  status: string;
  config: Record<string, unknown>;
  result_summary: Record<string, unknown>;
  elements_created: number;
  elements_updated: number;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface BreakdownSummary {
  project_id: string;
  is_stale: boolean;
  total_elements: number;
  counts_by_category: Record<BreakdownCategory, number>;
  last_run: BreakdownRun | null;
}

export interface BreakdownElementCreate {
  category: BreakdownCategory;
  name: string;
  description: string;
}

export interface BreakdownElementUpdate {
  name?: string;
  description?: string;
  metadata?: Record<string, unknown>;
}

export interface ExtendedFieldDef {
  key: string;
  label: string;
  type: 'text' | 'textarea';
}

// ============================================================
// Shot types (v3.0 — Phase 20)
// ============================================================

export interface ShotFields {
  shot_size?: string;
  camera_angle?: string;
  camera_movement?: string;
  lens?: string;
  description?: string;
  action?: string;
  dialogue?: string;
  sound?: string;
  characters?: string;
  environment?: string;
  props?: string;
  equipment?: string;
  notes?: string;
}

export interface Shot {
  id: string;
  project_id: string;
  scene_item_id: string | null;
  shot_number: number;
  script_text: string;
  script_range: Record<string, unknown>;
  fields: ShotFields;
  sort_order: number;
  source: 'user' | 'ai';
  ai_generated: boolean;
  user_modified: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface ShotCreate {
  scene_item_id?: string | null;
  shot_number?: number;
  script_text?: string;
  fields?: Partial<ShotFields>;
  sort_order?: number;
  source?: 'user' | 'ai';
}

export interface ShotUpdate {
  scene_item_id?: string | null;
  shot_number?: number;
  script_text?: string;
  fields?: Partial<ShotFields>;
  sort_order?: number;
}

// ============================================================
// Asset Media types (v3.0 — Phase 23)
// ============================================================

export interface AssetMedia {
  id: string;
  project_id: string;
  element_id: string | null;
  shot_id: string | null;
  file_type: 'image' | 'audio';
  file_path: string;
  thumbnail_path: string | null;
  original_filename: string;
  file_size_bytes: number;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string | null;
}

// ============================================================
// Breakdown Chat types (v3.0 — Phase 24)
// ============================================================

export interface BreakdownChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
  shot_action?: ShotAction | null;
}

export interface ShotAction {
  type: 'create' | 'modify';
  shot_id?: string;       // only for 'modify'
  data: {
    scene_item_id?: string | null;
    shot_number?: number;
    fields?: Partial<ShotFields>;
  };
}

// ============================================================
// Storyboard (v3.2 — Phase 29)
// ============================================================

export type GenerationSource = 'user' | 'ai';
export type StoryboardStyle = 'photorealistic' | 'cinematic' | 'animated';

export interface StoryboardFrame {
  id: string;
  shot_id: string;
  file_path: string;
  thumbnail_path: string | null;
  file_type: 'image' | 'video';
  is_selected: boolean;
  generation_source: GenerationSource;
  generation_style: StoryboardStyle | null;
  created_at: string;
  updated_at: string | null;
}

// ============================================================
// Show types (v4.2 -- Phase 38)
// ============================================================

// Continuity mode for a show (v10.0 -- Phase 70).
// Mirrors the backend ContinuityMode str-enum (schemas.py). All three values
// are included for type-completeness even though the creation wizard only
// offers two presets -- `standalone` is the show_id IS NULL feature-film path
// (D-02), not a wizard preset.
export type ContinuityMode = 'connected' | 'anthology' | 'standalone';

export interface Show {
  id: string;
  owner_id: string;
  title: string;
  description: string;
  continuity_mode: ContinuityMode;
  created_at: string;
  updated_at: string | null;
}

export interface ShowCreate {
  title: string;
  description?: string;
  continuity_mode?: ContinuityMode;
}

export interface RegularCastMember {
  name: string;
  role: string;
  arc: string;
}

export interface BibleResponse {
  show_id: string;
  bible_characters: string;
  bible_world_setting: string;
  bible_season_arc: string;
  bible_tone_style: string;
  bible_central_premise: string;
  bible_story_engine: string;
  bible_series_questions: string;
  bible_regular_cast: RegularCastMember[];
  episode_duration_minutes: number | null;
}

export interface BibleUpdate {
  bible_characters?: string;
  bible_world_setting?: string;
  bible_season_arc?: string;
  bible_tone_style?: string;
  bible_central_premise?: string;
  bible_story_engine?: string;
  bible_series_questions?: string;
  bible_regular_cast?: RegularCastMember[];
  episode_duration_minutes?: number | null;
}

export interface BibleWizardRequest {
  logline?: string;
  genre?: string;
  tone?: string;
  custom_guidance?: string;
}

// AI-proposed bible drafts (preview only). Shape maps onto BibleUpdate.
export interface BibleWizardResponse {
  bible_central_premise: string;
  bible_story_engine: string;
  bible_series_questions: string;
  bible_regular_cast: RegularCastMember[];
  bible_characters: string;
  bible_world_setting: string;
  bible_season_arc: string;
  bible_tone_style: string;
}

// ============================================================
// Season layer (Phase 4 -- capa de temporada)
// ============================================================

export type SeasonStatus = 'planning' | 'active' | 'complete';

export interface Season {
  id: string;
  show_id: string;
  number: number;
  title: string;
  arc_summary: string;
  status: SeasonStatus;
  created_at: string;
  updated_at: string | null;
}

export interface EpisodeSlot {
  id: string;
  season_id: string;
  slot_number: number;
  title: string;
  logline: string;
  arc_function: string;
  character_states: Record<string, string>;
  cliffhanger: string;
  notes: string;
  project_id: string | null;
  plan_stale: boolean;
  created_at: string;
  updated_at: string | null;
}

export interface SeasonDetail extends Season {
  slots: EpisodeSlot[];
}

export interface EpisodeSlotUpdate {
  slot_number?: number;
  /** Link an existing episode to this slot; explicit null unlinks. */
  project_id?: string | null;
  title?: string;
  logline?: string;
  arc_function?: string;
  character_states?: Record<string, string>;
  cliffhanger?: string;
  notes?: string;
  plan_stale?: boolean;
}

export interface SlotReconcileProposal {
  title: string;
  logline: string;
  arc_function: string;
  character_states: Record<string, string>;
  cliffhanger: string;
}

export interface SlotReconcileResponse {
  slot_id: string;
  episode_summary: string;
  proposal: SlotReconcileProposal;
}

export interface SeasonMapSlotResult {
  slot_number: number;
  title: string;
  logline: string;
  arc_function: string;
  character_states: Record<string, string>;
  cliffhanger: string;
}

export interface SeasonMapResult {
  arc_summary: string;
  slots: SeasonMapSlotResult[];
}

// ============================================================
// API Key types (v5.0 -- Phase 43)
// ============================================================

export interface ApiKey {
  id: string;
  name: string;
  key_prefix: string;
  scopes: string[];
  expires_at: string | null;
  created_at: string;
  last_used_at: string | null;
  request_count: number;
  is_active: boolean;
}

export interface ApiKeyCreate {
  name: string;
  scopes?: string[];
  expires_at?: string | null;
}

export interface ApiKeyCreateResponse extends ApiKey {
  key: string; // Full key, shown once
}

// Scene compare (Phase 49 — EVAL-01 / D-49-04)
export interface RegenerateSceneRequest {
  project_id: string;
  phase: string;
  episode_index: number;
}

export interface RegenerateSceneResponse {
  title: string;
  content: string;
  episode_index: number;
  error?: string;
}

// Episode context — the global data an episode carries (bible + prior episodes)
export interface EpisodeContextBible {
  characters: string;
  world_setting: string;
  season_arc: string;
  tone_style: string;
  episode_duration_minutes: number | null;
}

export interface EpisodePriorSummary {
  episode_number: number;
  title: string;
  summary: string;
  stale: boolean;
}

export type EpisodeContext =
  | { is_episode: false }
  | {
      is_episode: true;
      show_id: string;
      show_title: string;
      continuity_mode: 'connected' | 'anthology' | 'standalone';
      episode_number: number | null;
      bible: EpisodeContextBible;
      prior_episodes: EpisodePriorSummary[];
    };

// Socratic "hard questions" (book + script grounded)
export interface SocraticQuestion {
  id: string;
  question: string;
  rationale: string | null;
  source_concepts: string[];
  answer: string | null;
  answered_at: string | null;
  created_at: string | null;
}

export type SocraticCurrent =
  | { status: 'pending'; question: SocraticQuestion }
  | { status: 'new'; question: SocraticQuestion }
  | { status: 'cooldown'; cooldown_seconds: number; last_answered: SocraticQuestion | null };

export interface KeepSceneVersionRequest {
  base_revision?: string;
  project_id: string;
  phase: string;
  episode_index: number;
  title: string;
  content: string;
}

export interface SendToVapaiResponse {
  vapai_project_id: string;
  vapai_episode_id: string;
  vapai_script_id: string;
  deep_link: string | null;
}

export interface SendSeriesToVapaiResponse {
  vapai_project_id: string;
  deep_link: string | null;
  episodes: {
    episode_number: number;
    vapai_episode_id: string;
    vapai_script_id: string | null;
    screenplay_empty: boolean;
  }[];
}
