# backend/app/models/schemas.py

import enum
from pydantic import BaseModel, Field, ConfigDict, EmailStr, field_validator, model_validator
from typing import List, Optional, Dict
from datetime import datetime
from uuid import UUID
from .database import SectionType, ChecklistStatus, Framework, TemplateType, PhaseType, AgentType

# Base models
class ChecklistItemBase(BaseModel):
    prompt: str = Field(..., min_length=5, max_length=500)
    answer: Optional[str] = Field(default="", max_length=1000)
    status: ChecklistStatus = ChecklistStatus.PENDING
    order: int = Field(default=0, ge=0)

    @field_validator('prompt')
    def validate_prompt(cls, v):
        if not v.strip():
            raise ValueError("Prompt cannot be empty or just whitespace")
        return v.strip()

    @field_validator('answer')
    def validate_answer(cls, v):
        if v is None:
            return ""
        return v.strip()

class ChecklistItemCreate(ChecklistItemBase):
    pass

class ChecklistItem(ChecklistItemBase):
    id: UUID
    section_id: UUID
    
    model_config = ConfigDict(from_attributes=True)

class SectionBase(BaseModel):
    type: SectionType
    user_notes: Optional[str] = Field(default="", max_length=10000)

    @field_validator('user_notes')
    def validate_notes(cls, v):
        if v is None:
            return ""
        return v.strip()

class SectionCreate(SectionBase):
    pass

class SectionUpdate(BaseModel):
    user_notes: Optional[str] = Field(None, max_length=10000)

    @field_validator('user_notes')
    def validate_notes(cls, v):
        if v is None:
            return v
        return v.strip()

class Section(SectionBase):
    id: UUID
    project_id: UUID
    ai_suggestions: Dict = Field(default_factory=dict)
    updated_at: Optional[datetime] = None
    checklist_items: List[ChecklistItem] = Field(default_factory=list)
    
    model_config = ConfigDict(from_attributes=True)

class ProjectBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    framework: Framework = Framework.THREE_ACT

    @field_validator('title')
    def validate_title(cls, v):
        if not v.strip():
            raise ValueError("Title cannot be empty or just whitespace")
        return v.strip()

class ProjectCreate(ProjectBase):
    pass

class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    framework: Optional[Framework] = None
    storyboard_style: Optional[str] = Field(None, pattern=r'^(photorealistic|cinematic|animated)$')

    @field_validator('title')
    def validate_title(cls, v):
        if v is None:
            return v
        if not v.strip():
            raise ValueError("Title cannot be empty or just whitespace")
        return v.strip()

class Project(ProjectBase):
    id: UUID
    owner_id: UUID
    framework: Optional[Framework] = None  # Nullable for template-based projects
    template: Optional[TemplateType] = None
    current_phase: Optional[str] = None
    template_config: Dict = Field(default_factory=dict)
    storyboard_style: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    show_id: Optional[UUID] = None
    episode_number: Optional[int] = None
    # Read-only staleness flag (D-04). The episode_summary TEXT stays internal and
    # is intentionally NOT exposed here; only this boolean is surfaced from the ORM.
    episode_summary_stale: bool = False
    sections: List[Section] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)

# Review models
class ReviewRequest(BaseModel):
    section_id: UUID
    text: str = Field(..., min_length=20, max_length=10000)
    framework: Framework = Framework.THREE_ACT

    @field_validator('text')
    def validate_text(cls, v):
        if not v.strip():
            raise ValueError("Review text cannot be empty or just whitespace")
        if len(v.strip()) < 20:
            raise ValueError("Review text must be at least 20 characters for meaningful analysis")
        return v.strip()

class ReviewResponse(BaseModel):
    issues: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)

# Auth models
class User(BaseModel):
    id: UUID
    email: EmailStr
    display_name: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    display_name: Optional[str] = Field(None, max_length=255)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)

class UserUpdate(BaseModel):
    display_name: Optional[str] = Field(None, max_length=255)

class MagicLinkRequest(BaseModel):
    email: EmailStr

class MagicLinkResponse(BaseModel):
    message: str
    magic_link: str  # In production, this would be sent via email


# ============================================================
# Book schemas
# ============================================================

