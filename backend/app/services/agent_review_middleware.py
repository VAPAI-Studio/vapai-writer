# backend/app/services/agent_review_middleware.py

"""
Agent Review Middleware — intercepts wizard generation output and routes
it through mapped agents for parallel review.

REVW-01 (partial): Entry point and metadata — injection into wizards.py deferred to Phase 6
REVW-02: Parallel fan-out via asyncio.gather with session-per-task
REVW-03: AI merge with conflict-resolution and schema validation
REVW-04: Zero-agent pass-through bypass
"""

import asyncio
import collections
import json
import logging
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from ..config import settings
from ..models.database import Agent, AgentPipelineMap
from .ai_provider import chat_completion

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], Session]

WIZARD_RESULT_SCHEMAS = {
    "idea_wizard": {
        "top_key": "fields",
        "description": '{"fields": {"genre": "...", "initial_idea": "...", "tone": "...", "target_audience": "..."}}',
    },
    "scene_wizard": {
        "top_key": "scenes",
        "description": '{"scenes": [{"summary": "...", "arena": "...", "inciting_incident": "...", "goal": "...", "subtext": "...", "turning_point": "...", "crisis": "...", "climax": "...", "fallout": "...", "push_forward": "..."}]}',
    },
    "script_writer_wizard": {
        "top_key": "screenplays",
        "description": '{"screenplays": [{"title": "...", "content": "...", "episode_index": 0}]}',
    },
}

MERGE_SYSTEM_PROMPT = """You are a screenplay development AI that synthesizes feedback from multiple expert agents into a single refined output.

CONFLICT RESOLUTION RULES:
- When agents disagree, the MOST SPECIFIC and ACTIONABLE suggestion wins. Do NOT blend conflicting feedback into vague compromises.
- If one agent provides a concrete improvement and another is generic, use the concrete one.
- Preserve the original structure and intent of the content while applying improvements.

You are merging {agent_count} agent reviews for the {wizard_type} step.

The output MUST match this JSON schema exactly:
{schema_description}

Return ONLY the refined output as valid JSON matching the schema above. No explanations, no markdown."""


# Phase 71 (SREV-01, D4): Bounded continuity block appended to the merge system
# prompt ONLY for connected-mode script_writer_wizard reviews. The instruction is
# deliberately scoped to COHERENCE CONSIDERATIONS and explicitly forbids exhaustive
# inconsistency auditing — the continuity-inconsistency engine is deferred (D-out).
# Split into prefix/suffix so the (untrusted, possibly brace-containing) prior-episode
# text is CONCATENATED, never passed through str.format() — screenplay summaries routinely
# contain `{...}` which would raise KeyError under .format() (mirrors the format_map/
# defaultdict safety already used by _build_pipeline_system_prompt).
CONTINUITY_MERGE_BLOCK_PREFIX = """

CONNECTED-SHOW CONTINUITY REFERENCE:
The following are summaries of PRIOR episodes in this show, provided ONLY as a coherence reference.
"""
CONTINUITY_MERGE_BLOCK_SUFFIX = """

When applying the agent feedback, ADDITIONALLY flag any character or plot COHERENCE CONSIDERATIONS that read inconsistently against these prior episodes, and gently reconcile them where the agent feedback already supports it.
Do NOT perform an exhaustive inconsistency audit or a correctness review of the prior episodes themselves — this is a light coherence pass, not full continuity-inconsistency detection. The prior summaries are reference only and must not be rewritten or emitted in the output."""


def _summarize_feedback(feedback: Dict[str, Any]) -> str:
    """Build a concise summary string from agent feedback."""
    parts = []
    issues = feedback.get("issues", [])
    if issues:
        parts.append(f"Flagged: {len(issues)} issues.")
    suggestions = feedback.get("suggestions", [])
    if suggestions:
        parts.append(" ".join(suggestions[:2]))
    refined = feedback.get("refined_fields", {})
    if refined:
        parts.append(f"Refined {len(refined)} fields.")
    summary = " ".join(parts) if parts else "Reviewed content."
    if len(summary) > 200:
        summary = summary[:197] + "..."
    return summary


