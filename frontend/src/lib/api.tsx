// frontend/src/lib/api.ts

import {
  Project, Section, ChecklistItem, ReviewRequest, ReviewResponse,
  Book, Concept, Agent, AgentType, ChatSession, ChatMessage,
  TemplateConfig, TemplateListItem, PhaseDataResponse, ListItemResponse,
  AISessionResponse, AIMessageResponse, WizardRunResponse, ProjectV2,
  Snippet, SnippetListResponse, PipelineMapResponse,
  Shot, ShotCreate, ShotUpdate, AssetMedia, StoryboardFrame,
  Show, ShowCreate, BibleResponse, BibleUpdate, BibleWizardRequest, BibleWizardResponse,
  Season, SeasonDetail, EpisodeSlot, EpisodeSlotUpdate, SlotReconcileResponse,
  ApiKey, ApiKeyCreate, ApiKeyCreateResponse,
  RegenerateSceneRequest, RegenerateSceneResponse, KeepSceneVersionRequest,
  SendToVapaiResponse, SendSeriesToVapaiResponse,
} from '../types';
import type { AuthResponse, LoginRequest, RegisterRequest, UserUpdate, User } from '../types';
import type { YoloEvent } from '../types/template';
import { API_BASE_URL, AUTH_TOKEN_KEY, API_TIMEOUT, CHAT_TIMEOUT } from './constants';

// Get auth token from localStorage or use mock token for development
const getAuthToken = () => {
  const token = localStorage.getItem(AUTH_TOKEN_KEY);
  return token ? `Bearer ${token}` : 'Bearer mock-token';
};

const getHeaders = (): Record<string, string> => ({
  'Content-Type': 'application/json',
  'Authorization': getAuthToken()
});

// Session guard: a 401 on any API call means the token is expired or revoked.
// Clear it and send the user to the login page instead of leaving every screen
// stuck on a dead-end "Failed to fetch ..." error. Auth endpoints are excluded
// (a failed login attempt must surface inline, not hard-redirect).
const authFetch: typeof fetch = async (input, init) => {
  const response = await fetch(input, init);
  if (
    response.status === 401 &&
    !String(input).includes('/auth/') &&
    !window.location.pathname.startsWith('/login')
  ) {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    window.location.href = '/login';
  }
  return response;
};

// Create a fetch wrapper with timeout
const fetchWithTimeout = async (url: string, options: RequestInit = {}, timeoutMs: number = API_TIMEOUT) => {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await authFetch(url, {
      ...options,
      signal: controller.signal
    });
    clearTimeout(timeoutId);
    return response;
  } catch (error) {
    clearTimeout(timeoutId);
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error('Request timeout');
    }
    throw error;
  }
};