class BookResponse(BaseModel):
    active: bool = True
    index_entries: int = 0
    id: UUID
    title: str
    author: Optional[str] = None
    filename: str
    file_type: str
    file_size_bytes: int
    status: str
    processing_step: Optional[str] = None
    total_chunks: int = 0
    total_concepts: int = 0
    processing_error: Optional[str] = None
    uploaded_at: datetime
    processed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class BookUploadResponse(BaseModel):
    id: str
    status: str
    message: str


# ============================================================
# Concept schemas
# ============================================================

class ConceptResponse(BaseModel):
    id: UUID
    name: str
    definition: str
    chapter_source: Optional[str] = None
    page_range: Optional[str] = None
    examples: List[Dict] = Field(default_factory=list)
    actionable_questions: List[str] = Field(default_factory=list)
    section_relevance: Dict = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    quality_score: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class ConceptRelationshipResponse(BaseModel):
    source_concept: str
    target_concept: str
    relationship: str
    description: Optional[str] = None


# ============================================================
# Agent schemas
# ============================================================

class AgentCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    system_prompt_template: str = Field(..., min_length=50)
    personality: Optional[str] = None
    color: str = Field(default="#6366f1", pattern=r'^#[0-9a-fA-F]{6}$')
    icon: str = Field(default="book", max_length=50)
    agent_type: AgentType = AgentType.BOOK_BASED
    tags_filter: List[str] = Field(default_factory=list)


class AgentUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    system_prompt_template: Optional[str] = Field(None, min_length=50)
    personality: Optional[str] = None
    color: Optional[str] = Field(None, pattern=r'^#[0-9a-fA-F]{6}$')
    icon: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None
    agent_type: Optional[AgentType] = None
    tags_filter: Optional[List[str]] = None


class AgentResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str] = None
    personality: Optional[str] = None
    color: str
    icon: str
    is_active: bool
    is_default: bool
    agent_type: str = "book_based"
    tags_filter: List[str] = Field(default_factory=list)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================
# Chat schemas
# ============================================================

class ChatSessionCreate(BaseModel):
    agent_id: UUID
    project_id: UUID
    title: Optional[str] = None


class ChatSessionResponse(BaseModel):
    id: UUID
    agent_id: UUID
    project_id: UUID
    title: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ChatMessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)
    field_context: Optional[Dict] = None

    @field_validator('content')
    def validate_content(cls, v):
        if not v.strip():
            raise ValueError("Message cannot be empty")
        return v.strip()


class ChatReviewRequest(BaseModel):
    section_id: UUID


class BookReferenceSchema(BaseModel):
    concept_name: Optional[str] = None
    book_title: Optional[str] = None
    chapter: Optional[str] = None
    page: Optional[str] = None


class ChatMessageResponse(BaseModel):
    id: UUID
    role: str
    content: str
    message_type: str = "chat"
    book_references: List[BookReferenceSchema] = Field(default_factory=list)
    consulted_agents: List[Dict] = Field(default_factory=list)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ============================================================
# Multi-agent review schemas
# ============================================================

class MultiAgentReviewRequest(BaseModel):
    section_id: UUID
    text: str = Field(..., min_length=20, max_length=10000)
    framework: Framework = Framework.THREE_ACT
    agent_ids: Optional[List[UUID]] = None

    @field_validator('text')
    def validate_text(cls, v):
        if not v.strip():
            raise ValueError("Review text cannot be empty")
        return v.strip()


class AgentReviewResult(BaseModel):
    agent_id: str
    agent_name: str
    agent_color: str
    agent_icon: str
    issues: List[str] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    book_references: List[Dict] = Field(default_factory=list)
    status: str
    error: Optional[str] = None


class ReviewSummary(BaseModel):
    total_agents: int
    completed: int
    errors: int
    total_issues: int
    total_suggestions: int


class MultiAgentReviewResponse(BaseModel):
    agent_reviews: List[AgentReviewResult]
    summary: ReviewSummary


# ============================================================
# Template system schemas
# ============================================================

class TemplateListItem(BaseModel):
    id: str
    name: str
    description: str
    icon: str