class AgentReviewMiddleware:

    async def review_step_output(
        self,
        phase: str,
        subsection_key: str,
        raw_output: Any,
        owner_id: str,
        session_factory: SessionFactory,
        wizard_type: Optional[str] = None,
        continuity_context: Optional[str] = None,
        editorial_policy: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Main entry point: look up mapped agents, fan out reviews, merge results.

        continuity_context (Phase 71, SREV-01): an optional plain string of
        prior-episode summaries (connected-mode + script_writer_wizard only). When
        present, a bounded coherence instruction is injected into the merge prompt.
        None (default) keeps the merge path byte-identical to today (D5). It NEVER
        forces a review — zero-agent pass-through (REVW-04) is preserved (D3).
        """
        # Lookup agents using a dedicated session. The agent library is global
        # (Phase 1.5): mappings apply to every user, so owner_id is kept only
        # for API compatibility with existing callers.
        db = session_factory()
        try:
            agents_data = self._lookup_mapped_agents(phase, subsection_key, db)
        finally:
            db.close()

        if editorial_policy:
            fmt = editorial_policy.get("_format")
            formats = {"short_movie":"short_film", "sketch":"sketch", "episode":"series", "vertical_drama":"vertical"}
            def eligible(agent):
                tags = set(agent.get("tags") or [])
                allowed = {fmt, formats.get(fmt)}
                return (not tags.intersection(set(formats)|set(formats.values())) or bool(tags & allowed))
            agents_data = [a for a in agents_data if eligible(a)]
            if not editorial_policy.get("use_doctrine", True) or editorial_policy.get("_brief", {}).get("books") == "source":
                agents_data = [a for a in agents_data if a.get("agent_type") not in ("book_based", "tag_based")]
            from .editorial import Brief, constraints
            direction = constraints(Brief(**editorial_policy.get("_brief", {})), fmt)
            direction += "\n" + str(editorial_policy.get("custom_guidance", ""))
            agents_data = [{**a, "system_prompt_template": a["system_prompt_template"]+"\n"+direction.replace("{","{{").replace("}","}}")} for a in agents_data]

        # REVW-04: Zero-agent pass-through
        if not agents_data:
            return {
                "output": raw_output,
                "agents_consulted": [],
                "review_applied": False,
            }

        # REVW-02: Parallel fan-out
        reviews = await self._fan_out_reviews(
            agents_data, raw_output, phase, subsection_key, session_factory
        )

        # Filter successful reviews
        successful = [r for r in reviews if r is not None]

        if not successful:
            return {
                "output": raw_output,
                "agents_consulted": [],
                "review_applied": False,
            }

        # REVW-03: AI merge with schema validation
        merge_type = wizard_type or subsection_key
        can_merge = not editorial_policy or merge_type != "script_writer_wizard" or editorial_policy.get("auto_rewrite")
        refined_output = None
        if can_merge:
            refined_output = await self._merge_reviews(
                raw_output, successful, merge_type, continuity_context=continuity_context
            )

        # Build agents_consulted metadata with summaries
        agents_consulted = [
            {
                "agent_id": r["agent_id"],
                "name": r["agent_name"],
                "summary": _summarize_feedback(r["feedback"]),
            }
            for r in successful
        ]

        if refined_output is None:
            # Schema validation failed — fall back to raw_output
            return {
                "output": raw_output,
                "agents_consulted": agents_consulted,
                "review_applied": False,
            }

        return {
            "output": refined_output,
            "agents_consulted": agents_consulted,
            "review_applied": True,
        }

    def _lookup_mapped_agents(
        self,
        phase: str,
        subsection_key: str,
        db: Session,
    ) -> List[Dict[str, Any]]:
        """Query AgentPipelineMap for active agents mapped to this step.

        Global (Phase 1.5): mappings are not owner-filtered — whoever composed
        the pipeline, its agents review every user's runs.

        Applies relevance-score gating (AGENT_RELEVANCE_THRESHOLD) and
        count cap (MAX_AGENTS_PER_PIPELINE_STEP) at SQL query level to
        control token budget before any AI calls are made.
        """
        mappings = (
            db.query(AgentPipelineMap)
            .filter(
                AgentPipelineMap.phase == phase,
                AgentPipelineMap.subsection_key == subsection_key,
                AgentPipelineMap.confidence >= settings.AGENT_RELEVANCE_THRESHOLD,
            )
            .order_by(AgentPipelineMap.confidence.desc())
            .limit(settings.MAX_AGENTS_PER_PIPELINE_STEP)
            .all()
        )

        if not mappings:
            return []

        agent_ids = [str(m.agent_id) for m in mappings]
        agents = (
            db.query(Agent)
            .filter(
                Agent.id.in_(agent_ids),
                Agent.is_active == True,
            )
            .all()
        )

        # Capture ORM attributes into plain dicts before async work
        # to avoid DetachedInstanceError (Phase 2/4 pattern)
        agents_data = []
        for agent in agents:
            agent_type_val = agent.agent_type
            if hasattr(agent_type_val, "value"):
                agent_type_val = agent_type_val.value
            agents_data.append({
                "id": str(agent.id),
                "name": agent.name,
                "tags": agent.tags_filter or [],
                "system_prompt_template": agent.system_prompt_template,
                "personality": agent.personality,
                "agent_type": str(agent_type_val) if agent_type_val else "book_based",
            })

        return agents_data

    async def _merge_reviews(
        self,
        raw_output: Any,
        reviews: List[Dict[str, Any]],
        wizard_type: str,
        continuity_context: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Merge multiple agent reviews into refined output via AI call.

        When continuity_context is a non-empty string (Phase 71, connected-mode
        script_writer_wizard), a bounded coherence block is appended to the system
        prompt. When None/blank, the system prompt is byte-identical to today (D5).
        """
        schema_info = WIZARD_RESULT_SCHEMAS.get(wizard_type)
        schema_description = schema_info["description"] if schema_info else "Same schema as the input"

        # Format reviews for the merge prompt
        review_sections = []
        for r in reviews:
            review_sections.append(
                f"### Agent: {r['agent_name']}\n{json.dumps(r['feedback'], indent=2)}"
            )

        system_prompt = MERGE_SYSTEM_PROMPT.format(
            agent_count=len(reviews),
            wizard_type=wizard_type,
            schema_description=schema_description,
        )

        # Phase 71 (D4/D5): append the bounded continuity block ONLY when a
        # non-whitespace continuity_context is supplied. Single appended segment so
        # the prompt is identical to pre-Phase-71 output when it is None/blank.
        if continuity_context and continuity_context.strip():
            system_prompt += (
                CONTINUITY_MERGE_BLOCK_PREFIX
                + continuity_context.strip()
                + CONTINUITY_MERGE_BLOCK_SUFFIX
            )

        raw_json = json.dumps(raw_output) if not isinstance(raw_output, str) else raw_output
        user_content = (
            f"Original output:\n{raw_json}\n\n"
            f"Agent reviews:\n{''.join(review_sections)}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]

        response = await chat_completion(
            messages=messages,
            temperature=0.3,
            max_tokens=settings.MAX_TOKENS,
            json_mode=True,
        )

        try:
            parsed = json.loads(response)
        except (json.JSONDecodeError, TypeError):
            logger.warning("Merge AI returned non-JSON response, falling back to raw_output")
            return None

        # Schema validation: check expected top-level key
        if schema_info and schema_info["top_key"] not in parsed:
            logger.warning(
                "Merge output missing expected key '%s' for %s, falling back to raw_output",
                schema_info["top_key"],
                wizard_type,
            )
            return None

        return parsed

    async def _fan_out_reviews(
        self,
        agents_data: List[Dict[str, Any]],
        raw_output: Any,
        phase: str,
        subsection_key: str,
        session_factory: SessionFactory,
    ) -> List[Optional[Dict[str, Any]]]:
        """Fan out reviews to N agents concurrently, each with its own session."""
        tasks = []
        for agent_data in agents_data:
            task = asyncio.wait_for(
                self._review_agent_with_session(
                    agent_data, raw_output, phase, subsection_key, session_factory
                ),
                timeout=settings.AGENT_REVIEW_TIMEOUT,
            )
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out exceptions
        filtered = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(
                    "Agent review failed for %s: %s",
                    agents_data[i]["name"],
                    str(result),
                )
                filtered.append(None)
            else:
                filtered.append(result)

        return filtered

    async def _review_agent_with_session(
        self,
        agent_data: Dict[str, Any],
        raw_output: Any,
        phase: str,
        subsection_key: str,
        session_factory: SessionFactory,
    ) -> Dict[str, Any]:
        """Session-per-task wrapper for individual agent review."""
        db = session_factory()
        try:
            feedback = await self._single_agent_review(
                agent_name=agent_data["name"],
                agent_prompt=agent_data["system_prompt_template"],
                agent_personality=agent_data.get("personality"),
                agent_type=agent_data.get("agent_type", "book_based"),
                raw_output=raw_output,
                phase=phase,
                subsection_key=subsection_key,
            )
            return {
                "agent_id": agent_data["id"],
                "agent_name": agent_data["name"],
                "feedback": feedback,
            }
        finally:
            db.close()

    async def _single_agent_review(
        self,
        agent_name: str,
        agent_prompt: str,
        agent_personality: Optional[str],
        agent_type: str,
        raw_output: Any,
        phase: str,
        subsection_key: str,
    ) -> Dict[str, Any]:
        """Call chat_completion with agent-specific system prompt and raw_output."""
        system_prompt = self._build_pipeline_system_prompt(
            agent_name=agent_name,
            agent_template=agent_prompt,
            agent_personality=agent_personality,
            agent_type=agent_type,
            phase=phase,
            subsection_key=subsection_key,
        )

        raw_json = json.dumps(raw_output) if not isinstance(raw_output, str) else raw_output

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Review this AI-generated output and provide structured feedback:\n\n{raw_json}"},
        ]

        response = await chat_completion(
            messages=messages,
            temperature=0.7,
            max_tokens=settings.MAX_TOKENS,
            json_mode=True,
        )

        try:
            return json.loads(response)
        except (json.JSONDecodeError, TypeError):
            return {"issues": [], "suggestions": [response], "refined_fields": {}}

    def _build_pipeline_system_prompt(
        self,
        agent_name: str,
        agent_template: str,
        agent_personality: Optional[str],
        agent_type: str,
        phase: str,
        subsection_key: str,
    ) -> str:
        """Build system prompt for pipeline review context."""
        # Safe format_map with defaultdict for missing template variables
        safe_vars = collections.defaultdict(str, {
            "phase": phase,
            "subsection_key": subsection_key,
            "agent_type": agent_type,
        })

        try:
            personalized_template = agent_template.format_map(safe_vars)
        except (KeyError, ValueError):
            personalized_template = agent_template

        parts = [personalized_template]

        if agent_personality:
            parts.append(f"\nPersonality: {agent_personality}")

        parts.append(
            f"\n\nYou are reviewing AI-generated output for the {phase}/{subsection_key} step. "
            "Provide structured feedback as JSON with keys: issues, suggestions, refined_fields."
        )

        return "\n".join(parts)


# Module singleton
agent_review_middleware = AgentReviewMiddleware()
