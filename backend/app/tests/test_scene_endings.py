"""Regression cases for continuous action and scoring the last planned scene."""

import asyncio
import json
from unittest.mock import AsyncMock, patch

import pytest

from app.config import settings
from app.services import doctrine_service
from app.services.template_ai_service import _check_closure, template_ai_service as writer
from app.templates import get_template
from app.utils.screenplay_split import (
    clean_generated_headings,
    render_document,
    split_by_headings,
)


def test_continuous_action_keeps_one_slug_and_all_ids():
    pages = [
        {"episode_index": 0, "content": "INT. LOCAL - DÍA\n\nEntra."},
        {"episode_index": 1, "source_id": "b", "content": "INT. LOCAL — CONTINÚA\n\nFrena."},
        {"episode_index": 2, "scene_id": "c", "content": "INT. LOCAL - DIA\n\nSale."},
    ]
    cleaned = clean_generated_headings(pages)
    assert render_document(cleaned) == "INT. LOCAL - DÍA\n\nEntra.\n\nFrena.\n\nSale."
    assert cleaned[1]["source_id"] == "b" and cleaned[2]["scene_id"] == "c"
    assert cleaned[1]["continues_previous"] and cleaned[2]["continues_previous"]
    assert clean_generated_headings(cleaned) == cleaned
    assert len(split_by_headings(render_document(pages))) == 3
    assert clean_generated_headings(pages[:2], positions=[1, 3]) == pages[:2]
    assert clean_generated_headings(pages[:2], protected="INT. LOCAL — CONTINÚA") == pages[:2]


@pytest.mark.parametrize("separator", [
    "EXT. CASA - DÍA", "INT. CASA - NOCHE", "INT. CASA - MÁS TARDE",
    "INT. CASA - DÍA SIGUIENTE", "INT. PISO - CONTINUO",
    "CORTE A:\n\nINT. CASA - DÍA", "FUNDIDO A NEGRO.\n\nINT. CASA - DÍA",
    "INT. BAR - DÍA\n\nSale.\n\nINT. CASA - DÍA",
])
def test_real_transitions_stay_in_the_script(separator):
    text = f"INT. CASA - DÍA\n\nAbre.\n\n{separator}\n\nCierra."
    assert render_document(clean_generated_headings([{"content": text}])) == text


def test_normalize_within_a_generated_block_and_on_selected_rows_only():
    head = "INT. CASA - DÍA"
    page = {"title": head, "content": f"Abre.\n\n{head}\n\nCierra."}
    result = clean_generated_headings([page])
    assert render_document(result) == f"{head}\n\nAbre.\n\nCierra."
    second = {"content": head + "\n\nEspera."}
    result = clean_generated_headings([page, second], only={1})
    assert result[0] == page and result[1]["content"] == "Espera."
    assert clean_generated_headings([page, {"error": True}, second])[-1] == second


def test_short_template_allows_one_scene_and_chooses_count_by_default():
    template = get_template("short_movie")
    cfg = writer._get_wizard_config(template, "scene_wizard")
    assert cfg["default_count"] == "auto"
    assert "1" in [opt["value"] for opt in cfg["count_options"]]


def test_closure_books_require_a_relevant_principle():
    generic = dict(name="Scene Turn", definition="...", tags=["structure"], quality=1,
                   questions=[], book_id="x")
    ending = dict(generic, name="A Strong Ending", book_id="y")
    assert doctrine_service.rank([generic], "cierre", "short_movie") == []
    assert doctrine_service.rank([generic, ending], "", "short_movie", ["closure"]) == [ending]


@pytest.mark.parametrize("position,auto", [(1, True), (3, True), (3, False)])
def test_closure_is_only_scored_on_real_ending_and_respects_rewrite_flag(monkeypatch, position, auto):
    monkeypatch.setattr(settings, "SCREENPLAY_CRITIQUE_ENABLED", True)
    monkeypatch.setattr(settings, "SCREENPLAY_CRITIQUE_THRESHOLD", 4)
    prompts = []
    feedback = dict.fromkeys(writer.RUBRIC_AXES, 5)
    feedback.update(closure=5, notes={"closure": "Solo marca."},
                    ending_check={"status": "pending", "evidence": "Marca."})

    def answer(**kwargs):
        prompt = kwargs["messages"][-1]["content"]
        prompts.append(prompt)
        if "scoring a single screenplay" in prompt:
            return json.dumps(feedback)
        if "revising one scene" in prompt:
            return "TITLE: El llamado\nINT. BAR - DÍA\n\nDa la dirección."
        if "YOUR TASK" in prompt:
            return "TITLE: El llamado\nINT. BAR - DÍA\n\nMarca."
        return "Sinopsis"

    config = {
        "episodes": [{"source_id": str(position), "summary": "Un llamado"}],
        "_positions": {"1": 1, "2": 2, "3": 3},
        "auto_rewrite": auto,
    }
    with patch("app.services.template_ai_service.chat_completion", new_callable=AsyncMock, side_effect=answer):
        result = asyncio.run(writer._generate_scripts(config, "Encargo", {}))
    entry = result["rubric_scores"][0]
    assert ("closure" in entry["scores"]) == (position == 3)
    assert ("ending_check" in prompts[1]) == (position == 3)
    if position == 3:
        assert entry["scores"]["closure"] == 3
        assert entry["closure_note"] == "Solo marca."
    assert bool(entry.get("rewrote_axes")) == (auto and position == 3)
    assert ("Da la dirección." in result["screenplays"][0]["content"]) == (auto and position == 3)


def test_open_ending_is_a_valid_payoff():
    feedback = dict.fromkeys(writer.RUBRIC_AXES, 5)
    feedback.update(closure=5, ending_check={"status": "explicit_open", "evidence": "Silencio."})
    with patch("app.services.template_ai_service.chat_completion", new_callable=AsyncMock,
               return_value=json.dumps(feedback)):
        result = asyncio.run(writer._critique_scene("Silencio.", {}, "", "Final abierto.", is_final=True))
    assert writer._weak_axes(result, 4) == []
    assert result["closure"] == 5


def test_the_intended_recipient_has_to_be_present_first():
    claim = {"closure": 5, "notes": {}, "ending_check": {
        "status": "paid", "prerequisite": "Atiende la operadora.", "evidence": "Fuimos los dos.",
    }}
    _check_closure(claim, "Atiende la operadora.\n\nANA\nFuimos los dos.")
    assert claim["closure"] == 5
    _check_closure(claim, "ANA\nFuimos los dos.\n\nAtiende la operadora.")
    assert claim["ending_check"]["status"] == "pending"
    assert writer._weak_axes(claim, 4) == ["closure"]
    assert "aparece antes" in claim["notes"]["closure"]


@pytest.mark.parametrize("evidence", ["Ausente.", "Repetida.", None, 1])
def test_unverified_ending_abstains_instead_of_rewriting(evidence):
    claim = {"closure": 5, "notes": {}, "ending_check": {"status": "paid", "evidence": evidence}}
    _check_closure(claim, "Repetida.\n\nRepetida.")
    assert "ending_check" not in claim
    assert claim["closure"] is None
    assert "verificar" in claim["notes"]["closure"]
    assert writer._weak_axes(claim, 4) == []