class ProjectCreateV2(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    template: TemplateType

    @field_validator('title')
    def validate_title(cls, v):
        if not v.strip():
            raise ValueError("Title cannot be empty or just whitespace")
        return v.strip()


class ProjectResponseV2(BaseModel):
    id: UUID
    owner_id: UUID
    title: str
    template: Optional[TemplateType] = None
    current_phase: Optional[str] = None
    template_config: Dict = Field(default_factory=dict)
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PhaseDataUpdate(BaseModel):
    content: Dict = Field(default_factory=dict)


class PhaseDataResponse(BaseModel):
    id: UUID
    project_id: UUID
    phase: str
    subsection_key: str
    content: Dict = Field(default_factory=dict)
    ai_suggestions: Dict = Field(default_factory=dict)
    sort_order: int = 0
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ListItemCreate(BaseModel):
    item_type: str = Field(..., max_length=50)
    content: Dict = Field(default_factory=dict)
    sort_order: Optional[int] = None


class ListItemUpdate(BaseModel):
    content: Optional[Dict] = None
    status: Optional[str] = None


class ListItemResponse(BaseModel):
    id: UUID
    phase_data_id: UUID
    item_type: str
    sort_order: int
    content: Dict = Field(default_factory=dict)
    ai_suggestions: Dict = Field(default_factory=dict)
    status: str = "draft"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ReorderItem(BaseModel):
    id: UUID
    sort_order: int


class ReorderRequest(BaseModel):
    items: List[ReorderItem]


class AISessionCreate(BaseModel):
    project_id: UUID
    phase: str
    subsection_key: str
    context_item_id: Optional[UUID] = None


class AISessionResponse(BaseModel):
    id: UUID
    project_id: UUID
    phase: str
    subsection_key: str
    context_item_id: Optional[UUID] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AIMessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=10000)
    mode: str = Field(default="brainstorm", pattern="^(brainstorm|action)$")
    allow_field_suggestions: bool = False
    # One-conversation-per-project: the ACTIVE section travels per message (the
    # session no longer pins it). Omitted -> fall back to the session's stored
    # section, so older clients keep working.
    phase: Optional[str] = None
    subsection_key: Optional[str] = None
    context_item_id: Optional[UUID] = None

    @field_validator('content')
    def validate_content(cls, v):
        if not v.strip():
            raise ValueError("Message cannot be empty")
        return v.strip()


class AIMessageResponse(BaseModel):
    id: UUID
    session_id: UUID
    role: str
    content: str
    message_type: str = "chat"
    metadata: Dict = Field(default_factory=dict, validation_alias="metadata_")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class WizardRunRequest(BaseModel):
    # Exactly one of project_id / season_id (Phase 4: season-scoped season_map_wizard).
    project_id: Optional[UUID] = None
    season_id: Optional[UUID] = None
    wizard_type: str = Field(..., max_length=50)
    phase: str
    config: Dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def exactly_one_scope(self):
        if bool(self.project_id) == bool(self.season_id):
            raise ValueError("Provide exactly one of project_id or season_id")
        return self


class WizardRunResponse(BaseModel):
    id: UUID
    project_id: Optional[UUID] = None
    season_id: Optional[UUID] = None
    wizard_type: str
    phase: str
    status: str
    config: Dict = Field(default_factory=dict)
    result: Dict = Field(default_factory=dict)
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    agents_consulted: List[Dict] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def extract_agents_consulted(self):
        """Extract agents_consulted from result._meta for convenient access."""
        if not self.agents_consulted and self.result:
            meta = self.result.get("_meta", {})
            self.agents_consulted = meta.get("agents_consulted", [])
        return self


class FillBlanksRequest(BaseModel):
    project_id: UUID
    phase: str
    subsection_key: str
    item_id: Optional[UUID] = None
    field_key: Optional[str] = None


class YoloFillRequest(BaseModel):
    project_id: UUID


class GiveNotesRequest(BaseModel):
    project_id: UUID
    phase: str
    subsection_key: str
    item_id: Optional[UUID] = None


class AnalyzeStructureRequest(BaseModel):
    project_id: UUID
    phase: str
    subsection_key: str


class AIActionResponse(BaseModel):
    content: Dict = Field(default_factory=dict)
    notes: List[str] = Field(default_factory=list)


class ScreenplayContentUpdate(BaseModel):
    content: str = ""
    formatted_content: Dict = Field(default_factory=dict)


