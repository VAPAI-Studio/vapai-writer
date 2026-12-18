# backend/app/services/template_ai_service.py

import json
import logging
from typing import Dict, List, Optional

from ..config import settings
from ..templates import get_template
from ..utils.screenplay_split import clean_generated_headings
from . import doctrine_service, dramatic_action, editorial, rehearsal
from .ai_provider import OutputTruncated, chat_completion, chat_completion_stream

logger = logging.getLogger(__name__)

CONTINUITY_RULE = """Use a single slugline for uninterrupted action in one place and time.
Keep changes of tactic, entrances, escalation and resolution inside the scene.
When continuing the same action, go straight to new action or dialogue. Never repeat
the heading, add a CONTINUOUS slug or invent a time jump just to mark a beat.
Keep headings for actual changes of location, time, and returns after a cutaway."""

ENDING_RULE = """Pay off the central dramatic question posed by the original premise.
A dilemma in a logline is a question for the film to answer. Show which course the character took
and let us see or hear the immediate result. For a physical predicament, show its actual outcome.
Starting to act, a look, or a clever line alone can still leave the decisive action missing.
If the action depends on another person, track the intended recipient and the order of events.
Telling someone what you plan to say is not the same as delivering the message to its recipient.
Test the ending without the outline: can the audience tell what actually happened? Replace the weak beat
and cut on the first satisfying payoff. Avoid a second ending, a lesson or a summary.
Respect any explicit instruction to cut earlier, keep an exact last line, end on a joke, leave a question
open or use a cliffhanger. Do not infer that instruction from the outline's own indecision."""


def _check_closure(data, scene_text):
    """A confident score cannot override missing or reversed evidence on the page."""
    check = data.get("ending_check")
    notes = data["notes"]
    text = " ".join(scene_text.split())

    def locate(value):
        if not isinstance(value, str):
            return None
        fragment = " ".join(value.strip(' «»“”"').split())
        if not fragment or text.count(fragment) != 1:
            return None
        return text.index(fragment), len(fragment)

    if not isinstance(check, dict):
        check = {}
    status = check.get("status")
    evidence = locate(check.get("evidence"))
    prior = check.get("prerequisite")
    start = locate(prior)
    if (not evidence or (prior and not start)
            or status not in ("pending", "overextended", "paid", "explicit_open")):
        data.pop("ending_check", None)
        data["closure"] = None
        notes["closure"] = "No se pudo verificar el cierre con una cita única del borrador. Revisá la última acción."
    elif status != "explicit_open" and start and start[0] + start[1] > evidence[0]:
        data["closure"] = min(3, data["closure"])
        check["status"] = "pending"
        check.pop("outcome", None)
        notes["closure"] = (
            f"«{check['evidence']}» aparece antes de «{prior}». "
            "Comprobá el orden y mostrá la consecuencia cuando ya pueda ocurrir."
        )
    elif status in ("pending", "overextended"):
        data["closure"] = min(3, data["closure"])


def _read_episode_text_by_index(db, project_id) -> str:
    from .screenplays import read_document
    return read_document(db, project_id)