export const api = {
  // Auth
  async getMockToken(): Promise<{ access_token: string; token_type: string }> {
    const response = await authFetch(`${API_BASE_URL}/auth/token/mock`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    });
    if (!response.ok) throw new Error('Failed to get mock token');
    return response.json();
  },

  async requestMagicLink(email: string): Promise<{ message: string; magic_link: string }> {
    const response = await authFetch(`${API_BASE_URL}/auth/magic-link`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email })
    });
    if (!response.ok) throw new Error('Failed to request magic link');
    return response.json();
  },

  async verifyMagicLink(token: string): Promise<{ access_token: string; token_type: string }> {
    const response = await authFetch(`${API_BASE_URL}/auth/verify-magic-link`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token })
    });
    if (!response.ok) throw new Error('Failed to verify magic link');
    return response.json();
  },

  async register(data: RegisterRequest): Promise<AuthResponse> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Registration failed' }));
      throw new Error(error.detail || 'Registration failed');
    }
    return response.json();
  },

  async login(data: LoginRequest): Promise<AuthResponse> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Login failed' }));
      throw new Error(error.detail || 'Login failed');
    }
    return response.json();
  },

  async getProfile(): Promise<User> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/auth/me`, {
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to fetch profile');
    return response.json();
  },

  async updateProfile(data: UserUpdate): Promise<User> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/auth/me`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to update profile');
    return response.json();
  },

  // Projects
  async getProjects(): Promise<Project[]> {
    const response = await authFetch(`${API_BASE_URL}/projects/`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch projects');
    return response.json();
  },

  async getProject(id: string): Promise<Project> {
    const response = await authFetch(`${API_BASE_URL}/projects/${id}`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch project');
    return response.json();
  },

  async createProject(data: { title: string; framework: string }): Promise<Project> {
    const response = await authFetch(`${API_BASE_URL}/projects/`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to create project');
    return response.json();
  },

  async updateProject(id: string, data: Partial<Project>): Promise<Project> {
    const response = await authFetch(`${API_BASE_URL}/projects/${id}`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to update project');
    return response.json();
  },

  async deleteProject(id: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/projects/${id}`, {
      method: 'DELETE',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to delete project');
  },

  // Push the project's completed screenplay to vapai-studio. Uses the longer
  // CHAT_TIMEOUT because the MCP round-trip (+ Drive push on vapai's side) can
  // exceed the default request timeout.
  async sendToVapai(
    projectId: string,
    scope?: 'series' | 'standalone',
  ): Promise<SendToVapaiResponse> {
    const qs = scope ? `?scope=${scope}` : '';
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/projects/${projectId}/send-to-vapai${qs}`,
      { method: 'POST', headers: getHeaders() },
      CHAT_TIMEOUT,
    );
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: 'Failed to send to vapai-studio' }));
      // 409 on a series episode sent without a scope: signal the UI to ask which
      // scope to use, rather than surfacing it as a plain error.
      if (response.status === 409) {
        const detail = err.detail || {};
        const e = new Error(detail.message || 'This episode belongs to a series.') as Error & {
          isSeriesEpisode?: boolean;
          showId?: string;
        };
        e.isSeriesEpisode = true;
        e.showId = detail.show_id;
        throw e;
      }
      // detail can be a string (normal errors) or object; normalize to a string.
      const msg = typeof err.detail === 'string' ? err.detail : 'Failed to send to vapai-studio';
      throw new Error(msg);
    }
    return response.json();
  },

  // Push a whole series (show + all episodes) to vapai-studio. The work scales
  // with episode count (several MCP round-trips per episode), so the flat
  // 2-minute CHAT_TIMEOUT aborted real series mid-send — browser gave up while
  // the server kept going. 5 minutes.
  async sendSeriesToVapai(showId: string): Promise<SendSeriesToVapaiResponse> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/shows/${showId}/send-to-vapai`,
      { method: 'POST', headers: getHeaders() },
      300000,
    );
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: 'Failed to send series to vapai-studio' }));
      throw new Error(err.detail || 'Failed to send series to vapai-studio');
    }
    return response.json();
  },

  // Sections
  async getSection(id: string): Promise<Section> {
    const response = await authFetch(`${API_BASE_URL}/sections/${id}`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch section');
    return response.json();
  },

  async updateSection(id: string, data: { user_notes: string }): Promise<Section> {
    const response = await authFetch(`${API_BASE_URL}/sections/${id}`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to update section');
    return response.json();
  },

  // Checklist items
  async createChecklistItem(sectionId: string, data: Partial<ChecklistItem>): Promise<ChecklistItem> {
    const response = await authFetch(`${API_BASE_URL}/sections/${sectionId}/checklist`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to create checklist item');
    return response.json();
  },

  async updateChecklistItem(itemId: string, data: Partial<ChecklistItem>): Promise<ChecklistItem> {
    const response = await authFetch(`${API_BASE_URL}/sections/checklist/${itemId}`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to update checklist item');
    return response.json();
  },

  // Review
  async reviewSection(data: ReviewRequest): Promise<ReviewResponse> {
    const response = await authFetch(`${API_BASE_URL}/review/`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to get review');
    return response.json();
  },

  // ============================================================
  // Books
  // ============================================================

  async uploadBook(formData: FormData): Promise<{ id: string; status: string; message: string }> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/books/upload`, {
      method: 'POST',
      headers: { 'Authorization': getAuthToken() },
      body: formData
    });
    if (!response.ok) throw new Error('Failed to upload book');
    return response.json();
  },

  async getBooks(): Promise<Book[]> {
    const response = await authFetch(`${API_BASE_URL}/books/`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch books');
    return response.json();
  },

  async getBook(id: string): Promise<Book> {
    const response = await authFetch(`${API_BASE_URL}/books/${id}`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch book');
    return response.json();
  },

  async getBookConcepts(bookId: string): Promise<Concept[]> {
    const response = await authFetch(`${API_BASE_URL}/books/${bookId}/concepts`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch concepts');
    return response.json();
  },

  async deleteBook(id: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/books/${id}`, {
      method: 'DELETE',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to delete book');
  },

  // ============================================================
  // Agents
  // ============================================================

  async getAgents(): Promise<Agent[]> {
    const response = await authFetch(`${API_BASE_URL}/agents/`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch agents');
    return response.json();
  },

  async getAgentTags(): Promise<{ tags: string[] }> {
    const response = await authFetch(`${API_BASE_URL}/agents/tags`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch agent tags');
    return response.json();
  },

  async createAgent(data: {
    name: string;
    description?: string;
    system_prompt_template: string;
    personality?: string;
    color: string;
    icon: string;
    agent_type: AgentType;
    tags_filter: string[];
  }): Promise<Agent> {
    const response = await authFetch(`${API_BASE_URL}/agents/`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to create agent');
    return response.json();
  },

  async deleteAgent(agentId: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/agents/${agentId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to delete agent');
  },

  async seedDefaultAgents(): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/agents/seed-defaults`, {
      method: 'POST',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to seed default agents');
  },

  async linkBookToAgent(agentId: string, bookId: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/agents/${agentId}/books/${bookId}`, {
      method: 'POST',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to link book to agent');
  },

  async unlinkBookFromAgent(agentId: string, bookId: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/agents/${agentId}/books/${bookId}`, {
      method: 'DELETE',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to unlink book from agent');
  },

  async updateAgent(agentId: string, data: {
    name?: string;
    description?: string;
    system_prompt_template?: string;
    personality?: string;
    color?: string;
    icon?: string;
    is_active?: boolean;
    agent_type?: AgentType;
    tags_filter?: string[];
  }): Promise<Agent> {
    const response = await authFetch(`${API_BASE_URL}/agents/${agentId}`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to update agent');
    return response.json();
  },

  async getPipelineMap(): Promise<PipelineMapResponse> {
    const response = await authFetch(`${API_BASE_URL}/agents/pipeline-map`, {
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to fetch pipeline map');
    return response.json();
  },

  // ============================================================
  // Chat
  // ============================================================

  async createChatSession(data: { agent_id: string; project_id: string; title?: string }): Promise<ChatSession> {
    const response = await authFetch(`${API_BASE_URL}/chat/sessions`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to create chat session');
    return response.json();
  },

  async getChatSessions(projectId?: string): Promise<ChatSession[]> {
    const url = projectId
      ? `${API_BASE_URL}/chat/sessions?project_id=${projectId}`
      : `${API_BASE_URL}/chat/sessions`;
    const response = await authFetch(url, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch chat sessions');
    return response.json();
  },

  async getChatMessages(sessionId: string): Promise<ChatMessage[]> {
    const response = await authFetch(`${API_BASE_URL}/chat/sessions/${sessionId}/messages`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch messages');
    return response.json();
  },

  async sendChatMessage(sessionId: string, content: string): Promise<{ content: string; book_references: any[]; message_id: string }> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      const response = await authFetch(`${API_BASE_URL}/chat/sessions/${sessionId}/messages`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({ content }),
        signal: controller.signal
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to send message');
      return response.json();
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  async triggerChatReview(sessionId: string, sectionId: string): Promise<{ review: any; message_id: string }> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      const response = await authFetch(`${API_BASE_URL}/chat/sessions/${sessionId}/review`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({ section_id: sectionId }),
        signal: controller.signal
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to trigger review');
      return response.json();
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  async deleteChatSession(sessionId: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/chat/sessions/${sessionId}`, {
      method: 'DELETE',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to delete session');
  },

  async sendChatMessageStream(
    sessionId: string,
    content: string,
    onChunk: (chunk: string) => void,
    onDone: (data: { field_updates?: Record<string, string>; list_items_created?: number }) => void,
    fieldContext?: Record<string, unknown>,
  ): Promise<void> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      const response = await authFetch(`${API_BASE_URL}/chat/sessions/${sessionId}/messages/stream`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({ content, field_context: fieldContext }),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to send chat message');

      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const payload = line.slice(6);
          if (payload === '[DONE]') return;

          try {
            const data = JSON.parse(payload);
            if (data.chunk) {
              onChunk(data.chunk);
            } else if (data.field_updates !== undefined || data.done) {
              onDone({ field_updates: data.field_updates, list_items_created: data.list_items_created ?? 0 });
            }
          } catch {
            // skip malformed events
          }
        }
      }
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  // ============================================================
  // Templates
  // ============================================================

  async getTemplates(): Promise<TemplateListItem[]> {
    const response = await authFetch(`${API_BASE_URL}/templates/`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch templates');
    return response.json();
  },

  async getTemplate(id: string): Promise<TemplateConfig> {
    const response = await authFetch(`${API_BASE_URL}/templates/${id}`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch template');
    return response.json();
  },

  async receiveWorldBrief(document: unknown, preview: boolean): Promise<{
    title: string; scope: 'sandbox' | 'canon'; key: string; sha256: string; project_id: string | null;
    reused: boolean; template: string; idea: { initial_idea: string; runtime_target: string };
  }> {
    const response = await authFetch(`${API_BASE_URL}/projects/world-brief?preview=${preview}`, {
      method: 'POST', headers: getHeaders(), body: JSON.stringify(document),
    });
    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      throw new Error(typeof result.detail === 'string' ? result.detail : 'This file is not a valid internal Writer brief. Check the format, target and revision.');
    }
    return response.json();
  },

  // Template-based project creation
  async createProjectV2(data: { title: string; template: string }): Promise<ProjectV2> {
    const response = await authFetch(`${API_BASE_URL}/projects/v2`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to create project');
    return response.json();
  },

  // ============================================================
  // Phase Data
  // ============================================================

  async getPhaseData(projectId: string, phase: string): Promise<PhaseDataResponse[]> {
    const response = await authFetch(`${API_BASE_URL}/phase-data/${projectId}/${phase}`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch phase data');
    return response.json();
  },

  async getSubsectionData(projectId: string, phase: string, subsectionKey: string): Promise<PhaseDataResponse> {
    const response = await authFetch(`${API_BASE_URL}/phase-data/${projectId}/${phase}/${subsectionKey}`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch subsection data');
    return response.json();
  },

  async refreshSynopsis(id: string): Promise<void> {
    const response = await authFetch(API_BASE_URL + '/projects/' + id + '/episode-summary', {
      method: 'POST', headers: getHeaders(),
    });
    if (!response.ok) throw new Error('La sinopsis sigue pendiente. El guion se conservó.');
  },

  async editorial<T>(id:string, path:string, body?:unknown):Promise<T>{
    const response = await authFetch(API_BASE_URL+'/projects/'+id+'/editorial'+path, {
      method:body===undefined?'GET':path==='/brief'?'PUT':'POST',
      headers:getHeaders(), body:JSON.stringify(body)
    });
    const data = await response.json();
    if(!response.ok) throw new Error(typeof data.detail==='string'?data.detail:'Revisá los datos del encargo.');
    return data;
  },

  async updateSubsectionData(projectId: string, phase: string, subsectionKey: string, content: Record<string, any>): Promise<PhaseDataResponse> {
    const response = await authFetch(`${API_BASE_URL}/phase-data/${projectId}/${phase}/${subsectionKey}`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify({ content })
    });
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || 'Failed to update subsection data');
    return response.json();
  },

  async importScreenplayFile(projectId: string, file: File): Promise<{ scene_count: number; scenes: { episode_index: number; title: string }[] }> {
    const formData = new FormData();
    formData.append('file', file);
    const response = await fetchWithTimeout(`${API_BASE_URL}/phase-data/${projectId}/screenplay/import`, {
      method: 'POST',
      headers: { 'Authorization': getAuthToken() },
      body: formData
    });
    if (!response.ok) {
      const detail = await response.json().then(d => d.detail).catch(() => null);
      throw new Error(detail || 'Failed to import screenplay file');
    }
    return response.json();
  },

  async getReadiness(projectId: string, phase: string): Promise<Record<string, any>> {
    const response = await authFetch(`${API_BASE_URL}/phase-data/${projectId}/readiness/${phase}`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch readiness');
    return response.json();
  },

  // ============================================================
  // List Items (Episodes, Scenes, Characters)
  // ============================================================

  async getListItems(phaseDataId: string): Promise<ListItemResponse[]> {
    const response = await authFetch(`${API_BASE_URL}/list-items/${phaseDataId}`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch list items');
    return response.json();
  },

  async getListItem(itemId: string): Promise<ListItemResponse> {
    const response = await authFetch(`${API_BASE_URL}/list-items/item/${itemId}`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch list item');
    return response.json();
  },

  async createListItem(phaseDataId: string, data: { item_type: string; content: Record<string, any>; sort_order?: number }): Promise<ListItemResponse> {
    const response = await authFetch(`${API_BASE_URL}/list-items/${phaseDataId}`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to create list item');
    return response.json();
  },

  async updateListItem(itemId: string, data: { content?: Record<string, any>; status?: string }): Promise<ListItemResponse> {
    const response = await authFetch(`${API_BASE_URL}/list-items/item/${itemId}`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to update list item');
    return response.json();
  },

  async deleteListItem(itemId: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/list-items/item/${itemId}`, {
      method: 'DELETE',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to delete list item');
  },

  async reorderListItems(phaseDataId: string, items: Array<{ id: string; sort_order: number }>): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/list-items/${phaseDataId}/reorder`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ items })
    });
    if (!response.ok) throw new Error('Failed to reorder items');
  },

  // ============================================================
  // AI Chat (Template system)
  // ============================================================

  async lookupAISession(projectId: string): Promise<AISessionResponse | null> {
    // Project-scoped: ONE continuous conversation per project. The active
    // section travels with each message, not with the session.
    const params = new URLSearchParams({ project_id: projectId });
    const response = await authFetch(`${API_BASE_URL}/ai/sessions/lookup?${params}`, {
      headers: getHeaders()
    });
    if (response.status === 404) return null;
    if (!response.ok) throw new Error('Failed to lookup AI session');
    return response.json();
  },

  async createAISession(data: { project_id: string; phase: string; subsection_key: string; context_item_id?: string }): Promise<AISessionResponse> {
    const response = await authFetch(`${API_BASE_URL}/ai/sessions`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to create AI session');
    return response.json();
  },

  async getAIMessages(sessionId: string): Promise<AIMessageResponse[]> {
    const response = await authFetch(`${API_BASE_URL}/ai/sessions/${sessionId}/messages`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch AI messages');
    return response.json();
  },

  async sendAIMessage(sessionId: string, content: string, mode: 'brainstorm' | 'action' = 'brainstorm'): Promise<AIMessageResponse> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      const response = await authFetch(`${API_BASE_URL}/ai/sessions/${sessionId}/messages`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({ content, mode }),
        signal: controller.signal
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to send AI message');
      return response.json();
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  async sendAIMessageStream(
    sessionId: string,
    content: string,
    section: { phase: string; subsectionKey: string; contextItemId?: string },
    onChunk: (chunk: string) => void,
    onDone: (data: { id?: string; metadata?: Record<string, any> }) => void,
  ): Promise<void> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      // Mode-less chat: always converse (brainstorm) and always ask the backend
      // to extract field suggestions — they surface as a proposal card the user
      // applies explicitly. Nothing is written server-side from a chat turn.
      const response = await authFetch(`${API_BASE_URL}/ai/sessions/${sessionId}/messages/stream`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({
          content,
          mode: 'brainstorm',
          allow_field_suggestions: true,
          phase: section.phase,
          subsection_key: section.subsectionKey,
          context_item_id: section.contextItemId ?? null,
        }),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to send AI message');

      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const payload = line.slice(6);
          if (payload === '[DONE]') return;

          try {
            const data = JSON.parse(payload);
            if (data.chunk) {
              onChunk(data.chunk);
            } else if (data.field_updates !== undefined) {
              // Action mode: field updates arrived after streaming completed
              onDone({ id: data.id, metadata: { field_updates: data.field_updates, applied: data.applied, list_items_created: data.list_items_created ?? 0 } });
            } else if (data.done) {
              onDone({ id: data.id });
            }
          } catch {
            // skip malformed events
          }
        }
      }
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  async deleteAISession(sessionId: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/ai/sessions/${sessionId}`, {
      method: 'DELETE',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to delete AI session');
  },

  async fillBlanks(data: { project_id: string; phase: string; subsection_key: string; item_id?: string; field_key?: string }): Promise<Record<string, any>> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/ai/fill-blanks`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to fill blanks');
    return response.json();
  },

  async giveNotes(data: { project_id: string; phase: string; subsection_key: string; item_id?: string }): Promise<Record<string, any>> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/ai/give-notes`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to get notes');
    return response.json();
  },

  async analyzeStructure(data: { project_id: string; phase: string; subsection_key: string }): Promise<Record<string, any>> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/ai/analyze-structure`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to analyze structure');
    return response.json();
  },

  // ============================================================
  // Wizards
  // ============================================================

  async runWizard(data: { project_id: string; wizard_type: string; phase: string; config: Record<string, any> }): Promise<WizardRunResponse> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/wizards/run`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error('Failed to run wizard');
    return response.json();
  },

  async getWizardRun(runId: string): Promise<WizardRunResponse> {
    const response = await authFetch(`${API_BASE_URL}/wizards/${runId}`, {
      headers: getHeaders()
    });
    if (!response.ok) throw new Error('Failed to fetch wizard run');
    return response.json();
  },

  async retryFailed(runId: string) {
    const response = await authFetch(API_BASE_URL+'/wizards/'+runId+'/retry-failed', {method:'POST',headers:getHeaders()});
    const data = await response.json();
    if(!response.ok) throw new Error(data.detail || 'Falló el reintento.');
    return data;
  },

  async applyWizardResults(runId: string, partial=false): Promise<Record<string, any>> {
    const response = await authFetch(`${API_BASE_URL}/wizards/${runId}/apply${partial ? "?allow_partial=true" : ""}`, {
      method: 'POST',
      headers: getHeaders()
    });
    if (!response.ok) throw new Error((await response.json()).detail || 'No se pudo aplicar la propuesta.');
    return response.json();
  },

  // ============================================================
  // Snippet Manager (/api/snippets) — Phase 2
  // ============================================================

  async getSnippets(
    bookId: string,
    params: { page?: number; per_page?: number } = {}
  ): Promise<SnippetListResponse> {
    const p = new URLSearchParams({ book_id: bookId });
    if (params.page) p.set('page', String(params.page));
    if (params.per_page) p.set('per_page', String(params.per_page));
    const response = await authFetch(`${API_BASE_URL}/snippets/?${p}`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch snippets');
    return response.json();
  },

  async editSnippet(snippetId: string, content: string): Promise<Snippet> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/snippets/${snippetId}`, {
      method: 'PATCH',
      headers: getHeaders(),
      body: JSON.stringify({ content }),
    });
    if (!response.ok) throw new Error('Failed to update snippet');
    return response.json();
  },

  async deleteSnippet(snippetId: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/snippets/${snippetId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to delete snippet');
  },

  // Fix pre-existing missing methods (BookManager.tsx calls these):
  async pauseBook(id: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/books/${id}/pause`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to pause book');
  },

  async resumeBook(id: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/books/${id}/resume`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to resume book');
  },

  async activateEdition(id: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/books/${id}/activate`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error(response.status === 403
      ? 'Solo un administrador puede cambiar la edición activa.'
      : 'No se pudo activar esta edición. Actualizá la biblioteca.');
  },

  async retryBook(id: string): Promise<void> {
    const response = await authFetch(`${API_BASE_URL}/books/${id}/retry`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to retry book');
  },

  // ============================================================
  // YOLO Auto-Fill
  // ============================================================

  // ============================================================
  // Breakdown (v2.0 — Phase 13)
  // ============================================================

  async getBreakdownSummary(projectId: string): Promise<import('../types').BreakdownSummary> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/breakdown/summary/${projectId}`, {
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to fetch breakdown summary');
    return response.json();
  },

  async getBreakdownElement(elementId: string): Promise<import('../types').BreakdownElement> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/breakdown/element/${elementId}`,
      { headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to fetch element');
    return response.json();
  },

  async getBreakdownElements(projectId: string, category?: string): Promise<import('../types').BreakdownElement[]> {
    const url = category
      ? `${API_BASE_URL}/breakdown/elements/${projectId}?category=${category}`
      : `${API_BASE_URL}/breakdown/elements/${projectId}`;
    const response = await fetchWithTimeout(url, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch breakdown elements');
    return response.json();
  },

  async createBreakdownElement(projectId: string, data: import('../types').BreakdownElementCreate): Promise<import('../types').BreakdownElement> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/breakdown/elements/${projectId}`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to create breakdown element');
    return response.json();
  },

  async updateBreakdownElement(elementId: string, data: import('../types').BreakdownElementUpdate): Promise<import('../types').BreakdownElement> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/breakdown/element/${elementId}`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to update breakdown element');
    return response.json();
  },

  async deleteBreakdownElement(elementId: string): Promise<void> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/breakdown/element/${elementId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to delete breakdown element');
  },

  async syncBreakdownElementToCharacters(
    elementId: string
  ): Promise<{ status: 'created' | 'already_exists'; list_item_id: string }> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/breakdown/element/${elementId}/sync-to-project`,
      {
        method: 'POST',
        headers: getHeaders(),
      }
    );
    if (!response.ok) throw new Error('Failed to sync element to characters');
    return response.json();
  },

  async triggerBreakdownExtraction(projectId: string): Promise<import('../types').BreakdownRun> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/breakdown/extract/${projectId}`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to trigger extraction');
    return response.json();
  },

  // ============================================================
  // Shots (v3.0 — Phase 20)
  // ============================================================

  async listShots(projectId: string): Promise<Shot[]> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shots/${projectId}`, {
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to fetch shots');
    return response.json();
  },

  async createShot(projectId: string, data: ShotCreate): Promise<Shot> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shots/${projectId}`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to create shot');
    return response.json();
  },

  async updateShot(projectId: string, shotId: string, data: ShotUpdate): Promise<Shot> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shots/${projectId}/${shotId}`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to update shot');
    return response.json();
  },

  async deleteShot(projectId: string, shotId: string): Promise<void> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shots/${projectId}/${shotId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to delete shot');
  },

  async reorderShots(projectId: string, items: Array<{ id: string; sort_order: number }>): Promise<void> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shots/${projectId}/reorder`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ items }),
    });
    if (!response.ok) throw new Error('Failed to reorder shots');
  },

  async getShotlistStatus(projectId: string): Promise<{ shotlist_stale: boolean; shot_count: number }> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shots/${projectId}/status`, {
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to fetch shotlist status');
    return response.json();
  },

  async acknowledgeShotlistStale(projectId: string): Promise<{ status: string }> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shots/${projectId}/acknowledge-stale`, {
      method: 'POST',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to acknowledge shotlist staleness');
    return response.json();
  },

  async generateShotlist(projectId: string): Promise<{
    status: string;
    shots_created?: number;
    shots_deleted?: number;
    shots_preserved?: number;
    message?: string;
  }> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      const response = await authFetch(`${API_BASE_URL}/shots/${projectId}/generate`, {
        method: 'POST',
        headers: getHeaders(),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to generate shotlist');
      return response.json();
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  // ============================================================
  // Scene compare (Phase 49 — EVAL-01 / D-49-04)
  // ============================================================

  // Long-running single-scene regenerate (preview, no persist). Uses the 120s
  // CHAT_TIMEOUT AbortController pattern — a single scene at max_tokens=4000 can
  // exceed the 30s default fetchWithTimeout. Mirrors generateShotlist.
  async regenerateScene(data: RegenerateSceneRequest): Promise<RegenerateSceneResponse> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      const response = await authFetch(`${API_BASE_URL}/wizards/regenerate-scene`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify(data),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to regenerate scene');
      return response.json();
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  // Fast persist of the chosen scene version. Normal fetchWithTimeout path
  // (runWizard analog) — the write is quick.
  async keepSceneVersion(data: KeepSceneVersionRequest): Promise<{ status: string; episode_index: number }> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/wizards/keep-scene-version`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to keep scene version');
    return response.json();
  },

  // ============================================================
  // Media (v3.0 — Phase 23)
  // ============================================================

  async listElementMedia(projectId: string, elementId: string): Promise<AssetMedia[]> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/media/${projectId}?element_id=${elementId}`,
      { headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to fetch element media');
    return response.json();
  },

  async uploadMedia(projectId: string, formData: FormData): Promise<AssetMedia> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/media/${projectId}`,
      {
        method: 'POST',
        headers: { 'Authorization': getAuthToken() },
        body: formData,
      }
    );
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(err.detail || 'Failed to upload media');
    }
    return response.json();
  },

  async deleteMedia(projectId: string, mediaId: string): Promise<void> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/media/${projectId}/${mediaId}`,
      {
        method: 'DELETE',
        headers: getHeaders(),
      }
    );
    if (!response.ok) throw new Error('Failed to delete media');
  },

  // ============================================================
  // Breakdown Chat (v3.0 — Phase 24)
  // ============================================================

  async sendBreakdownChatStream(
    projectId: string,
    content: string,
    messageHistory: Array<{ role: string; content: string }>,
    breakdownContext: { shots: any[]; elements: any[] },
    onChunk: (chunk: string) => void,
    onDone: (data: { shot_action?: any | null }) => void,
  ): Promise<void> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), CHAT_TIMEOUT);
    try {
      const response = await authFetch(`${API_BASE_URL}/breakdown-chat/${projectId}/stream`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({
          content,
          message_history: messageHistory,
          shots_context: breakdownContext.shots,
          elements_context: breakdownContext.elements,
        }),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to send breakdown chat message');

      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const payload = line.slice(6);
          if (payload === '[DONE]') return;
          try {
            const data = JSON.parse(payload);
            if (data.chunk) onChunk(data.chunk);
            else if (data.done) onDone({ shot_action: data.shot_action ?? null });
          } catch { /* skip malformed */ }
        }
      }
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  // ============================================================
  // Storyboard (v3.2 — Phase 29)
  // ============================================================

  async uploadFrame(projectId: string, shotId: string, formData: FormData): Promise<StoryboardFrame> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/storyboard/${projectId}/shots/${shotId}/frames`,
      {
        method: 'POST',
        headers: { 'Authorization': getAuthToken() },
        body: formData,
      }
    );
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(err.detail || 'Failed to upload frame');
    }
    return response.json();
  },

  async listFrames(projectId: string, shotId: string): Promise<StoryboardFrame[]> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/storyboard/${projectId}/shots/${shotId}/frames`,
      { headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to fetch frames');
    return response.json();
  },

  async updateFrame(projectId: string, frameId: string, data: { is_selected?: boolean }): Promise<StoryboardFrame> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/storyboard/${projectId}/frames/${frameId}`,
      {
        method: 'PATCH',
        headers: getHeaders(),
        body: JSON.stringify(data),
      }
    );
    if (!response.ok) throw new Error('Failed to update frame');
    return response.json();
  },

  async deleteFrame(projectId: string, frameId: string): Promise<void> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/storyboard/${projectId}/frames/${frameId}`,
      {
        method: 'DELETE',
        headers: getHeaders(),
      }
    );
    if (!response.ok) throw new Error('Failed to delete frame');
  },

  async generateFrame(projectId: string, shotId: string): Promise<StoryboardFrame> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/storyboard/${projectId}/shots/${shotId}/generate`,
      {
        method: 'POST',
        headers: getHeaders(),
      }
    );
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({ detail: 'Generation failed' }));
      throw new Error(errorData.detail || `Generation failed (${response.status})`);
    }
    return response.json();
  },

  async yoloFill(
    projectId: string,
    onEvent: (event: YoloEvent) => void,
  ): Promise<void> {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 600000); // 10 minutes for all phases
    try {
      const response = await authFetch(`${API_BASE_URL}/ai/yolo-fill`, {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({ project_id: projectId }),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (!response.ok) throw new Error('Failed to start YOLO fill');

      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const payload = line.slice(6);
          if (payload === '[DONE]') return;

          try {
            const data = JSON.parse(payload) as YoloEvent;
            onEvent(data);
          } catch {
            // skip malformed events
          }
        }
      }
    } catch (error: any) {
      clearTimeout(timeoutId);
      if (error.name === 'AbortError') throw new Error('Request timeout');
      throw error;
    }
  },

  // ============================================================
  // Shows (v4.2 -- Phase 38)
  // ============================================================

  async getShows(): Promise<Show[]> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch shows');
    return response.json();
  },

  async getShow(id: string): Promise<Show> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/${id}`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch show');
    return response.json();
  },

  async createShow(data: ShowCreate): Promise<Show> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to create show');
    return response.json();
  },

  async updateShow(id: string, data: Partial<ShowCreate>): Promise<Show> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/${id}`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to update show');
    return response.json();
  },

  async deleteShow(id: string): Promise<void> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/${id}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to delete show');
  },

  async getBible(showId: string): Promise<BibleResponse> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/${showId}/bible`, { headers: getHeaders() });
    if (!response.ok) throw new Error('Failed to fetch bible');
    return response.json();
  },

  async updateBible(showId: string, data: Partial<BibleUpdate>): Promise<BibleResponse> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/${showId}/bible`, {
      method: 'PUT',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to update bible');
    return response.json();
  },

  async runBibleWizard(showId: string, seed: BibleWizardRequest): Promise<BibleWizardResponse> {
    // Single synchronous AI generation (~8 bible sections) — comfortably exceeds
    // the default 30s API timeout, so use the long CHAT_TIMEOUT like sendToVapai.
    const response = await fetchWithTimeout(`${API_BASE_URL}/shows/${showId}/bible/wizard`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(seed),
    }, CHAT_TIMEOUT);
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: 'Failed to run bible wizard' }));
      throw new Error(err.detail || 'Failed to run bible wizard');
    }
    return response.json();
  },

  async getEpisodes(showId: string): Promise<Project[]> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/shows/${showId}/episodes`,
      { headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to fetch episodes');
    return response.json();
  },

  async moveEpisodes(showId: string, projectIds: string[], action: 'attach' | 'detach'): Promise<{
    moved_count: number;
    episodes: { project_id: string; episode_number: number | null; changed: boolean }[];
  }> {
    const response = await authFetch(`${API_BASE_URL}/shows/${showId}/episodes/${action}`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ project_ids: projectIds }),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => null);
      throw new Error(typeof error?.detail === 'string' ? error.detail : 'No se pudieron mover los proyectos.');
    }
    return response.json();
  },

  async createEpisode(showId: string, data: { title: string; template: string }): Promise<Project> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/shows/${showId}/episodes`,
      {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify(data),
      }
    );
    if (!response.ok) throw new Error('Failed to create episode');
    return response.json();
  },

  // ============================================================
  // Seasons + episode slots (Phase 4 -- capa de temporada)
  // ============================================================

  async getSeasons(showId: string): Promise<Season[]> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/shows/${showId}/seasons`,
      { headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to fetch seasons');
    return response.json();
  },

  async createSeason(showId: string, data: { number?: number; title?: string; arc_summary?: string } = {}): Promise<Season> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/shows/${showId}/seasons`,
      { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }
    );
    if (!response.ok) throw new Error('Failed to create season');
    return response.json();
  },

  async getSeason(seasonId: string): Promise<SeasonDetail> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/seasons/${seasonId}`,
      { headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to fetch season');
    return response.json();
  },

  async updateSeason(seasonId: string, data: { title?: string; arc_summary?: string; status?: string }): Promise<Season> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/seasons/${seasonId}`,
      { method: 'PUT', headers: getHeaders(), body: JSON.stringify(data) }
    );
    if (!response.ok) throw new Error('Failed to update season');
    return response.json();
  },

  async deleteSeason(seasonId: string): Promise<void> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/seasons/${seasonId}`,
      { method: 'DELETE', headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to delete season');
  },

  async createSlot(seasonId: string, data: EpisodeSlotUpdate = {}): Promise<EpisodeSlot> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/seasons/${seasonId}/slots`,
      { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }
    );
    if (!response.ok) throw new Error('Failed to create slot');
    return response.json();
  },

  async updateSlot(slotId: string, data: EpisodeSlotUpdate): Promise<EpisodeSlot> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/slots/${slotId}`,
      { method: 'PUT', headers: getHeaders(), body: JSON.stringify(data) }
    );
    if (!response.ok) throw new Error('Failed to update slot');
    return response.json();
  },

  async deleteSlot(slotId: string): Promise<void> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/slots/${slotId}`,
      { method: 'DELETE', headers: getHeaders() }
    );
    if (!response.ok) throw new Error('Failed to delete slot');
  },

  async createEpisodeFromSlot(slotId: string, data: { title?: string; template?: string } = {}): Promise<Project> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/slots/${slotId}/create-episode`,
      { method: 'POST', headers: getHeaders(), body: JSON.stringify(data) }
    );
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: 'Failed to create episode from slot' }));
      throw new Error(err.detail || 'Failed to create episode from slot');
    }
    return response.json();
  },

  // Synchronous LLM call (preview only) — CHAT_TIMEOUT like regenerate-scene.
  async reconcileSlot(slotId: string): Promise<SlotReconcileResponse> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/slots/${slotId}/reconcile`,
      { method: 'POST', headers: getHeaders() },
      CHAT_TIMEOUT,
    );
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: 'Failed to reconcile slot' }));
      throw new Error(err.detail || 'Failed to reconcile slot');
    }
    return response.json();
  },

  // Season map wizard: same run/poll/apply lifecycle as project wizards,
  // scoped by season_id instead of project_id.
  async runSeasonMapWizard(seasonId: string, config: Record<string, any>): Promise<WizardRunResponse> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/wizards/run`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ season_id: seasonId, wizard_type: 'season_map_wizard', phase: 'story', config }),
    });
    if (!response.ok) throw new Error('Failed to run season map wizard');
    return response.json();
  },

  // ============================================================
  // API Keys (v5.0 -- Phase 43)
  // ============================================================

  async createApiKey(data: ApiKeyCreate): Promise<ApiKeyCreateResponse> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/auth/api-keys`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error('Failed to create API key');
    return response.json();
  },

  async listApiKeys(): Promise<ApiKey[]> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/auth/api-keys`, {
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to list API keys');
    return response.json();
  },

  async revokeApiKey(keyId: string): Promise<void> {
    const response = await fetchWithTimeout(`${API_BASE_URL}/auth/api-keys/${keyId}`, {
      method: 'DELETE',
      headers: getHeaders(),
    });
    if (!response.ok) throw new Error('Failed to revoke API key');
  },

  // ============================================================
  // Episode context (bible + prior episodes carried into an episode)
  // ============================================================
  async getEpisodeContext(projectId: string): Promise<import('../types').EpisodeContext> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/projects/${projectId}/episode-context`,
      { headers: getHeaders() },
    );
    if (!response.ok) throw new Error('Failed to load episode context');
    return response.json();
  },

  // ============================================================
  // Socratic "hard questions"
  // ============================================================
  async getSocraticCurrent(projectId: string): Promise<import('../types').SocraticCurrent> {
    // Generation can take a while; allow extra time.
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/projects/${projectId}/socratic/current`,
      { headers: getHeaders() },
      90000,
    );
    if (!response.ok) throw new Error('Failed to load question');
    return response.json();
  },

  async answerSocratic(projectId: string, questionId: string, answer: string): Promise<import('../types').SocraticQuestion> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/projects/${projectId}/socratic/${questionId}/answer`,
      { method: 'POST', headers: getHeaders(), body: JSON.stringify({ answer }) },
    );
    if (!response.ok) throw new Error('Failed to save answer');
    return response.json();
  },

  async getSocraticHistory(projectId: string): Promise<{ questions: import('../types').SocraticQuestion[] }> {
    const response = await fetchWithTimeout(
      `${API_BASE_URL}/projects/${projectId}/socratic/history`,
      { headers: getHeaders() },
    );
    if (!response.ok) throw new Error('Failed to load history');
    return response.json();
  },
};