class ScreenplayContentResponse(BaseModel):
    id: UUID
    project_id: UUID
    list_item_id: Optional[UUID] = None
    content: str = ""
    formatted_content: Dict = Field(default_factory=dict)
    version: int = 1
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ============================================================
# Phase 49 — Side-by-side scene compare (EVAL-01)
# ============================================================

class RegenerateSceneRequest(BaseModel):
    """Request to regenerate ONE scene by episode_index via the improved path."""
    project_id: UUID
    phase: str = "write"
    episode_index: int


class RegenerateSceneResponse(BaseModel):
    """Preview of a regenerated scene. Built from the service dict — NOT an ORM
    row, so no from_attributes. May carry an `error` when generation failed."""
    title: str
    content: str
    episode_index: int
    error: Optional[str] = None


class KeepSceneVersionRequest(BaseModel):
    base_revision: Optional[str] = None
    """Request to persist a chosen scene version into screenplays[episode_index]."""
    project_id: UUID
    phase: str = "write"
    episode_index: int
    title: str
    content: str


# ============================================================
# Snippet schemas (Phase 1 — Snippet Manager)
# ============================================================

class SnippetResponse(BaseModel):
    """Single chunk returned in list or after edit/create."""
    id: str
    book_id: str
    chunk_index: int
    content: str
    token_count: int
    chapter_title: Optional[str] = None
    page_number: Optional[int] = None
    is_deleted: bool
    is_user_created: bool
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class SnippetListResponse(BaseModel):
    """Paginated list of snippets."""
    items: List[SnippetResponse]
    total: int
    page: int
    per_page: int
    pages: int


class SnippetEdit(BaseModel):
    """Body for PATCH /api/books/{book_id}/snippets/{chunk_id}."""
    content: str = Field(..., min_length=1, max_length=50000)


class SnippetCreate(BaseModel):
    """Body for POST /api/books/{book_id}/snippets."""
    content: str = Field(..., min_length=1, max_length=50000)
    chapter_title: Optional[str] = Field(None, max_length=500)
    page_number: Optional[int] = Field(None, ge=1)


# ============================================================
# Snippet Manager schemas (Phase 2 — /api/snippets endpoint)
# Distinct from SnippetResponse (Phase 1 BookChunk-based)
# ============================================================

class SnippetManagerResponse(BaseModel):
    id: str
    book_id: str
    chapter_title: Optional[str] = None
    page_number: Optional[int] = None
    content: str
    justification: Optional[str] = None
    concept_ids: list = []
    concept_names: list = []
    token_count: int
    is_deleted: bool
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class SnippetManagerListResponse(BaseModel):
    items: List[SnippetManagerResponse]
    total: int
    page: int
    per_page: int
    pages: int
    book_status: str


# ============================================================
# Pipeline Map schemas (Phase 1 — DB Foundation)
# Used by Phase 3 GET /api/agents/pipeline-map endpoint.
# ============================================================

class PipelineMapEntry(BaseModel):
    """Single agent-to-step mapping row. Enables ORM round-trips and list serialization."""
    id: UUID
    owner_id: UUID
    agent_id: UUID
    phase: str
    subsection_key: str
    confidence: float = 0.0
    rationale: Optional[str] = None
    pipeline_dirty: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PipelineMapResponse(BaseModel):
    """Response shape for GET /api/agents/pipeline-map (Phase 3 endpoint).
    Flat list of entries; frontend or Phase 3 logic groups by phase/subsection_key."""
    owner_id: UUID
    entries: List[PipelineMapEntry] = Field(default_factory=list)
    total_mappings: int = 0

    model_config = ConfigDict(from_attributes=True)


# ============================================================
# Breakdown Schemas (v2.0 — Phase 9 Data Foundation)
# ============================================================

class BreakdownElementCreate(BaseModel):
    category: str = Field(..., pattern="^(character|location|prop|wardrobe|vehicle|set_dressing|animal|sfx|makeup_hair|extras)$")
    name: str = Field(..., min_length=1, max_length=500)
    description: str = ""
    metadata: Dict = Field(default_factory=dict)


class BreakdownElementUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    metadata: Optional[Dict] = None