class TemplateAIService:

    def _build_project_context(
        self,
        project_data: Dict,
        template_id: str,
        list_items: Optional[Dict[str, list]] = None,
        project_title: Optional[str] = None,
        bible_context: Optional[str] = None,
    ) -> str:
        """Build comprehensive project context string from all phase data and list items."""
        template = get_template(template_id)
        context_parts = []
        if bible_context:
            context_parts.append(bible_context)
            context_parts.append("---")
        if project_title:
            context_parts.append(f"Project: {project_title}")
        context_parts.append(f"Template: {template['name']}")

        for phase_key, subsections in project_data.items():
            if isinstance(subsections, dict):
                for sub_key, content in subsections.items():
                    if content and isinstance(content, dict):
                        filled = {k: v for k, v in content.items() if v}
                        if filled:
                            context_parts.append(f"\n## {phase_key} > {sub_key}")
                            for field_key, value in filled.items():
                                context_parts.append(f"- {field_key}: {value}")

                    # Render list items for this subsection if any
                    items_key = f"{phase_key}.{sub_key}"
                    if list_items and items_key in list_items:
                        items = list_items[items_key]
                        if items:
                            context_parts.append(f"\n## {phase_key} > {sub_key} (items)")
                            for item in items:
                                item_type = item.get("item_type", "item")
                                name = item.get("name", f"{item_type}")
                                context_parts.append(f"\n### {item_type}: {name}")
                                for k, v in item.items():
                                    if v and k not in ("item_type",):
                                        context_parts.append(f"- {k}: {v}")

        return "\n".join(context_parts)

    async def wizard_generate(
        self,
        wizard_type: str,
        config: Dict,
        project_context: str,
        template_id: str
    ) -> Dict:
        """Run a wizard generation (beats, episodes, scenes, scripts)."""
        template = get_template(template_id)

        if wizard_type == "idea_wizard":
            return await self._generate_idea(config, project_context, template)
        elif wizard_type == "scene_wizard":
            return await self._generate_scenes(config, project_context, template)
        elif wizard_type == "script_writer_wizard":
            return await self._generate_scripts(config, project_context, template)
        else:
            raise ValueError(f"Unknown wizard type: {wizard_type}")

    async def _generate_idea(self, config: Dict, project_context: str, template: Dict) -> Dict:
        """Take partial idea fields and generate a fully fleshed-out idea."""
        genre = config.get("genre", "")
        initial_idea = config.get("initial_idea", "")
        tone = config.get("tone", "")
        target_audience = config.get("target_audience", "")
        runtime_target = config.get("runtime_target", "")
        guidance = config.get("custom_guidance", "")

        current_values = {
            k: v for k, v in {
                "genre": genre, "initial_idea": initial_idea, "tone": tone,
                "target_audience": target_audience, "runtime_target": runtime_target,
            }.items() if v
        }

        prompt = f"""You are an expert screenwriting development partner.

## Project Context
{project_context}

## Current Idea Fields
{json.dumps(current_values, indent=2) if current_values else "No fields filled in yet."}

{f'Custom guidance: {guidance}' if guidance else ''}

## Task
Based on whatever the user has provided (even if it's very little), generate a fully developed story idea. Fill in or expand ALL of the following fields:

- genre: The genre(s) of the story
- initial_idea: A compelling 2-3 paragraph story concept that captures the core premise, central conflict, and what makes it unique
- tone: The overall tone and mood
- target_audience: Who this story is for and why it will appeal to them

If the user already provided values, enhance and expand them rather than replacing. If fields are empty, create compelling content that fits with whatever else has been provided.

Return a JSON object with exactly these keys: "genre", "initial_idea", "tone", "target_audience"."""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are an expert screenwriting development partner. Return valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.8,
                max_tokens=2000,
                json_mode=True,
            )
            result = json.loads(text)
            return {"fields": result}
        except Exception as e:
            logger.error(f"Idea generation error: {e}")
            return {"fields": {}, "error": str(e)}

    async def generate_cast(
        self,
        card_groups: List[Dict],
        project_context: str,
        guidance: str = "",
    ) -> Dict:
        """Generate the FULL cast for a project's `story > characters` subsection
        in one call (MCP story_develop path).

        card_groups is the template's repeatable_cards config: one group per
        item_type (protagonist / antagonist / supporting) with min/max counts and
        the fields each card carries. Returns {"characters": [{item_type, name,
        <fields>...}]} ready to persist as ListItems, or {"characters": [],
        "error": ...} on failure. Every character gets a DISTINCT dialogue_style —
        that field is what the scene/script prompts later use to keep voices apart.
        """
        if not card_groups:
            return {"characters": []}

        group_lines = []
        for g in card_groups:
            item_type = g.get("item_type", g.get("key", "character"))
            fields = g.get("fields", [])
            field_desc = "; ".join(
                f"{f['key']}: {f.get('placeholder') or f.get('label') or f['key']}"
                for f in fields if f.get("key")
            )
            group_lines.append(
                f"- item_type \"{item_type}\" ({g.get('label', item_type)}): "
                f"between {g.get('min_items', 0)} and {g.get('max_items', 1)} characters. "
                f"Fields: {field_desc}"
            )
        groups_block = "\n".join(group_lines)

        prompt = f"""You are an expert screenwriting development partner casting a story.

## Project Context
{project_context}

{f'## Guidance{chr(10)}{guidance}{chr(10)}' if guidance else ''}
## Task
Create the complete cast this story needs — no more. Use the groups and field
definitions below exactly:
{groups_block}

Rules:
- Every character must earn their place: a function in the plot AND a pressure on the protagonist.
- If the antagonistic force in the context is a person, cast them as the antagonist; if it is a system or circumstance, cast the human who embodies it.
- dialogue_style must be CONCRETE and DIFFERENT for every character: register (formal/slang), sentence length and rhythm, vocabulary domain, a verbal tic, and the subject they deflect away from. Two characters must never share a style. A reader must be able to tell who speaks with the cue removed.
- Names: specific to the world and culture of the story; never reuse the same name for two characters.
- Fill EVERY field for each character with specific, usable content (no placeholders, no "TBD").
- Write in the same language as the project context.

Return a JSON object: {{"characters": [{{"item_type": "<group item_type>", "name": "...", <every other field key of that group as a string>}}]}}."""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are an expert screenwriter and casting-minded story developer. Return valid JSON only."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.8,
                max_tokens=4000,
                json_mode=True,
            )
            data = json.loads(text)
            allowed = {g.get("item_type", g.get("key")) for g in card_groups}
            characters = []
            for c in data.get("characters", []) or []:
                if not isinstance(c, dict) or c.get("item_type") not in allowed:
                    continue
                if not str(c.get("name", "")).strip():
                    continue
                characters.append({k: (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)) for k, v in c.items()})
            return {"characters": characters}
        except Exception as e:
            logger.error(f"Cast generation error: {e}")
            return {"characters": [], "error": str(e)}

    def _get_wizard_config(self, template: Dict, wizard_key: str) -> Dict:
        """Find wizard_config from template by subsection key."""
        for phase in template.get("phases", []):
            for sub in phase.get("subsections", []):
                if sub.get("key") == wizard_key:
                    return sub.get("wizard_config", {})
        return {}

    def _build_field_instructions(self, field_emphasis: Dict) -> str:
        """Build per-field instructions based on emphasis levels."""
        field_labels = {
            "summary": "One-line scene description",
            "arena": "The location/setting",
            "inciting_incident": "What triggers the scene's conflict",
            "goal": "What the character wants in this scene",
            "subtext": "The emotional undercurrent beneath words and actions",
            "turning_point": "The key moment of change",
            "crisis": "The worst moment / tightest pressure",
            "climax": "How the scene peaks",
            "fallout": "Immediate consequences",
            "push_forward": "How this connects to the next scene",
        }
        lines = []
        for key in ["summary", "arena", "inciting_incident", "goal", "subtext",
                     "turning_point", "crisis", "climax", "fallout", "push_forward"]:
            emphasis = field_emphasis.get(key, "essential").upper()
            desc = field_labels[key]
            lines.append(f"- {key}: {desc} ({emphasis})")
        return "\n".join(lines)

    def _build_character_section(self, characters: list) -> str:
        """Build a formatted character section for the prompt."""
        if not characters:
            return ""
        parts = ["\n## Characters"]
        for char in characters:
            item_type = char.get("item_type", "character")
            name = char.get("name", "Unnamed")
            parts.append(f"\n### {item_type.replace('_', ' ').title()}: {name}")
            for k, v in char.items():
                if v and k not in ("item_type", "name"):
                    parts.append(f"- {k.replace('_', ' ').title()}: {v}")
        return "\n".join(parts)

    async def _generate_scenes(self, config: Dict, project_context: str, template: Dict) -> Dict:
        count_pref = str(config.get("count", "auto"))
        guidance = config.get("custom_guidance", "")
        characters = config.get("_characters", [])
        runtime_target = config.get("runtime_target", "")

        # Get consolidated config from wizard_config
        wizard_config = self._get_wizard_config(template, "scene_wizard")
        template_guidance = wizard_config.get("guidance_default", "")
        beat_mapping = wizard_config.get("beat_mapping_strategy", "")

        # All fields essential
        field_emphasis = {k: "essential" for k in [
            "summary", "arena", "inciting_incident", "goal", "subtext",
            "turning_point", "crisis", "climax", "fallout", "push_forward"
        ]}
        field_instructions = self._build_field_instructions(field_emphasis)
        character_section = self._build_character_section(characters)

        # Build count instruction
        if count_pref == "auto":
            count_instruction = "Determine the optimal number of scenes based on the story beats and runtime target."
        else:
            count_instruction = f"Generate {count_pref} scenes."

        prompt = f"""You are a screenwriting assistant specializing in scene structure planning.

## Project Context
{project_context}
{character_section}

## Scene Generation Task

### Scene Count
{count_instruction}

{template_guidance}

{"### Beat-to-Scene Mapping Strategy" + chr(10) + beat_mapping if beat_mapping else ""}

{"### Target Runtime: " + runtime_target if runtime_target else ""}

{"### Additional Guidance" + chr(10) + guidance if guidance else ""}

### Scene Field Requirements
Use the ten keys for compatibility. For inapplicable beats use an empty string. Indicate the function of this scene, what it enables, and what would be lost by cutting it.

{field_instructions}

### Important Guidelines
- Explicitly reference the story beats from the project context. Each scene should map to one or more specific beats.
- Reference characters BY NAME. Show which characters appear in each scene and what they want.
- Each scene's summary should be a clear, visual one-line description.
- Count scenes by changes of place or time. A continuous encounter in one space is ONE scene, even when it has many beats. Never split it to give each beat a heading or fabricate time passing.
- The push_forward field should create clear causal or thematic connections between scenes.
- Honor the requested endpoint and format. An open question, held beat or punchline may be the intended ending.
{dramatic_action.ACTION_RULE}
Place a clue in inciting_incident or turning_point when needed, and a choice and its immediate cost
in climax and fallout where relevant. Make a discovery intelligible without the synopsis.
{dramatic_action.IMAGE_RULE}
{ENDING_RULE}

Return a JSON object with key "scenes" containing an array of scene objects. Each scene object must
have all 10 field keys (summary, arena, inciting_incident, goal, subtext, turning_point, crisis,
climax, fallout, push_forward)."""

        try:
            messages = [
                {"role": "system", "content": "You are a scene structure planner. Return valid JSON only. Keep each field short and playable."},
                {"role": "user", "content": prompt},
            ]
            try:
                text = await chat_completion(
                    messages=messages, temperature=0.8, max_tokens=5000,
                    json_mode=True, effort="medium",
                )
            except OutputTruncated:
                text = await chat_completion(
                    messages=messages, temperature=0.8, max_tokens=8000,
                    json_mode=True, effort="low",
                )
            result = json.loads(text)
            return {"scenes": result.get("scenes", [])}
        except Exception as e:
            logger.error(f"Scene generation error: {e}")
            return {"scenes": [], "error": str(e)}

    async def _update_synopsis(
        self, prev_synopsis: str, new_scene_text: str, scene_summary: str
    ) -> str:
        """Regenerate the cumulative "story so far" prose synopsis after a scene.

        The whole synopsis is re-summarized each call (D-03) — never truncated
        mid-fact — and kept under a fixed word cap so it stays bounded on long,
        many-scene scripts. Prose-only output (D-04), routed through the
        provider-abstracted chat_completion (D-02) with json_mode=False.

        On any failure, logs and returns the previous synopsis unchanged so a
        synopsis-update error can never abort the full script-generation run.
        """
        word_cap = 400  # ~300-500 words per D-03; bounded so prompts stay small
        prev_block = (
            f"## Current story-so-far synopsis:\n{prev_synopsis}\n\n"
            if prev_synopsis
            else ""
        )
        prompt = f"""You maintain a running "story so far" synopsis for a screenplay being written scene by scene.

{prev_block}## The scene just written (summary: "{scene_summary}"):
{new_scene_text}

Rewrite the ENTIRE cumulative synopsis as a single continuous prose narrative that
incorporates the scene just written into everything that came before. The synopsis must:
- Carry forward established facts, objects, character states, relationships, and unresolved setups so later scenes stay consistent.
- Be a complete re-summary of the whole story so far (do NOT just append the new scene; integrate it).
- Stay under {word_cap} words. Tighten earlier material if needed rather than cutting facts mid-thought.
- Be prose only — no headings, no bullet lists, no JSON.

Return only the synopsis prose."""

        try:
            text = await chat_completion(
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise story editor who maintains a concise, factually-consistent running synopsis. Return prose only.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                # Leave room for 400 words of Spanish prose and provider overhead.
                max_tokens=1600,
                effort="low",
                json_mode=False,
            )
            updated = (text or "").strip()
            return updated if updated else prev_synopsis
        except Exception as e:
            logger.error(f"Synopsis update error: {e}")
            return prev_synopsis

    # ------------------------------------------------------------------
    # Phase 3 — per-scene critique + targeted rewrite, and a whole-script
    # polish pass. The rubric axes are aligned to the three quality symptoms
    # the loop targets: flat/on-the-nose dialogue, weak structure/pacing, and
    # generic/identity-less output.
    # ------------------------------------------------------------------
    RUBRIC_AXES = ("subtext", "scene_turn", "escalation", "voice_distinction", "tone_identity")

    async def _critique_scene(
        self,
        scene_text: str,
        ep: Dict,
        prev_scene_text: str,
        project_context: str,
        doctrine: str = "",
        is_final: bool = False,
    ) -> Optional[Dict]:
        """Score ONE written scene, adding closure only at the actual ending.

        Returns a dict {axis: int(1-5), ..., "notes": {axis: "actionable note"}}
        or None on any failure (caller treats None as "skip rewrite" — the
        critique pass must never abort or degrade generation).
        """
        prev_block = (
            f"## Previous scene (for continuity/voice comparison):\n{prev_scene_text}\n\n"
            if prev_scene_text
            else ""
        )
        axes = self.RUBRIC_AXES + (("closure",) if is_final else ())
        shape = {axis: 3 for axis in axes}
        shape["notes"] = {axis: "..." for axis in axes}
        shape["action_checks"] = {
            axis: None for axis in dramatic_action.AXES if is_final or axis != "last_image"
        }
        ending = ""
        if is_final:
            shape = {"ending_check": {"question": "...", "prerequisite": "", "evidence": "...", "outcome": "...", "status": "..."}, **shape}
            ending = f"""- closure: score the ending itself, separately from the scene turn.
{ENDING_RULE}
First answer ending_check from the original brief and the actual page. Treat the scene intent as
a fallible draft. State the concrete question. In prerequisite quote the line that makes the
decisive act possible (e.g. the recipient answers). Use an empty string if none is required on this page.
In evidence quote the decisive act itself or, if pending, the last attempt. Both quotes must each be a
unique, literal, continuous fragment copied from this scene, no added quotation marks or ellipses.
Report only the consequence already witnessed by the cut. Check who heard or saw that fragment, and when.
Try to disprove your answer using the last lines. Do not credit an action still pending at the cut.
Use status pending (1-3) if opposite outcomes are still possible for that question, overextended (1-3)
if an extra ending blunts the payoff, paid (4-5) if delivered, or explicit_open only for ambiguity
requested by the author or format. Score silent endings too. Write notes.closure and the check in the
screenplay language. Si el guion está en español, redactá la nota en español. Citá el instante preciso."""
            ep = {k: v for k, v in ep.items() if k not in ("climax", "fallout", "push_forward")}
        prompt = f"""You are a demanding story editor scoring a single screenplay scene against a fixed rubric. Be strict and specific — reward only what is actually on the page.

## Project context (for tone/identity reference)
{project_context}

## Scene intent (what this scene is supposed to do)
{json.dumps(ep, indent=2)}

{prev_block}## The scene as written
{scene_text}

{doctrine}## Rubric — score each axis from 1 (poor) to 5 (excellent)
- subtext: dialogue implies wants/emotion indirectly; nothing is on-the-nose. (1 = characters announce feelings/goals; 5 = meaning lives beneath the words.)
- scene_turn: the value at stake flips between the top and the end of the scene. (1 = static, nothing changes; 5 = a clear, earned turn.)
- escalation: opposed wants pursued through changing tactics; pressure rises. (1 = repetitive/flat; 5 = genuine escalation.)
- voice_distinction: each character's lines are attributable without the cue. (1 = interchangeable voices; 5 = distinct, consistent voices.)
- tone_identity: the scene commits to the story's tone/genre and avoids generic AI clichés. (1 = generic/cliché; 5 = specific and identity-true.)
{ending}
{dramatic_action.instructions(is_final)}

The author and scene function take precedence. A direct confession can earn a 5. Score inapplicable axes as null (silent scenes, pauses, resolutions). For each applicable axis give an integer 1-5 and a SHORT actionable note (one sentence) on the single most important fix. If the axis is already strong, the note may say so.

Return ONLY a JSON object of exactly this shape:
{json.dumps(shape)}"""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are a rigorous screenplay story editor. Return only valid JSON matching the requested shape."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=3400 if is_final else 2600,
                json_mode=True,
                effort="medium",
            )
            data = json.loads(text)
            # Ignore unsolicited scores on intermediate scenes and tolerate
            # old model responses without claiming a review of the ending.
            if not is_final or type(data.get("closure")) is not int or not 1 <= data["closure"] <= 5:
                data.pop("closure", None)
            # Validate shape: every axis must be an int 1-5.
            for axis in self.RUBRIC_AXES:
                val = data.get(axis)
                if axis in data and val is None:
                    continue
                if type(val) is not int or not (1 <= val <= 5):
                    logger.warning(f"Critique missing/invalid axis '{axis}': {val!r}")
                    return None
            if not isinstance(data.get("notes"), dict):
                data["notes"] = {}
            if "closure" in data:
                _check_closure(data, scene_text)
            # An optional, quote-backed finding, independent of the five numeric scores.
            # Missing or ambiguous quotes never authorize an automatic intervention.
            checks = dramatic_action.verified_checks(data.pop("action_checks", None), scene_text, is_final)
            if isinstance(data.get("ending_check"), dict) and data["ending_check"].get("status") == "explicit_open":
                checks.pop("last_image", None)
            if checks:
                data["action_checks"] = checks
                for key, finding in checks.items():
                    data["notes"][key] = finding["note"]
            return data
        except Exception as e:
            logger.error(f"Scene critique error: {e}")
            return None

    def _weak_axes(self, critique: Dict, threshold: int) -> List[str]:
        """Axes scoring below threshold, worst first."""
        scored = [(axis, critique.get(axis, 5)) for axis in (*self.RUBRIC_AXES, "closure")]
        weak = [(axis, val) for axis, val in scored if isinstance(val, int) and val < threshold]
        weak.sort(key=lambda t: t[1])
        gaps = [
            key for key, finding in critique.get("action_checks", {}).items()
            if finding["status"] == "gap"
        ]
        return gaps + [axis for axis, _ in weak]

    async def _rewrite_scene(
        self,
        scene_text: str,
        critique: Dict,
        weak_axes: List[str],
        ep: Dict,
        i: int,
        total: int,
        project_context: str,
        character_block: str,
        prev_scene_text: str,
        doctrine: str = "",
        draft_model: Optional[str] = None,
    ) -> Optional[str]:
        """Rewrite ONE scene addressing the critique's weak axes.

        Returns the rewritten screenplay body (title line already stripped) or
        None on failure (caller keeps the original scene).
        """
        summary = ep.get("summary", f"Scene {i + 1}")
        notes = critique.get("notes", {}) if isinstance(critique.get("notes"), dict) else {}
        def fix(axis):
            check = critique.get("action_checks", {}).get(axis)
            if check:
                return f"- {axis} near «{check['anchor']}»: {check['note']}"
            return f"- {axis} (scored {critique.get(axis)}): {notes.get(axis, 'strengthen this dimension')}"

        fix_lines = "\n".join(fix(axis) for axis in weak_axes)
        prev_block = (
            f"## Previous scene (match its tone, voice, and continuity):\n{prev_scene_text}\n\n"
            if prev_scene_text
            else ""
        )
        prompt = f"""You are an expert screenwriter revising one scene of a screenplay. A story editor scored the current draft and flagged specific weaknesses. Deliver the full revised scene with the smallest effective change.

## Project context
{project_context}
{character_block}

## Scene intent
{json.dumps(ep, indent=2)}

{prev_block}## Current draft (scene {i + 1} of {total})
{scene_text}

{doctrine}## Fix these weaknesses (from the story editor)
{fix_lines}

Preserve established facts, characters, the author's choices and screenplay layout. Allow direct language when earned.
{dramatic_action.ACTION_RULE}
{"Repair the missing link where it occurs. Prefer a small earlier change over explaining the choice afterwards." if any(k in weak_axes for k in dramatic_action.AXES) else ""}
{dramatic_action.IMAGE_RULE if "last_image" in weak_axes else ""}
{"Replace the last beat if necessary to complete the action or remove a redundant ending. When the planned ending caused the problem, correct it." if "closure" in weak_axes else "Keep the same plot events."}
{CONTINUITY_RULE}
{ENDING_RULE if "closure" in critique else ""}

Output the screenplay NATIVELY as plain text (NOT JSON, no markdown code fences).
The FIRST line MUST be exactly:
TITLE: <a short title for this scene>
Then, beneath it, the full rewritten screenplay body."""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are an expert screenwriter who lays out scenes in industry-standard screenplay format. Return the screenplay as native plain text only — no JSON, no markdown code fences."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=8000,
                anthropic_model=draft_model,
                json_mode=False,
                thinking=True,
                effort="high",
            )
            parsed = self._parse_native_scene(text, summary, i)
            return parsed["content"]
        except Exception as e:
            logger.error(f"Scene rewrite error (scene {i + 1}): {e}")
            return None

    async def _polish_screenplay(
        self,
        screenplays: List[Dict],
        project_context: str,
        doctrine: str = "",
    ) -> List[Dict]:
        """Whole-screenplay polish pass — the only step that reads the full
        script end to end. Reviews cross-scene transitions, cumulative pacing,
        setup/payoff, and voice consistency, and returns REPLACEMENT bodies only
        for the scenes it chose to retouch (keyed by episode_index).

        Returns the possibly-updated screenplays list. On any failure the
        original list is returned unchanged (polish never aborts a run).
        """
        # Only successfully-generated scenes are eligible (skip failure dicts).
        good = [s for s in screenplays if "error" not in s and s.get("content")]
        if len(good) < 2:
            return screenplays  # nothing cross-scene to polish

        full_script = "\n\n".join(
            f"=== SCENE {s['episode_index'] + 1}: {s.get('title', '')} ===\n{s['content']}"
            for s in sorted(good, key=lambda s: s["episode_index"])
        )
        prompt = f"""You are a script editor doing a final polish pass over a COMPLETE screenplay. You can see every scene at once — something no single-scene pass can. Look for problems that only show up across the whole script:
- weak or repetitive transitions between scenes;
- cumulative pacing (does tension build across the script, or sag in the middle?);
- setups with no payoff, or payoffs with no setup;
- a character whose voice drifts or contradicts across scenes;
- repeated images, lines, or beats that should vary.
{dramatic_action.ACTION_RULE}
{dramatic_action.IMAGE_RULE}
{CONTINUITY_RULE}
{ENDING_RULE}

## Project context
{project_context}

{doctrine}## Full screenplay
{full_script}

Only retouch scenes that genuinely need it — leave strong scenes alone. For each scene you change, return its episode_index (0-based, matching the SCENE number minus 1) and the full revised screenplay body (native plain text, strict layout, no TITLE line, no code fences).

Return ONLY a JSON object of this shape:
{{"revisions": [{{"episode_index": 0, "content": "INT. ..."}}]}}
If nothing needs changing, return {{"revisions": []}}."""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are a rigorous script editor. Return only valid JSON matching the requested shape."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=16000,
                json_mode=True,
                effort="high",
            )
            data = json.loads(text)
            revisions = data.get("revisions", [])
            if not isinstance(revisions, list):
                return screenplays

            by_index = {}
            for rev in revisions:
                if not isinstance(rev, dict):
                    continue
                idx = rev.get("episode_index")
                content = rev.get("content")
                if isinstance(idx, int) and isinstance(content, str) and content.strip():
                    by_index[idx] = content.strip()

            if not by_index:
                return screenplays

            polished = []
            for s in screenplays:
                new_content = by_index.get(s.get("episode_index"))
                if new_content is not None and "error" not in s:
                    updated = dict(s)
                    updated["content"] = new_content
                    updated["polished"] = True
                    polished.append(updated)
                else:
                    polished.append(s)
            logger.info(f"Polish pass revised {len(by_index)} scene(s)")
            return polished
        except Exception as e:
            logger.error(f"Screenplay polish error: {e}")
            return screenplays

    async def summarize_episode(self, db, project) -> str:
        """Produce a BOUNDED prose continuity summary of an episode's screenplay.

        ESUM-01 (locked D2): a bounded summary for use as continuity context when
        writing LATER episodes — NOT the full prior script. Reads the episode's
        source text from ScreenplayContent by episode_index (never positionally)
        and routes through the provider-abstracted chat_completion with
        json_mode=False (prose, not JSON), mirroring _update_synopsis.

        Caller-commits convention (Phase 67): this method does NOT commit and does
        NOT mutate the project — it returns stripped prose; the trigger writes it.
        Empty source text returns "" (caller decides whether to write).
        """
        WORD_CAP = 250  # bounded — D2: not the full prior script; caps prompt size
        from .screenplays import current, assert_revision
        revision = current(db, project.id).get("revision")
        scene_text = _read_episode_text_by_index(db, project.id)
        if not scene_text.strip():
            return ""

        prompt = f"""Summarize this episode's screenplay for use as continuity context when writing LATER episodes of the same series. Capture: what happened (plot beats), changes in character state/relationships, and any setups left unresolved. Be factual and concise.
Stay under {WORD_CAP} words. Prose only — no headings, no bullet lists, no JSON. Do NOT reproduce the script.

Episode: {project.title}
{scene_text}

Return only the summary prose."""

        text = await chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise story editor who writes concise, factual episode summaries for series continuity. Return prose only.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=500,
            json_mode=False,
        )
        assert_revision(db, project.id, revision)
        if scene_text != _read_episode_text_by_index(db, project.id):
            raise RuntimeError("El guion cambió durante el resumen.")
        return (text or "").strip()

    async def reconcile_slot_plan(
        self, slot_plan: Dict, episode_title: str, episode_summary: str
    ) -> Dict:
        """Phase 4 (temporadas): propose updated slot-plan fields from the WRITTEN
        episode's summary. The episode is the truth; the slot is the plan.

        Returns {"title", "logline", "arc_function", "character_states",
        "cliffhanger"} reflecting what actually happened. Preview only -- the
        caller (seasons.py reconcile endpoint) never writes; the client applies
        via PUT /slots/{id}. Raises on AI failure (endpoint surfaces a 5xx).
        """
        prompt = f"""A season map planned this episode as follows (the PLAN):
{json.dumps(slot_plan, indent=2, ensure_ascii=False)}

The episode was then written. This is a factual summary of the WRITTEN episode "{episode_title}":
{episode_summary}

## Task
Update the plan to reflect what was actually written. Keep the plan's wording wherever it still holds; change only what diverged. Be concise — these are planning notes, not prose.

Return a JSON object with exactly these keys:
- "title": the episode's working title (keep the plan's title unless the written episode clearly renamed the story)
- "logline": one or two sentences of what the episode is actually about now
- "arc_function": the role this episode actually plays in the season arc
- "character_states": object mapping character name -> their state at the END of the episode as written
- "cliffhanger": the actual ending / out of the episode ("" if it resolves cleanly)"""

        text = await chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise story editor reconciling a season plan against a written episode. Return valid JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
            json_mode=True,
        )
        result = json.loads(text)
        # Defensive shape: keep only the plan keys, coerce character_states to a dict.
        proposal = {
            "title": str(result.get("title", "") or ""),
            "logline": str(result.get("logline", "") or ""),
            "arc_function": str(result.get("arc_function", "") or ""),
            "cliffhanger": str(result.get("cliffhanger", "") or ""),
        }
        states = result.get("character_states")
        proposal["character_states"] = (
            {str(k): str(v) for k, v in states.items()} if isinstance(states, dict) else {}
        )
        return proposal

    @staticmethod
    def _coerce_slot_entry(entry: Dict) -> Optional[Dict]:
        """Sanitize one AI-generated season-map slot to the EpisodeSlot plan shape.
        Returns None when the entry has no usable slot_number."""
        try:
            slot_number = int(entry.get("slot_number"))
        except (TypeError, ValueError):
            return None
        if slot_number < 1:
            return None
        states = entry.get("character_states")
        return {
            "slot_number": slot_number,
            "title": str(entry.get("title", "") or ""),
            "logline": str(entry.get("logline", "") or ""),
            "arc_function": str(entry.get("arc_function", "") or ""),
            "character_states": (
                {str(k): str(v) for k, v in states.items()} if isinstance(states, dict) else {}
            ),
            "cliffhanger": str(entry.get("cliffhanger", "") or ""),
        }

    async def generate_season_map(self, config: Dict, show_context: str) -> Dict:
        """Phase 4 (temporadas): generate a full season map — a season arc plus one
        planned slot per episode ({title, logline, arc_function, character_states,
        cliffhanger}).

        `config["_locked_slots"]` carries slots whose episodes already exist: the
        prompt plans AROUND them (they anchor the arc) and must NOT emit entries
        for their slot numbers — the apply step refuses to touch linked slots
        anyway, this just keeps the map coherent.
        """
        episode_count = int(config.get("episode_count") or 8)
        premise = (config.get("premise") or "").strip()
        guidance = (config.get("custom_guidance") or "").strip()
        locked = config.get("_locked_slots") or []

        # Craft doctrine (series-format canon), same gating pattern as the script
        # writer: empty deck renders "" and the prompt is doctrine-free.
        doctrine = ""
        cards = config.get("_doctrine_cards") or []
        body = doctrine_service.format_block(cards[:6])
        if body:
            doctrine = (
                "## Craft doctrine (series canon — ground the season structure in it)\n\n"
                + body + "\n\n"
            )

        locked_numbers = {s["slot_number"] for s in locked}
        free_numbers = [n for n in range(1, episode_count + 1) if n not in locked_numbers]
        locked_block = ""
        if locked:
            locked_lines = []
            for s in locked:
                line = f"- Slot {s['slot_number']}: {s.get('title') or 'Untitled'}"
                if (s.get("logline") or "").strip():
                    line += f" — {s['logline'].strip()}"
                if (s.get("episode_summary") or "").strip():
                    line += f"\n  What actually happens: {s['episode_summary'].strip()}"
                locked_lines.append(line)
            locked_block = f"""
## Locked episodes (already written or in progress — plan AROUND them)
These slots are fixed. Treat their content as canon anchoring the arc. Do NOT emit entries for these slot numbers.
{chr(10).join(locked_lines)}
"""

        prompt = f"""You are an expert TV story editor mapping a season of episodes.

## Series Context
{show_context}

{f'## Season Premise / Arc Direction{chr(10)}{premise}{chr(10)}' if premise else ''}{f'Custom guidance: {guidance}{chr(10)}' if guidance else ''}{locked_block}
{doctrine}## Task
Design the season as {episode_count} episodes. Plan ONLY these slot numbers: {free_numbers}.
The season must build as a single arc: setups pay off, reversals land mid-season, character states evolve episode to episode, and each episode ends with a hook that pulls into the next (respect the show's continuity mode — an anthology hooks by promise of the next premise, a connected serial by open story tension).

For EACH planned slot return:
- "slot_number": the episode's position (from the list above)
- "title": a working title
- "logline": 1-2 sentences — the episode's story
- "arc_function": the structural job this episode does in the season arc, named concretely (e.g. "plants the betrayal", "midpoint reversal — the ally defects", "penultimate escalation")
- "character_states": object mapping each main character's name to their state at the END of this episode
- "cliffhanger": the episode's out — what remains open pulling into the next episode ("" for a clean resolution, e.g. a finale)

Also return "arc_summary": a paragraph describing the season's overall arc (where it starts, the midpoint turn, where it lands).

Return a JSON object: {{"arc_summary": "...", "slots": [{{"slot_number": 1, "title": "...", "logline": "...", "arc_function": "...", "character_states": {{"Name": "state"}}, "cliffhanger": "..."}}]}}"""

        text = await chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert TV story editor who designs season arcs. Return valid JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
            # Each planned slot is ~200-300 tokens of JSON; a flat 4000 truncated
            # mid-string on real seasons ("Unterminated string" parse failure).
            # Scale with the episode count, with a generous floor and a cap.
            max_tokens=min(3000 + 350 * episode_count, 16000),
            json_mode=True,
        )
        try:
            result = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "The AI response was cut off before the season map was complete — "
                "regenerate, or plan fewer episodes per run."
            ) from exc

        slots = []
        seen = set()
        for entry in result.get("slots", []) or []:
            coerced = self._coerce_slot_entry(entry if isinstance(entry, dict) else {})
            # Drop entries for locked numbers or duplicates — apply never touches
            # linked slots, but a clean result keeps the preview honest.
            if not coerced or coerced["slot_number"] in locked_numbers or coerced["slot_number"] in seen:
                continue
            seen.add(coerced["slot_number"])
            slots.append(coerced)
        slots.sort(key=lambda s: s["slot_number"])

        return {
            "arc_summary": str(result.get("arc_summary", "") or ""),
            "slots": slots,
        }

    async def generate_series_bible(self, config: Dict, show_context: str) -> Dict:
        """Series Bible Wizard: from a short seed (title/logline/genre/tone) plus the
        show's CURRENT partial bible (show_context), propose drafts for every bible
        field. The result is shaped to map 1:1 onto BibleUpdate; the client applies
        the fields the user accepts through the existing PUT /shows/{id}/bible path.

        Synchronous (single generation) — no WizardRun, mirroring reconcile_slot.
        """
        seed_logline = (config.get("logline") or "").strip()
        genre = (config.get("genre") or "").strip()
        tone = (config.get("tone") or "").strip()
        guidance = (config.get("custom_guidance") or "").strip()

        # Craft doctrine (series canon), same gating pattern as the season map.
        doctrine = ""
        cards = config.get("_doctrine_cards") or []
        body = doctrine_service.format_block(cards[:6])
        if body:
            doctrine = (
                "## Craft doctrine (series canon — ground the bible in it)\n\n"
                + body + "\n\n"
            )

        seed_lines = []
        if seed_logline:
            seed_lines.append(f"Logline / idea: {seed_logline}")
        if genre:
            seed_lines.append(f"Genre: {genre}")
        if tone:
            seed_lines.append(f"Tone: {tone}")
        if guidance:
            seed_lines.append(f"Custom guidance: {guidance}")
        seed_block = "\n".join(seed_lines) if seed_lines else "(no seed provided — infer from the current bible)"

        prompt = f"""You are an expert TV series-development partner building a series bible.

## Current Bible (may be partial or empty — build ON it, don't contradict it)
{show_context}

## Seed
{seed_block}

{doctrine}## Task
Propose a coherent series bible. A series bible is the repeatable engine of the show, NOT one story: it must explain what generates episodes week after week. Fill every field below; keep each tight and usable, not flowery. If the current bible already has strong content for a field, refine rather than replace it.

Return a JSON object with EXACTLY these keys:
- "bible_central_premise": the whole series in one line — the recognizable idea a viewer could pitch to a friend
- "bible_story_engine": the repeatable machine that generates episodes — who gets stories every week and why
- "bible_series_questions": the long-arc questions episodes advance but deliberately do NOT close (the reason to keep watching)
- "bible_regular_cast": an array of the fixed roster, each {{"name": "...", "role": "...", "arc": "..."}} (3-6 characters; role = their function in the show, arc = their season-long trajectory)
- "bible_characters": a prose paragraph on the main and recurring characters and their dynamics
- "bible_world_setting": the world, time period, and locations
- "bible_season_arc": the overarching arc for the first season (start, midpoint turn, where it lands)
- "bible_tone_style": the tone, visual style, and mood

Return ONLY the JSON object."""

        text = await chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert TV series-development partner who writes tight, usable series bibles. Return valid JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.8,
            max_tokens=6000,
            json_mode=True,
        )
        try:
            result = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "The AI response was cut off before the bible draft was complete — "
                "run the wizard again."
            ) from exc

        def _str(key: str) -> str:
            return str(result.get(key, "") or "").strip()

        # Sanitize the cast into [{name, role, arc}] — drop non-dicts and fully-empty
        # entries, cap length to match BibleUpdate's max_length=50.
        cast = []
        for entry in (result.get("bible_regular_cast") or [])[:50]:
            if not isinstance(entry, dict):
                continue
            member = {
                "name": str(entry.get("name", "") or "").strip(),
                "role": str(entry.get("role", "") or "").strip(),
                "arc": str(entry.get("arc", "") or "").strip(),
            }
            if any(member.values()):
                cast.append(member)

        return {
            "bible_central_premise": _str("bible_central_premise"),
            "bible_story_engine": _str("bible_story_engine"),
            "bible_series_questions": _str("bible_series_questions"),
            "bible_regular_cast": cast,
            "bible_characters": _str("bible_characters"),
            "bible_world_setting": _str("bible_world_setting"),
            "bible_season_arc": _str("bible_season_arc"),
            "bible_tone_style": _str("bible_tone_style"),
        }

    async def _generate_one_scene(
        self,
        ep: Dict,
        i: int,
        total: int,
        project_context: str,
        character_section: str,
        scene_outline: str,
        runtime_target: str,
        guidance: str,
        synopsis: str,
        prev_scene_text: str,
        is_final: bool = False,
        draft_model: Optional[str] = None,
        simulate_action: bool = False,
        single_take: bool = False,
    ) -> Dict:
        """Generate ONE scene's screenplay via the improved phases 45-48 path.

        This is the single shared per-scene path used by BOTH _generate_scripts
        (the full-batch loop) and regenerate_single_scene (Phase 49 single-scene
        regenerate). The prompt body, LLM call, and native parse are byte-identical
        to the original inline loop body — moving them here MUST NOT change any
        anchor substring, the SCENE_MARKER, the system prompt, json_mode, or the
        returned {title, content, episode_index} shape (D-49-05).

        Returns {title, content, episode_index} on success, or the failure-branch
        dict {episode_index, title (=summary fallback), content "[Generation
        failed: ...]", error} on a chat_completion exception. This helper does NOT
        advance continuity (synopsis/prev_scene_text are read-only inputs); the
        caller owns continuity state.
        """
        summary = ep.get("summary", f"Scene {i + 1}")

        # Continuity block — injected ONLY when prior continuity state exists
        # (D-01/D-05). First/single scene gets nothing → behavior unchanged.
        continuity_block = (
            f"""## Story so far (running synopsis of all earlier scenes):
{synopsis}

## Previous scene (full text — match its tone, voice, and continuity):
{prev_scene_text}
"""
            if (synopsis or prev_scene_text)
            else ""
        )

        # Character block — section + an explicit distinct/consistent-voice
        # instruction. Emitted ONLY when characters exist; the empty/absent path
        # collapses to "" so the prompt is byte-identical to Phase 46 (D-47-04).
        # The anchor substring "distinct, consistent voice" is what the tests assert.
        character_block = (
            f"""{character_section}

## Character Voice
Give each named character a DISTINCT, CONSISTENT voice — distinct vocabulary, rhythm, formality, and tactics — so that two characters in the same scene never sound interchangeable. Where a character has no explicit voice cues, establish a voice for them and keep it consistent with how they have already spoken in earlier scenes (visible via the previous-scene text and the running synopsis above).

Before writing, derive a quick voice profile for each character in this scene from the fields above — their register (formal vs. slang), sentence length and rhythm, listener-specific behavior, and the subject they deflect away from. Then hold to it. The test: a reader should be able to tell who is speaking from the line alone, with the character cue removed. Never let two characters phrase things the same way."""
            if character_section
            else ""
        )

        # The "## Screenwriting Craft" block below is UNCONDITIONAL (Phase 48,
        # D-48-04): it appears in EVERY scene prompt — first/single scene and
        # the no-characters path — so it is a plain literal, NOT wrapped in any
        # if/else guard, and is added equally to both the empty- and
        # absent-characters paths (byte-identical contract holds).
        # The anchor substrings the tests assert (test_craft_guidance.py):
        #   "## Screenwriting Craft", "on-the-nose" (and "subtext"),
        #   "economical", "show, don't tell",
        #   "no internal or unfilmable description", "white space".
        # COLLISION GUARD: the craft text must contain NONE of "Story so far",
        # "Previous scene", "distinct, consistent voice", "## Characters",
        # "## Character Voice" (asserted ABSENT by continuity/voice suites).
        #
        # PROMPT CACHING (Phase 1): the prompt is split into a STABLE PREFIX
        # (invariant across every scene of a run — project context, characters,
        # outline, craft + layout rules) carried in the system message, and a
        # VOLATILE TAIL (continuity + this scene's task/data) carried in the
        # user message. The stable prefix is marked cacheable (cache_system) so
        # scenes 2..N read it from cache instead of reprocessing ~5-15KB each.
        # The full prompt text (prefix + tail) still contains every anchor
        # substring the tests assert — only WHERE each lives changed.
        planned = None
        if simulate_action:
            try:
                planned = await rehearsal.simulate(
                    dict(encargo=project_context, escena_objetivo=ep, previa=prev_scene_text[-3600:],
                         indicaciones=guidance, personajes=character_section, final=is_final,
                         resumen_anterior=synopsis, duracion=runtime_target),
                    model=draft_model, attempts=1 if single_take else 2,
                )
            except ValueError:
                if single_take:
                    raise
                logger.warning("Could not validate rehearsal for scene %d", i + 1)
        stable_prefix = f"""You are an expert screenwriter.

## Project Context
{project_context}
{character_block}
{f'## Overall Target Runtime: {runtime_target}' if runtime_target else ''}
## Total scenes: {total}

## Full scene outline (for pacing context):
{scene_outline}

## Screenwriting Craft
Apply these craft principles to EACH scene (distinct from the layout rules below):
- Subtext: avoid on-the-nose exposition. Let a confession land directly when it breaks a pattern. Voice comes from what someone wants from THIS listener, their tactics, region, and what they avoid. Honor approved lines. Do not invent tics.
- Action economy: keep action lines lean and economical — present tense, concrete verbs, no filler or stage-direction padding.
- Show, don't tell: reveal character and emotion through visible behavior and action, with no internal or unfilmable description (no "she feels…", "he realizes…", "remembers that…"). If an emotion matters, externalize it — a gesture, a look, what a character does with their hands or with a nearby object.
- Scene function: challenge the maxim "every scene must turn". Build an earned change when appropriate. A setup, quiet pause, repetition with changed meaning or final image may be the point.
- Conflict and escalation: vary tactics when pressure is needed. Do not impose an obstacle on a scene that needs stillness.
- Pacing and white space: vary the rhythm — break dense action into shorter beats and let white space carry tension; never wall-of-text.
{dramatic_action.ACTION_RULE}

## Tone and Identity
This screenplay has a specific identity — read the genre, tone, and (for series) the bible's tone-and-style notes from the Project Context above, and commit to them. Every scene should feel like it belongs to THIS story and no other: let the tone shape word choice, the kind of imagery, the density of the prose, and the pace of the dialogue. Prefer concrete, specific, sensory detail rooted in this world over generic coverage.

Avoid the tells of generic AI-written screenplays. In particular:
- No stock atmosphere clichés: golden-hour light, rain on a window as a mood-setter, a single tear rolling down a cheek, a held breath, a heartbeat pounding — unless the story genuinely earns the specific image.
- No expository dialogue that exists only to inform the audience ("As you know…", characters explaining shared history to each other, on-the-nose recaps).
- No placeholder specificity: name locations and objects concretely instead of "a nondescript room" / "a generic office"; give props and settings texture particular to this world.
- No summarizing narration in the action lines — stay in the concrete present of what the camera sees and hears.

Write a proper screenplay for each scene using strict industry-standard layout:
- The scene heading (INT./EXT. LOCATION - TIME) is on its OWN line.
{CONTINUITY_RULE}
- Action lines are present-tense, visual, and describe only what can be seen or heard.
- Character cues are in ALL CAPS on their own line above the dialogue.
- Parentheticals (wrylies) go on their OWN line beneath the character cue.
- Dialogue sits beneath the character cue (and any parenthetical).
- Put a BLANK LINE between distinct elements (heading, action, each dialogue block).
- Pace each scene for its role in the overall {runtime_target or 'short film'} runtime.
- Distribute the total runtime naturally across scenes — not all scenes need equal screen time.

Output the screenplay NATIVELY as plain text (NOT JSON, no markdown code fences).
The FIRST line MUST be exactly:
TITLE: <a short title for this scene>
Then, beneath it, write the full screenplay body using the layout rules above."""

        volatile_task = f"""{continuity_block}## YOUR TASK: Write scene {i + 1} of {total}
Scene summary: "{summary}"

## Full scene data:
{json.dumps(ep, indent=2)}
{rehearsal.stage_direction(planned) if planned else ""}

## How to use the scene data
Treat the fields above as the dramatic engine of this scene, not as notes to transcribe:
- goal: what the point-of-view character is actively trying to get in this scene — every beat should serve or obstruct it.
- subtext: use indirect action if helpful. Respect necessary direct language.
- turning_point / crisis / climax: use the beats that serve the scene's function.
- fallout and push_forward: include only when appropriate. Stop at the requested cut, even if more was planned.
Do not restate these labels in the screenplay; dramatize them.
{dramatic_action.IMAGE_RULE if is_final else ""}
{ENDING_RULE if is_final else "This is not the ending. Leave the final payoff and author-specified last line for the actual last scene."}

{f'Custom guidance: {guidance}' if guidance else ''}"""

        try:
            logger.info(f"Generating script for scene {i + 1}/{total}: {summary}")
            messages = [
                {"role": "system", "content": "You are an expert screenwriter who lays out scenes in industry-standard screenplay format. Return the screenplay as native plain text only — no JSON, no markdown code fences."},
                {"role": "system", "content": stable_prefix},
                {"role": "user", "content": volatile_task},
            ]
            try:
                text = await chat_completion(
                    messages=messages, temperature=0.7, max_tokens=8000, json_mode=False,
                    thinking=not single_take, effort="medium" if single_take else "high",
                    cache_system=not single_take, anthropic_model=draft_model,
                )
            except OutputTruncated:
                if single_take:
                    raise
                text = await chat_completion(
                    messages=messages, temperature=0.7, max_tokens=10000, json_mode=False,
                    thinking=False, effort="medium", cache_system=True, anthropic_model=draft_model,
                )

            result = self._parse_native_scene(text, summary, i)
            if simulate_action:
                result["_rehearsal"] = planned.model_dump() if planned else None
            return result
        except Exception as e:
            logger.error(f"Script generation error for scene {i + 1}: {e}")
            return {
                "episode_index": i,
                "title": summary,
                "content": f"[Generation failed: {str(e)}]",
                "error": str(e),
            }

    def _parse_native_scene(self, text: str, summary: str, i: int) -> Dict:
        """Parse a native plain-text screenplay response into
        {title, content, episode_index} (D-46-01).

        Shared by _generate_one_scene and _rewrite_scene so both handle a stray
        code fence and an optional leading `TITLE:` line identically. The
        provider does NOT strip code fences in native mode (fence-stripping is
        json_mode-gated in ai_provider.py), so tolerate a stray leading/trailing
        fence here. Never run json.loads on a scene result.
        """
        text = (text or "").strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # Drop the opening fence line (```/```text).
            lines = lines[1:]
            # Drop a trailing closing fence line if present.
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        # Split a leading `TITLE:` line (case-insensitive, optional whitespace)
        # off the top; the rest is the screenplay body.
        title = ""
        content = text
        split_title_line = False
        first_nl = text.find("\n")
        first_line = text if first_nl == -1 else text[:first_nl]
        if first_line.strip().lower().startswith("title:"):
            split_title_line = True
            title = first_line.split(":", 1)[1].strip()
            rest = "" if first_nl == -1 else text[first_nl + 1:]
            content = rest.lstrip("\n")

        # Never fail a scene over a missing/empty title — fall back to the scene
        # summary (D-46-01). Only re-glue the full text into content when no
        # TITLE line was split off; if a TITLE: line was present but blank, keep
        # the body we already separated (don't re-inject the literal "TITLE:").
        if not title:
            title = summary
            if not split_title_line:
                content = text

        return {
            "title": title,
            "content": content,
            "episode_index": i,
        }

    async def _generate_scripts(self, config: Dict, project_context: str, template: Dict) -> Dict:
        episodes = config.get("episodes", [])
        runtime_target = config.get("runtime_target", "")
        guidance = config.get("custom_guidance", "")
        characters = config.get("_characters", [])

        if not episodes:
            return {"screenplays": [], "error": "No episodes/scenes provided to write scripts for."}

        brief = editorial.Brief(**config.get("_brief", {}))
        if guidance:
            project_context += "\nAuthor direction (binding): " + guidance
        # Build the character section ONCE (it does not vary per scene). Reuses
        # the empty-list-safe _build_character_section: an absent/empty
        # _characters yields "" so the prompt is byte-identical to Phase 46 (D-47-04).
        character_section = self._build_character_section(characters)

        # Build a brief outline of ALL scenes so each call has structural context
        scene_outline = "\n".join(
            f"  {i + 1}. {ep.get('summary', f'Scene {i + 1}')}"
            for i, ep in enumerate(episodes)
        )

        # Continuity state, rebuilt fresh from scratch each run (D-07). Empty for
        # the first/single scene so no continuity block is injected (D-05).
        synopsis = ""
        prev_scene_text = ""

        critique_enabled = getattr(settings, "SCREENPLAY_CRITIQUE_ENABLED", False)
        threshold = getattr(settings, "SCREENPLAY_CRITIQUE_THRESHOLD", 4)
        rubric_scores = []  # per-scene critique metadata for _meta (Phase 3)
        rehearsals = []

        # Craft doctrine (books Phase 2): format-tagged book concepts fetched by
        # the wizard endpoint and stowed in config. Empty list → every block
        # renders "" and the prompts are byte-identical to the pre-doctrine path.
        doctrine_cards = config.get("_doctrine_cards") or []
        critique_doctrine = doctrine_service.critique_block(doctrine_cards)

        screenplays = []
        sent = {}
        positions = config.get("_positions") or {}
        numbers = [positions.get(ep.get("source_id"), i + 1) for i, ep in enumerate(episodes)]
        total = len(positions) or len(episodes)
        for i, ep in enumerate(episodes):
            number = numbers[i]
            is_final = number == total

            def visible(value):
                return editorial.redact(value, brief, number)

            ep = visible(ep)
            scene_context = visible(project_context)
            summary = ep.get("summary", f"Scene {i + 1}")

            # Delegate the per-scene prompt + LLM call + native parse to the
            # single shared helper (Phase 49). Behavior-identical to the prior
            # inline loop body (D-49-05).
            scene = await self._generate_one_scene(
                ep=ep,
                i=i,
                total=len(episodes),
                project_context=scene_context,
                character_section=visible(character_section),
                scene_outline=visible(scene_outline),
                runtime_target=runtime_target,
                guidance=visible(guidance),
                synopsis=visible(synopsis),
                prev_scene_text=visible(prev_scene_text),
                is_final=is_final,
                draft_model=config.get("_draft_model"),
                simulate_action=config.get("_simulate", False),
            )
            if "_rehearsal" in scene:
                rehearsals.append({"number": number, "plan": scene.pop("_rehearsal")})

            # Phase 3: critique the fresh scene and, if any rubric axis is weak,
            # rewrite it once. Gated behind the flag; any critique/rewrite failure
            # leaves the original scene untouched (never aborts a run). Runs BEFORE
            # continuity advances so the improved text feeds later scenes.
            if critique_enabled and "error" not in scene:
                if "_catalog" in config:
                    # Shared style instructions are not scene-specific symptoms.
                    doctrine_cards = doctrine_service.rank(config["_catalog"], summary, config["_format"])
                    critique_doctrine = doctrine_service.critique_block(doctrine_cards)
                for c in doctrine_cards:
                    if "id" in c and ("### " + c["name"] + "  [") in critique_doctrine:
                        sent[c["id"]] = {k: c[k] for k in ("id", "name", "source")}
                critique = await self._critique_scene(
                    scene["content"], ep, visible(prev_scene_text), scene_context,
                    doctrine=critique_doctrine, is_final=is_final,
                )
                if critique is not None:
                    weak = self._weak_axes(critique, threshold)
                    entry = {"episode_index": i, "scores": {a: critique.get(a) for a in self.RUBRIC_AXES}}
                    if critique.get("action_checks"):
                        entry["action_checks"] = critique["action_checks"]
                    if "closure" in critique:
                        entry["scores"]["closure"] = critique["closure"]
                        if isinstance(critique.get("ending_check"), dict):
                            entry["ending_check"] = critique["ending_check"]
                        note = critique["notes"].get("closure")
                        if isinstance(note, str) and note.strip():
                            entry["closure_note"] = note.strip()
                    if weak and config.get("auto_rewrite", False):
                        if "_catalog" in config:
                            doctrine_cards = doctrine_service.rank(config["_catalog"], summary, config["_format"], weak)
                            for c in doctrine_cards:
                                if ("### " + c["name"] + "  [") in doctrine_service.rewrite_block(doctrine_cards, weak):
                                    sent[c["id"]] = {k: c[k] for k in ("id", "name", "source")}
                        character_block = self._build_character_section(characters)
                        rewritten = await self._rewrite_scene(
                            scene_text=scene["content"],
                            critique=critique,
                            weak_axes=weak,
                            ep=ep,
                            i=i,
                            total=len(episodes),
                            project_context=scene_context,
                            character_block=visible(character_block),
                            prev_scene_text=visible(prev_scene_text),
                            doctrine=doctrine_service.rewrite_block(doctrine_cards, weak),
                            draft_model=config.get("_draft_model"),
                        )
                        if rewritten and not editorial.respects_scene(brief, scene["content"], rewritten, number, is_final):
                            entry["kept_original"] = True
                            rewritten = None
                        if rewritten and any(axis in dramatic_action.AXES for axis in weak):
                            # Only a gap-driven revision needs a second reading. The original
                            # is kept on incomplete evidence, author conflicts or a new gap.
                            after = await self._critique_scene(
                                rewritten, ep, visible(prev_scene_text), scene_context,
                                doctrine=critique_doctrine, is_final=is_final,
                            )
                            if not dramatic_action.improved(critique, after):
                                entry["kept_original"] = True
                                rewritten = None
                        if rewritten:
                            scene = dict(scene)
                            scene["content"] = rewritten
                            scene["rewritten"] = True
                            entry["rewrote_axes"] = weak
                    rubric_scores.append(entry)

            screenplays.append(scene)

            # Advance continuity state ONLY on success — a failed scene must
            # not poison prev_scene_text or the synopsis (D-05). A failure dict
            # carries an "error" key.
            if "error" not in scene:
                prev_scene_text = scene["content"]
                synopsis = await self._update_synopsis(synopsis, prev_scene_text, summary)

        # Phase 3: whole-screenplay polish pass — the only step that reads the
        # full script end to end (cross-scene transitions, cumulative pacing,
        # setup/payoff, voice drift). Gated; returns the list unchanged on failure.
        complete = numbers == list(range(1, total + 1)) and not any(s.get("error") for s in screenplays)
        if complete and config.get("auto_rewrite", False) and not brief.reveals and getattr(settings, "SCREENPLAY_POLISH_ENABLED", False):
            screenplays = await self._polish_screenplay(
                screenplays, project_context,
                doctrine=doctrine_service.polish_block(doctrine_cards),
            )

        screenplays = clean_generated_headings(screenplays, positions=numbers, protected=brief.protect)
        result = {"screenplays": screenplays, "synopsis": synopsis}
        if rehearsals:
            result["rehearsals"] = rehearsals
        if "_brief" in config:
            result["final_checks"] = editorial.issues(screenplays, brief)
            result["sent_cards"] = list(sent.values())
        if rubric_scores:
            result["rubric_scores"] = rubric_scores
        return result

    async def regenerate_single_scene(
        self,
        config: Dict,
        project_context: str,
        episode_index: int,
        synopsis: str,
        prev_scene_text: str,
    ) -> Dict:
        """Regenerate ONE scene by episode_index via the improved phases 45-48 path.

        Reuses _generate_one_scene so the regenerate prompt is byte-identical to
        the batch prompt for that index (D-49-01). The caller supplies the
        continuity context (the running synopsis up to that scene + the
        immediately-preceding scene's stored text). This method does NOT advance
        or rewrite the global synopsis — a single-scene regenerate is a quality
        spot-check, not a full re-thread (D-49-05).

        Returns the {title, content, episode_index} dict (or the failure-branch
        dict on a chat_completion exception). Raises ValueError if episode_index
        is out of range.
        """
        episodes = config.get("episodes", [])
        if not (0 <= episode_index < len(episodes)):
            raise ValueError(
                f"episode_index {episode_index} out of range (0..{len(episodes) - 1})"
            )

        runtime_target = config.get("runtime_target", "")
        guidance = config.get("custom_guidance", "")
        characters = config.get("_characters", [])

        # Build character_section + scene_outline exactly as _generate_scripts
        # does so the regenerate prompt matches the batch prompt for this index.
        character_section = self._build_character_section(characters)
        scene_outline = "\n".join(
            f"  {idx + 1}. {ep.get('summary', f'Scene {idx + 1}')}"
            for idx, ep in enumerate(episodes)
        )

        brief = editorial.Brief(**config.get("_brief", {}))
        number = config.get("_scene_number", episode_index + 1)

        def visible(value):
            return editorial.redact(value, brief, number)

        scene = await self._generate_one_scene(
            ep=visible(episodes[episode_index]),
            i=episode_index,
            total=len(episodes),
            project_context=visible(project_context),
            character_section=visible(character_section),
            scene_outline=visible(scene_outline),
            runtime_target=runtime_target,
            guidance=visible(guidance),
            synopsis=visible(synopsis),
            prev_scene_text=visible(prev_scene_text),
            is_final=number == (len(config.get("_positions") or {}) or len(episodes)),
            draft_model=config.get("_draft_model"),
            simulate_action=config.get("_simulate", False),
        )
        scene.pop("_rehearsal", None)
        previous = [{"content": prev_scene_text}] if prev_scene_text else []
        return clean_generated_headings(previous + [scene], protected=brief.protect, only={len(previous)})[-1]

    async def fill_blanks(
        self,
        current_content: Dict,
        subsection_config: Dict,
        project_context: str
    ) -> Dict:
        """Fill empty fields in a subsection or item based on project context."""
        all_fields = []
        if "fields" in subsection_config:
            all_fields = subsection_config["fields"]
        elif "field_groups" in subsection_config:
            for group in subsection_config["field_groups"]:
                all_fields.extend(group.get("fields", []))
        elif "cards" in subsection_config:
            all_fields = subsection_config["cards"]

        empty_fields = [f for f in all_fields if not current_content.get(f.get("key", ""))]
        if not empty_fields:
            return {"content": current_content, "message": "All fields are already filled."}

        field_descriptions = "\n".join(
            f"- {f['key']} ({f['label']}): {f.get('placeholder', f['label'])}" for f in empty_fields
        )

        prompt = f"""You are an expert screenwriting assistant.

## Project Context
{project_context}

## Existing Content
{json.dumps({k: v for k, v in current_content.items() if v}, indent=2)}

## Task
Fill in the following empty fields based on the project context and existing content:
{field_descriptions}

Return a JSON object with the field keys as keys and the generated content as string values."""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are an expert screenwriter. Return valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=2000,
                json_mode=True,
            )
            result = json.loads(text)
            return {"content": result}
        except Exception as e:
            logger.error(f"Fill blanks error: {e}")
            return {"content": {}, "error": str(e)}

    async def give_notes(
        self,
        current_content: Dict,
        subsection_config: Dict,
        project_context: str
    ) -> Dict:
        """Provide AI feedback on filled content."""
        prompt = f"""You are an expert screenwriting coach.

## Project Context
{project_context}

## Content to Review
{json.dumps(current_content, indent=2)}

## Task
Review this content and provide specific, actionable notes. Focus on:
- Story structure and coherence
- Character depth and consistency
- Dramatic tension and stakes
- Pacing and engagement
- Any missing elements or weak points

Return a JSON object with key "notes" containing an array of note strings."""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are an expert screenwriting coach. Return valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=2000,
                json_mode=True,
            )
            result = json.loads(text)
            return {"notes": result.get("notes", [])}
        except Exception as e:
            logger.error(f"Give notes error: {e}")
            return {"notes": [], "error": str(e)}

    async def chat_respond(
        self,
        user_message: str,
        chat_history: List[Dict],
        system_prompt: str,
        project_context: str
    ) -> str:
        """Generate a contextual chat response."""
        messages = [
            {"role": "system", "content": f"{system_prompt}\n\n## Project Context\n{project_context}"}
        ]
        for msg in chat_history[-20:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": user_message})

        try:
            return await chat_completion(
                messages=messages,
                temperature=0.8,
                max_tokens=2000,
            )
        except Exception as e:
            logger.error(f"Chat error: {e}")
            return "I'm having trouble generating a response right now. Please try again."

    async def chat_respond_stream(
        self,
        user_message: str,
        chat_history: List[Dict],
        system_prompt: str,
        project_context: str
    ):
        """Generate a streaming contextual chat response. Yields text chunks."""
        messages = [
            {"role": "system", "content": f"{system_prompt}\n\n## Project Context\n{project_context}"}
        ]
        for msg in chat_history[-20:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": user_message})

        async for chunk in chat_completion_stream(
            messages=messages,
            temperature=0.8,
            max_tokens=2000,
        ):
            yield chunk

    async def chat_action_stream_message(
        self,
        user_message: str,
        chat_history: List[Dict],
        system_prompt: str,
        project_context: str,
        field_definitions: List[Dict],
        current_content: Dict,
        item_type: Optional[str] = None,
    ):
        """Phase 1: Stream conversational response for action mode. Yields text chunks."""
        fields_desc = "\n".join(
            f"- {f.get('key')}: {f.get('label', f.get('key'))} ({f.get('type', 'text')})"
            for f in field_definitions
        )
        current_desc = json.dumps(
            {k: v for k, v in current_content.items() if v}, indent=2
        ) if current_content else "{}"

        create_section = ""
        if item_type:
            create_section = f"""
## Creating New {item_type.replace('_', ' ').title()}s
You may also create new {item_type.replace('_', ' ')}s. For each new {item_type.replace('_', ' ')} you will create,
describe it conversationally using the available fields above. Be specific about the content of each field."""

        action_stream_prompt = f"""{system_prompt}

## Project Context
{project_context}

## Current Section Fields
Available fields you can modify:
{fields_desc}

## Current Values
{current_desc}
{create_section}
## Instructions
You are in ACTION mode. The user wants you to modify their story fields.
Explain conversationally what changes you will make and why. Be specific about
which fields you will update and what the new values will be.
Do NOT output JSON — respond naturally as a writing partner."""

        messages = [{"role": "system", "content": action_stream_prompt}]
        for msg in chat_history[-20:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": user_message})

        async for chunk in chat_completion_stream(
            messages=messages,
            temperature=0.7,
            max_tokens=2000,
        ):
            yield chunk

    async def chat_action_extract_updates(
        self,
        user_message: str,
        assistant_message: str,
        field_definitions: List[Dict],
        current_content: Dict,
        item_type: Optional[str] = None,
    ) -> Dict:
        """Phase 2: Extract field_updates (and optionally list_item_creates) via JSON-mode call."""
        fields_desc = "\n".join(
            f"- {f.get('key')}: {f.get('label', f.get('key'))} ({f.get('type', 'text')})"
            for f in field_definitions
        )
        current_desc = json.dumps(
            {k: v for k, v in current_content.items() if v}, indent=2
        ) if current_content else "{}"

        if item_type:
            item_label = item_type.replace('_', ' ')
            task_instructions = f"""Based on what the assistant described, return a JSON object with:
- "field_updates": an object mapping field keys to their new string values (for subsection-level edits). Use {{}} if none.
- "list_item_creates": an array of objects, each containing field keys mapped to string values for a NEW {item_label} to create. Use [] if none.

Only include items the assistant explicitly described creating."""
        else:
            task_instructions = """Based on what the assistant described, return a JSON object with exactly one key:
- "field_updates": an object mapping field keys to their new string values.
Use an empty object {} if no changes were described.
Only include fields that the assistant explicitly mentioned changing."""

        extraction_prompt = f"""Extract field updates from this conversation.

## Available fields:
{fields_desc}

## Current values:
{current_desc}

## User asked:
{user_message}

## Assistant responded:
{assistant_message}

## Task:
{task_instructions}"""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "Extract field updates as JSON. Return valid JSON only."},
                    {"role": "user", "content": extraction_prompt}
                ],
                temperature=0.3,
                max_tokens=2000,
                json_mode=True,
            )
            result = json.loads(text)
            return {
                "field_updates": result.get("field_updates", {}),
                "list_item_creates": result.get("list_item_creates", []),
            }
        except Exception as e:
            logger.error(f"Action extract updates error: {e}")
            return {"field_updates": {}, "list_item_creates": []}

    async def chat_with_action(
        self,
        user_message: str,
        chat_history: List[Dict],
        system_prompt: str,
        project_context: str,
        field_definitions: List[Dict],
        current_content: Dict,
    ) -> Dict:
        """Chat that can also modify fields. Returns message + field_updates."""
        fields_desc = "\n".join(
            f"- {f.get('key')}: {f.get('label', f.get('key'))} ({f.get('type', 'text')})"
            for f in field_definitions
        )
        current_desc = json.dumps(
            {k: v for k, v in current_content.items() if v}, indent=2
        ) if current_content else "{}"

        action_prompt = f"""{system_prompt}

## Project Context
{project_context}

## Current Section Fields
Available fields you can modify:
{fields_desc}

## Current Values
{current_desc}

## Instructions
You are in ACTION mode. Respond conversationally to the user AND update fields when appropriate.
You MUST return valid JSON with exactly two keys:
- "message": your conversational response (string)
- "field_updates": an object with field keys and new values to apply. Use an empty object {{}} if no changes are needed.

Only update fields the user asks about or that naturally follow from the conversation. Never overwrite fields the user didn't mention unless they ask you to fill everything."""

        messages = [{"role": "system", "content": action_prompt}]
        for msg in chat_history[-20:]:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": user_message})

        text = ""
        try:
            text = await chat_completion(
                messages=messages,
                temperature=0.7,
                max_tokens=3000,
                json_mode=True,
            )
            logger.info(f"Action mode raw response (first 500 chars): {text[:500]}")
            result = json.loads(text)
            return {
                "message": result.get("message", ""),
                "field_updates": result.get("field_updates", {}),
            }
        except json.JSONDecodeError as e:
            logger.error(f"Chat with action JSON parse error: {e}\nRaw text: {text[:1000]}")
            # Try to salvage the response as plain text
            return {
                "message": f"[JSON parse error — raw AI response]: {text[:500]}",
                "field_updates": {},
            }
        except Exception as e:
            logger.error(f"Chat with action error: {type(e).__name__}: {e}", exc_info=True)
            return {
                "message": f"[Error: {type(e).__name__}]: {str(e)}",
                "field_updates": {},
            }

    async def analyze_structure(
        self,
        items: List[Dict],
        template_id: str,
        project_context: str
    ) -> Dict:
        """Analyze episode/scene list structure."""
        prompt = f"""You are an expert screenwriting structure analyst.

## Project Context
{project_context}

## Items to Analyze
{json.dumps(items, indent=2)}

## Task
Analyze the structural integrity of this episode/scene list. Look for:
- Pacing issues (too fast, too slow, uneven)
- Missing story beats
- Narrative arc completeness
- Cliffhanger effectiveness (for series)
- Character development progression
- Tonal consistency

Return a JSON object with:
- "overall_score": 1-10 rating
- "strengths": array of strength observations
- "issues": array of structural issues found
- "suggestions": array of specific improvement suggestions"""

        try:
            text = await chat_completion(
                messages=[
                    {"role": "system", "content": "You are an expert screenwriting structure analyst. Return valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=3000,
                json_mode=True,
            )
            return json.loads(text)
        except Exception as e:
            logger.error(f"Analyze structure error: {e}")
            return {"overall_score": 0, "strengths": [], "issues": [], "suggestions": [], "error": str(e)}


# Singleton
template_ai_service = TemplateAIService()
