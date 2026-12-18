import asyncio
import json
from unittest.mock import AsyncMock, patch

import pytest
from app.config import settings
from app.services import dramatic_action as action
from app.services.template_ai_service import template_ai_service as writer


def finding(anchor, status="gap", cause=""):
    return dict(
        status=status, anchor=anchor, cause=cause, note="Falta el nexo con el pasado."
    )


def report(checks):
    return {
        **dict.fromkeys(writer.RUBRIC_AXES, 5),
        "notes": {},
        "action_checks": checks,
    }


def test_matched_local_quotes_only_in_chronological_order():
    page = "Dobla el papel.\nSale.\nEntra. Sale."
    raw = dict(
        discovery=finding("Entra.", cause="Dobla el papel."),
        decision=finding("Sale."),
        last_image=finding("Dobla el papel.", cause="Entra."),
        other=finding("Entra."),
    )
    assert list(action.verified_checks(raw, page, True)) == ["discovery"]
    assert not action.verified_checks({"decision": finding("Imaginaria.")}, page, True)
    assert not action.verified_checks({"discovery": None}, page, True)
    raw["last_image"] = finding("Entra.")
    assert "last_image" not in action.verified_checks(raw, page, False)


@pytest.mark.parametrize("accepted", [True, False])
def test_gap_rewrite_requires_a_second_local_read_and_earned_evidence(
    monkeypatch, accepted
):
    monkeypatch.setattr(settings, "SCREENPLAY_CRITIQUE_ENABLED", True)
    first = report({"decision": finding("Firma.")})
    revised = (
        report({"decision": finding("Firma.", "earned", "Lee el precio.")})
        if accepted
        else None
    )
    with (
        patch.object(
            writer,
            "_generate_one_scene",
            return_value={"content": "Firma.", "episode_index": 0},
        ),
        patch.object(writer, "_critique_scene", side_effect=[first, revised]) as review,
        patch.object(writer, "_rewrite_scene", return_value="Lee el precio. Firma."),
        patch.object(writer, "_update_synopsis", return_value=""),
    ):
        out = asyncio.run(
            writer._generate_scripts({"episodes": [{}], "auto_rewrite": True}, "", {})
        )
    assert review.await_count == 2
    item = out["rubric_scores"][0]
    assert bool(item.get("kept_original")) != accepted
    assert out["screenplays"][0]["content"] == (
        "Lee el precio. Firma." if accepted else "Firma."
    )


def test_rejected_when_a_new_gap_appears_or_closure_regresses():
    old = report({"discovery": finding("Lee.")})
    improved = report({"discovery": finding("Lee.", "earned")})
    assert action.improved(old, improved)
    assert not action.improved(dict(old, closure=5), dict(improved, closure=3))
    assert not action.improved(old, report({}))
    improved["action_checks"]["decision"] = finding("Vende.")
    assert not action.improved(old, improved)


def test_unverified_findings_cannot_trigger_a_rewrite():
    supplied = report(
        dict(
            discovery=finding("Abre el cajón."),
            decision=finding("Lee."),
            last_image=finding("Lee."),
        )
    )
    with patch(
        "app.services.template_ai_service.chat_completion",
        new_callable=AsyncMock,
        return_value=json.dumps(supplied),
    ) as call:
        result = asyncio.run(
            writer._critique_scene("Lee.", {}, "Abre el cajón.", "CONTEXTO")
        )
    assert writer._weak_axes(result, 4) == ["decision"]
    assert result["notes"]["decision"] == supplied["action_checks"]["decision"]["note"]
    assert "last_image" not in call.await_args.kwargs["messages"][1]["content"]


def test_outline_only_retries_token_limits():
    from app.services.ai_provider import OutputTruncated

    with patch(
        "app.services.template_ai_service.chat_completion",
        new_callable=AsyncMock,
        side_effect=[
            OutputTruncated("limit"),
            '{"scenes":[{"summary":"Descubre la deuda"}]}',
        ],
    ) as call:
        result = asyncio.run(writer._generate_scenes({"count": 1}, "Corto", {}))
    assert len(result["scenes"]) == 1
    assert call.await_count == 2
    first, second = call.await_args_list
    assert second.kwargs["max_tokens"] > first.kwargs["max_tokens"]
    assert second.kwargs["messages"] == first.kwargs["messages"]
    with patch(
        "app.services.template_ai_service.chat_completion",
        new_callable=AsyncMock,
        side_effect=ValueError("Response unavailable from provider"),
    ) as call:
        result = asyncio.run(writer._generate_scenes({"count": 1}, "Corto", {}))
    assert not result["scenes"] and call.await_count == 1


def test_rewrite_constraints_apply_at_the_real_scene_position():
    from app.services.editorial import Brief, respects_scene

    brief = Brief(
        reveals="2 | Ella | mi socio",
        cut="Silencio.",
        protect="Yo.",
        forbid="La moraleja",
    )
    assert respects_scene(brief, "Yo.", "Yo. Es mi socio.", 2, False)
    assert not respects_scene(brief, "Yo.", "Yo. Es mi socio.", 1, False)
    assert not respects_scene(brief, "Yo.", "Yo. Es mi socio.", 2, True)
    assert not respects_scene(brief, "Yo.", "Silencio.", 2, True)
    assert not respects_scene(brief, "Yo.", "Yo. La moraleja.\nSilencio.", 2, True)
    assert respects_scene(brief, "Yo.", "Yo.\nSilencio.", 2, True)


def test_explicit_open_rejects_request_for_an_extra_last_image():
    supplied = report({"last_image": finding("Silencio.")})
    supplied.update(
        closure=5, ending_check={"status": "explicit_open", "evidence": "Silencio."}
    )
    with patch(
        "app.services.template_ai_service.chat_completion",
        new_callable=AsyncMock,
        return_value=json.dumps(supplied),
    ):
        result = asyncio.run(
            writer._critique_scene("Silencio.", {}, "", "Dejar abierto.", is_final=True)
        )
    assert not writer._weak_axes(result, 4)


def test_retry_writes_one_continuous_scene_after_provider_limit():
    from app.services.ai_provider import OutputTruncated

    with patch(
        "app.services.template_ai_service.chat_completion",
        new_callable=AsyncMock,
        side_effect=[
            OutputTruncated("limit"),
            "TITLE: Entrada\nINT. BAR - DÍA\n\nEntra.",
        ],
    ) as call:
        scene = asyncio.run(
            writer._generate_one_scene(
                {},
                0,
                1,
                "Contexto",
                "",
                "",
                "",
                "",
                "",
                "",
                is_final=True,
                draft_model="claude-opus-5-5",
            )
        )
    assert scene["content"] == "INT. BAR - DÍA\n\nEntra."
    first, second = call.await_args_list
    assert second.kwargs["messages"] == first.kwargs["messages"]
    assert second.kwargs["max_tokens"] > first.kwargs["max_tokens"]
    assert second.kwargs["anthropic_model"] == first.kwargs["anthropic_model"]
    assert second.kwargs["effort"] == "medium" and not second.kwargs["thinking"]