class SceneLinkResponse(BaseModel):
    id: UUID
    scene_item_id: UUID
    context: str = ""
    source: str
    scene_title: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class BreakdownElementResponse(BaseModel):
    id: UUID
    project_id: UUID
    category: str
    name: str
    description: str
    metadata: Dict = Field(default_factory=dict, validation_alias="metadata_")
    source: str
    user_modified: bool
    is_deleted: bool
    sort_order: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    scene_links: List[SceneLinkResponse] = Field(default_factory=list)
    synced_to_characters: bool = False

    model_config = ConfigDict(from_attributes=True)


class BreakdownRunResponse(BaseModel):
    id: UUID
    project_id: UUID
    status: str
    config: Dict = Field(default_factory=dict)
    result_summary: Dict = Field(default_factory=dict)
    elements_created: int = 0
    elements_updated: int = 0
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class BreakdownSummaryResponse(BaseModel):
    project_id: UUID
    is_stale: bool
    total_elements: int
    counts_by_category: Dict[str, int] = Field(default_factory=dict)
    last_run: Optional[BreakdownRunResponse] = None


class SceneLinkCreate(BaseModel):
    scene_item_id: UUID
    context: str = ""


# ============================================================
# Shotlist Schemas (v3.0 -- Phase 17 Data Foundation)
# ============================================================

class ScriptRange(BaseModel):
    scene_index: int = 0
    start_offset: int = 0
    end_offset: int = 0
    content_hash: str = ""


class ShotCreate(BaseModel):
    scene_item_id: Optional[UUID] = None
    shot_number: int = Field(default=1, ge=1)
    script_text: str = ""
    script_range: Optional[Dict] = Field(default_factory=dict)
    fields: Dict = Field(default_factory=dict)
    sort_order: Optional[int] = None
    source: str = Field(default="user", pattern="^(user|ai)$")
    ai_generated: bool = False


class ShotUpdate(BaseModel):
    scene_item_id: Optional[UUID] = None
    shot_number: Optional[int] = Field(None, ge=1)
    script_text: Optional[str] = None
    script_range: Optional[Dict] = None
    fields: Optional[Dict] = None
    sort_order: Optional[int] = None


class ShotResponse(BaseModel):
    id: UUID
    project_id: UUID
    scene_item_id: Optional[UUID] = None
    shot_number: int
    script_text: str = ""
    script_range: Dict = Field(default_factory=dict)
    fields: Dict = Field(default_factory=dict)
    sort_order: int = 0
    source: str = "user"
    user_modified: bool = False
    ai_generated: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ShotElementCreate(BaseModel):
    element_id: UUID


class ShotElementResponse(BaseModel):
    id: UUID
    shot_id: UUID
    element_id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssetMediaCreate(BaseModel):
    element_id: Optional[UUID] = None
    shot_id: Optional[UUID] = None
    file_type: str = Field(..., pattern="^(image|audio)$")
    original_filename: str = Field(..., min_length=1, max_length=500)
    file_size_bytes: int = Field(..., ge=0)


class AssetMediaResponse(BaseModel):
    id: UUID
    project_id: UUID
    element_id: Optional[UUID] = None
    shot_id: Optional[UUID] = None
    file_type: str
    file_path: str
    thumbnail_path: Optional[str] = None
    original_filename: str
    file_size_bytes: int = 0
    metadata: Dict = Field(default_factory=dict, validation_alias="metadata_")
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


# ============================================================
# Breakdown Chat (v3.0 — Phase 24)
# ============================================================

class BreakdownChatShotContext(BaseModel):
    id: str
    shot_number: int
    scene_item_id: Optional[str] = None
    fields: Dict = Field(default_factory=dict)
    source: str = "user"


class BreakdownChatElementContext(BaseModel):
    id: str
    category: str
    name: str
    description: str = ""


class BreakdownChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class BreakdownChatRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=10000)
    message_history: List[BreakdownChatMessage] = Field(default_factory=list)
    shots_context: List[BreakdownChatShotContext] = Field(default_factory=list)
    elements_context: List[BreakdownChatElementContext] = Field(default_factory=list)


# ============================================================
# Storyboard Schemas (v3.2 -- Phase 29)
# ============================================================

class StoryboardFrameResponse(BaseModel):
    id: UUID
    shot_id: UUID
    file_path: str
    thumbnail_path: Optional[str] = None
    file_type: str
    is_selected: bool = False
    generation_source: str = "user"
    generation_style: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class StoryboardFrameUpdate(BaseModel):
    is_selected: Optional[bool] = None


# ============================================================
# Show Schemas (v4.2 -- Phase 36)
# ============================================================

class ContinuityMode(str, enum.Enum):
    """App-layer continuity mode for a show (v10.0 -- Phase 67, D-03).

    Stored as VARCHAR on shows.continuity_mode (NOT a PG Enum) so new modes
    need no ALTER TYPE migration. Default is anthology (D-01: zero behavior
    change on upgrade). Follows the existing Framework str-enum convention.
    """
    CONNECTED = "connected"
    ANTHOLOGY = "anthology"
    STANDALONE = "standalone"


class ShowCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(default="", max_length=5000)
    continuity_mode: ContinuityMode = ContinuityMode.ANTHOLOGY

    @field_validator('title')
    def validate_title(cls, v):
        if not v.strip():
            raise ValueError("Title cannot be empty or just whitespace")
        return v.strip()


class ShowUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, max_length=5000)
    continuity_mode: Optional[ContinuityMode] = None

    @field_validator('title')
    def validate_title(cls, v):
        if v is None:
            return v
        if not v.strip():
            raise ValueError("Title cannot be empty or just whitespace")
        return v.strip()


class ShowResponse(BaseModel):
    id: UUID
    owner_id: UUID
    title: str
    description: str
    continuity_mode: ContinuityMode
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class RegularCastMember(BaseModel):
    """One fixed-roster character in the series bible (structured, Migration 018)."""
    name: str = Field(default="", max_length=255)
    role: str = Field(default="", max_length=2000)
    arc: str = Field(default="", max_length=5000)


class BibleUpdate(BaseModel):
    """Request body for PUT /api/shows/{id}/bible. All fields optional for partial updates."""
    bible_characters: Optional[str] = Field(None, max_length=50000)
    bible_world_setting: Optional[str] = Field(None, max_length=50000)
    bible_season_arc: Optional[str] = Field(None, max_length=50000)
    bible_tone_style: Optional[str] = Field(None, max_length=50000)
    bible_central_premise: Optional[str] = Field(None, max_length=50000)
    bible_story_engine: Optional[str] = Field(None, max_length=50000)
    bible_series_questions: Optional[str] = Field(None, max_length=50000)
    bible_regular_cast: Optional[List[RegularCastMember]] = Field(None, max_length=50)
    episode_duration_minutes: Optional[int] = Field(None, ge=1, le=480)


class BibleResponse(BaseModel):
    """Response for GET/PUT /api/shows/{id}/bible."""
    show_id: UUID
    bible_characters: str = ""
    bible_world_setting: str = ""
    bible_season_arc: str = ""
    bible_tone_style: str = ""
    bible_central_premise: str = ""
    bible_story_engine: str = ""
    bible_series_questions: str = ""
    bible_regular_cast: List[RegularCastMember] = Field(default_factory=list)
    episode_duration_minutes: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class BibleWizardRequest(BaseModel):
    """Seed for the Series Bible Wizard (POST /api/shows/{id}/bible/wizard).
    All optional — the wizard also grounds on the show's current partial bible."""
    logline: Optional[str] = Field(None, max_length=5000)
    genre: Optional[str] = Field(None, max_length=255)
    tone: Optional[str] = Field(None, max_length=255)
    custom_guidance: Optional[str] = Field(None, max_length=5000)


class BibleWizardResponse(BaseModel):
    """AI-proposed bible drafts. Preview only — nothing is written; the client
    applies the accepted fields via PUT /api/shows/{id}/bible (shape matches
    BibleUpdate)."""
    bible_central_premise: str = ""
    bible_story_engine: str = ""
    bible_series_questions: str = ""
    bible_regular_cast: List[RegularCastMember] = Field(default_factory=list)
    bible_characters: str = ""
    bible_world_setting: str = ""
    bible_season_arc: str = ""
    bible_tone_style: str = ""


class EpisodeTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_ids: list[UUID] = Field(min_length=1)

    @model_validator(mode="after")
    def distinct_projects(self):
        if len(set(self.project_ids)) != len(self.project_ids):
            raise ValueError("Each project ID must appear only once")
        return self


class EpisodeCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    episode_number: Optional[int] = Field(None, ge=1)
    # Template-based creation (new default). Episodes scaffold phase_data like films.
    template: TemplateType = TemplateType.SHORT_MOVIE
    # Legacy/classic framework is deprecated and no longer offered in the UI; kept
    # optional so old clients don't 422. Ignored when template is used.
    framework: Optional[Framework] = None

    @field_validator('title')
    def validate_title(cls, v):
        if not v.strip():
            raise ValueError("Title cannot be empty or just whitespace")
        return v.strip()


# ============================================================
# Season / Episode-slot Schemas (Phase 4 -- capa de temporada)
# ============================================================

class SeasonCreate(BaseModel):
    number: Optional[int] = Field(None, ge=1)  # auto next-per-show when omitted
    title: str = Field(default="", max_length=255)
    arc_summary: str = Field(default="", max_length=50000)


class SeasonUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    arc_summary: Optional[str] = Field(None, max_length=50000)
    status: Optional[str] = Field(None, pattern="^(planning|active|complete)$")


class SeasonResponse(BaseModel):
    id: UUID
    show_id: UUID
    number: int
    title: str = ""
    arc_summary: str = ""
    status: str = "planning"
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class EpisodeSlotCreate(BaseModel):
    slot_number: Optional[int] = Field(None, ge=1)  # auto next-per-season when omitted
    title: str = Field(default="", max_length=255)
    logline: str = Field(default="", max_length=10000)
    arc_function: str = Field(default="", max_length=10000)
    character_states: Dict[str, str] = Field(default_factory=dict)
    cliffhanger: str = Field(default="", max_length=10000)
    notes: str = Field(default="", max_length=10000)


class EpisodeSlotUpdate(BaseModel):
    slot_number: Optional[int] = Field(None, ge=1)
    # Manual episode<->slot assignment: link an EXISTING episode to this slot
    # (explicit null unlinks). Validated in the endpoint (ownership, same show,
    # not linked to another slot).
    project_id: Optional[UUID] = None
    title: Optional[str] = Field(None, max_length=255)
    logline: Optional[str] = Field(None, max_length=10000)
    arc_function: Optional[str] = Field(None, max_length=10000)
    character_states: Optional[Dict[str, str]] = None
    cliffhanger: Optional[str] = Field(None, max_length=10000)
    notes: Optional[str] = Field(None, max_length=10000)
    plan_stale: Optional[bool] = None  # reconcile-accept clears it


class EpisodeSlotResponse(BaseModel):
    id: UUID
    season_id: UUID
    slot_number: int
    title: str = ""
    logline: str = ""
    arc_function: str = ""
    character_states: Dict[str, str] = Field(default_factory=dict)
    cliffhanger: str = ""
    notes: str = ""
    project_id: Optional[UUID] = None
    plan_stale: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class SeasonDetailResponse(SeasonResponse):
    """Season plus its slots ordered by slot_number (GET /api/seasons/{id})."""
    slots: List[EpisodeSlotResponse] = Field(default_factory=list)


class SlotCreateEpisodeRequest(BaseModel):
    """Body for POST /api/slots/{slot_id}/create-episode. Title defaults to the
    slot's working title; template defaults to the series format."""
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    template: TemplateType = TemplateType.EPISODE


class SlotReconcileResponse(BaseModel):
    """AI proposal for updating a stale slot plan from the written episode's
    summary. Preview only -- nothing is written; the client applies via PUT slot."""
    slot_id: UUID
    episode_summary: str
    proposal: Dict = Field(default_factory=dict)


# ============================================================
# API Key Schemas (v5.0 -- Phase 43)
# ============================================================

class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    scopes: List[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None


class ApiKeyCreateResponse(BaseModel):
    """Returned ONLY on creation -- includes the full key."""
    id: UUID
    name: str
    key: str  # Full sa_<prefix>_<secret> -- shown exactly once
    key_prefix: str
    scopes: List[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ApiKeyResponse(BaseModel):
    """Returned on list/get -- NO secret."""
    id: UUID
    name: str
    key_prefix: str
    scopes: List[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None
    created_at: datetime
    last_used_at: Optional[datetime] = None
    request_count: int = 0
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
