"""Transport and domain checks for Writer's four editorial MCP flows."""

import asyncio
import json
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import sessionmaker

from app.mcp_server.session import mcp_session, set_session_factory_override
from app.mcp_server.tools import editorial as editor_tools
from app.models.database import WriterRecord
from app.services import blind_pairs, rehearsal, screenplays
from app.tests.test_mcp_screenwriting import _ctx, _fn, _seed_user_project
from app.tests.test_rehearsal import example, project

TEXT = "INT. BAR - DÍA\n\nOculta la llave.\n\nGolpea la puerta.\n\nSilencio."
PASSAGE = "Golpea la puerta."
ALTERNATIVES = ["Le acerca el oído.", "Golpea con el taco.", "Saca una llave."]
BALLOT = dict(
    descubrimiento="A",
    decision="B",
    cierre="no_aplica",
    filmar="empate",
    confirmed=True,
)


async def generate(instruction, data, **kwargs):
    if "fragmento" in data:
        return dict(
            alternativas=[
                dict(
                    texto=text, prueba=text, maniobra="Acción " + str(n), costo="Demora"
                )
                for n, text in enumerate(ALTERNATIVES)
            ]
        )
    assert set(data) == {"escena", "escena_anterior"}
    return example()


async def judge(instruction, data, **kwargs):
    assert set(data) == {"contexto", "A", "B"}
    return dict(
        descubrimiento="empate",
        decision="A",
        cierre="no_aplica",
        filmar="A",
        motivo="Me convence el gesto.",
    )


@contextmanager
def fake_models():
    with (
        patch.object(rehearsal, "structured", side_effect=generate) as draft,
        patch.object(blind_pairs, "structured", side_effect=judge) as read,
    ):
        yield draft, read


async def exercise_transport(session, owner, tool_names):
    """Called inside the single-use ASGI lifespan in test_mcp_foundation."""
    expected = {
        "screenplay_rehearse",
        "screenplay_rehearsal_apply",
        "screenplay_knowledge",
        "screenplay_compare",
        "screenplay_comparison_vote",
        "screenplay_comparison_read",
        "writer_preferences",
        "writer_preference_remember",
        "writer_preference_forget",
        "writer_memory_set",
    }
    assert expected.issubset(tool_names)
    with mcp_session() as db:
        pid = str(project(db, owner).id)

    async def call(name, **params):
        result = await session.call_tool(name, {"project_id": pid, **params})
        assert not result.isError, result.content
        return result.structuredContent or json.loads(result.content[0].text)

    async def job(name, **params):
        ticket = await call(name, **params)
        for _ in range(80):
            response = await session.call_tool(
                "job_status", dict(job_id=ticket["job_id"])
            )
            assert not response.isError, response.content
            state = response.structuredContent or json.loads(response.content[0].text)
            if state["status"] in {"done", "error"}:
                assert state["status"] == "done", state["error"]
                return state["result"]
            await asyncio.sleep(0.01)
        pytest.fail("MCP job failed to finish")

    with fake_models() as (draft, reader):
        first = await call("screenplay_write", text=TEXT)
        revision = first["revision"]
        loc = dict(base_revision=revision, episode_index=0)
        preview = await job(
            "screenplay_rehearse", fragment=PASSAGE, books=False, blind=True, **loc
        )
        assert set(preview) == {
            "rehearsal_id",
            "revision",
            "episode_index",
            "option_count",
        }
        assert preview["option_count"] == 3
        rid = preview["rehearsal_id"]
        view = await call(
            "screenplay_knowledge", rehearsal_id=rid, who="Eva", through_step=1, **loc
        )
        assert view["view"]["observado"] == [] and "el secreto" not in str(view)
        assert draft.await_count == 2
        pair = await job(
            "screenplay_compare",
            base_revision=revision,
            rehearsal_id=rid,
            first=0,
            second=2,
        )
        assert {pair["A"], pair["B"]} == {PASSAGE, ALTERNATIVES[1]}
        assert (
            not pair["voted"] and not {"key", "votes", "changed", "human"} & pair.keys()
        )
        assert reader.await_count == 2
        ab, ba = [c.args[1] for c in reader.await_args_list]
        assert ab["A"] == ba["B"] == pair["A"]
        assert ab["B"] == ba["A"] == pair["B"]
        assert set(ab["contexto"]) == {"antes", "despues", "formato"}
        ref = {"comparison_id": pair["comparison_id"]}
        assert await call("screenplay_comparison_read", **ref) == pair
        voted = await call("screenplay_comparison_vote", **ref, **BALLOT)
        assert voted["changed"] == ["decision", "filmar"]
        assert voted["human"]["filmar"] == "empate"
        assert [v["filmar"] for v in voted["votes"]] == ["A", "B"]
        assert voted["key"]["A"]["option"] == (0 if pair["A"] == PASSAGE else 2)
        assert await call("screenplay_comparison_read", **ref) == voted
        assert (await call("screenplay_read"))["revision"] == revision
        correction = "Golpea con la suela."
        saved = await call(
            "screenplay_rehearsal_apply",
            base_revision=revision,
            rehearsal_id=rid,
            option=2,
            confirmed=True,
            edited=correction,
        )
        assert saved["revision"] != revision and saved["manual"]
        assert (await call("screenplay_read"))["scenes"][0]["content"] == TEXT.split(
            "\n\n", 1
        )[1].replace(PASSAGE, correction)
        prefs = await call("writer_preferences")
        assert prefs["edits"][0]["after"] == correction and prefs["saved"] == []
        await call(
            "writer_preference_remember",
            base_revision=prefs["revision"],
            key=prefs["edits"][0]["key"],
            signal="ritmo",
            confirmed=True,
        )
        memory = await call("writer_preferences")
        assert not memory["edits"] and memory["saved"][0]["scope"] == "project"
        await call("writer_memory_set", enabled=False, confirmed=True)
        assert (await call("writer_preferences"))["memory"] is False
        await call(
            "writer_preference_forget",
            preference_id=memory["saved"][0]["id"],
            confirmed=True,
        )
        assert (await call("writer_preferences"))["saved"] == []


@pytest.fixture
def story(test_engine):
    set_session_factory_override(
        sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    )
    try:
        uid, token, pid = _seed_user_project()
        ctx = _ctx(token)
        revision = _fn("screenplay_write")(ctx, pid, TEXT)["revision"]
        with fake_models():
            yield ctx, pid, revision, uid
    finally:
        set_session_factory_override(None)


async def poll(ctx, ticket, status="done"):
    for _ in range(100):
        result = await _fn("job_status")(ctx, ticket["job_id"])
        if result["status"] in {"done", "error"}:
            assert result["status"] == status, result["error"]
            return result["result"] if status == "done" else result["error"]
        await asyncio.sleep(0.01)
    pytest.fail("Timeout")


@pytest.mark.anyio
async def test_map_without_interventions_filters_private_facts_and_reuses_saved_plan(
    story,
):
    ctx, pid, rev, _ = story
    with mcp_session() as db:
        db.add(
            WriterRecord(
                project_id=pid, kind="brief", payload=dict(interventions=False)
            )
        )
        db.commit()
    read = _fn("screenplay_knowledge")
    result = await poll(ctx, await read(ctx, pid, rev, 0, through_step=1))
    assert result["view"]["observado"] == [dict(paso=1, accion="Oculta la llave.")]
    assert "motivo" not in str(result) and "secreto" not in str(result)
    rid = result["rehearsal_id"]
    full = await read(ctx, pid, rev, 0, who="autor", omit_step=1, rehearsal_id=rid)
    assert full["view"]["retomas_a_revisar"] == [2]
    assert full["view"]["pasos"][0]["paso"] == 2
    for kwargs in (
        dict(who="Eva", omit_step=1),
        dict(who="Falso"),
        dict(through_step=9),
    ):
        with pytest.raises(HTTPException):
            await read(ctx, pid, rev, 0, rehearsal_id=rid, **kwargs)
    with pytest.raises(HTTPException):
        await _fn("screenplay_rehearse")(ctx, pid, rev, 0, PASSAGE)
    with pytest.raises(HTTPException):
        _fn("screenplay_rehearsal_apply")(ctx, pid, rev, rid, 1, True)


@pytest.mark.anyio
async def test_repeated_passage_ownership_and_keep(story):
    ctx, pid, rev, _ = story
    repeated = TEXT + "\n\n" + PASSAGE
    rev = _fn("screenplay_write")(ctx, pid, repeated, base_revision=rev)["revision"]
    run = _fn("screenplay_rehearse")
    with pytest.raises(HTTPException, match="repite"):
        await run(ctx, pid, rev, 0, PASSAGE)
    pos = repeated.split("\n\n", 1)[1].rfind(PASSAGE)
    with patch.object(
        rehearsal, "simulate", return_value=rehearsal.Score.model_validate(example())
    ):
        ticket = await run(ctx, pid, rev, 0, PASSAGE, start=pos, books=False)
        result = await poll(ctx, ticket)
    assert result["start"] == pos and result["card"] is None
    assert [a["texto"] for a in result["options"]] == ALTERNATIVES
    rid = result["rehearsal_id"]
    _, token, other_pid = _seed_user_project()
    other = _ctx(token)
    with pytest.raises(HTTPException):
        await poll(other, ticket)
    with pytest.raises(HTTPException):
        await run(other, pid, rev, 0, PASSAGE)
    with pytest.raises(HTTPException):
        await _fn("screenplay_knowledge")(other, other_pid, rev, 0, rehearsal_id=rid)
    apply = _fn("screenplay_rehearsal_apply")
    with pytest.raises(HTTPException):
        apply(ctx, pid, rev, rid, 1, False)
    assert apply(ctx, pid, rev, rid, 0, True)["revision"] == rev
    with pytest.raises(HTTPException):
        apply(ctx, pid, rev, rid, 2, True)


@pytest.mark.anyio
async def test_compare_versions_keeps_key_private_until_vote(story):
    ctx, pid, rev, _ = story
    new = _fn("screenplay_write")(ctx, pid, TEXT + "\n\nFin.", base_revision=rev)[
        "revision"
    ]
    with patch("app.mcp_server.tools.comparisons.secrets.randbelow", return_value=1):
        pair = await poll(ctx, await _fn("screenplay_compare")(ctx, pid, new))
    cid = pair["comparison_id"]
    assert pair["A"] == TEXT and pair["B"].endswith("Fin.")
    _, token, other_pid = _seed_user_project()
    for foreign in (pid, other_pid):
        with pytest.raises(HTTPException):
            _fn("screenplay_comparison_read")(_ctx(token), foreign, cid)
        with pytest.raises(HTTPException):
            _fn("screenplay_comparison_vote")(_ctx(token), foreign, cid, **BALLOT)
    vote = _fn("screenplay_comparison_vote")
    with pytest.raises(HTTPException):
        vote(ctx, pid, cid, **dict(BALLOT, confirmed=False))
    result = vote(ctx, pid, cid, **BALLOT)
    assert result["key"] == {"A": {"revision": rev}, "B": {"revision": new}}
    assert vote(ctx, pid, cid, **BALLOT) == result
    with pytest.raises(HTTPException):
        vote(ctx, pid, cid, **dict(BALLOT, filmar="A"))
    assert _fn("screenplay_read")(ctx, pid)["revision"] == new


@pytest.mark.anyio
async def test_no_stale_map_after_concurrent_changes(story):
    ctx, pid, rev, _ = story
    entered = asyncio.Event()
    resume = asyncio.Event()

    async def slow(*args, **kwargs):
        entered.set()
        await resume.wait()
        return rehearsal.Score.model_validate(example())

    with patch.object(rehearsal, "simulate", side_effect=slow):
        ticket = await _fn("screenplay_knowledge")(ctx, pid, rev, 0)
        await asyncio.wait_for(entered.wait(), 2)
        _fn("screenplay_write")(ctx, pid, TEXT + "\n\nSale.", base_revision=rev)
        resume.set()
        assert "409" in await poll(ctx, ticket, "error")
    with mcp_session() as db:
        assert screenplays.records(db, pid, "rehearsal").count() == 0


def test_memory_scopes_and_author_confirmation(story):
    ctx, pid, rev, uid = story
    _, token, other_pid = _seed_user_project()
    other = _ctx(token)
    with mcp_session() as db:
        same_owner = str(project(db, uid).id)
        state = screenplays.current(db, pid)
        custom = "Cambia el paso."
        page = {**state["screenplays"][0], "content": custom}
        saved = screenplays.save(db, pid, [page], base=rev, origin="editor")
        new = saved.content["revision"]
        db.add(
            WriterRecord(project_id=pid, kind="taste", payload=dict(signals=["final"]))
        )
        db.commit()
    prefs = _fn("writer_preferences")
    remember = _fn("writer_preference_remember")
    forget = _fn("writer_preference_forget")
    key = prefs(ctx, pid)["edits"][0]["key"]
    with pytest.raises(HTTPException):
        remember(ctx, pid, new, key, "imagen", False)
    with pytest.raises(HTTPException):
        remember(ctx, pid, rev, key, "imagen", True)
    remember(ctx, pid, new, key, "imagen", True, scope="account")
    item = prefs(ctx, same_owner)["saved"][0]
    assert not item["local"] and custom not in str(item) and "before" not in item
    assert not prefs(other, other_pid)["saved"]
    taste = prefs(ctx, pid)["treatments"][0]
    for pref in [taste, item]:
        with pytest.raises(HTTPException):
            forget(other, other_pid, pref["id"], True)
        with pytest.raises(HTTPException):
            forget(ctx, pid, pref["id"], False)
        forget(ctx, same_owner, pref["id"], True)
    assert not prefs(ctx, pid)["saved"] and not prefs(ctx, pid)["treatments"]


def test_map_removal_tracks_indirect_dependents():
    data = example()
    data["pasos"][0]["perciben"].append("Eva")
    data["pasos"][1]["depende"] = [1]
    data["pasos"].append(dict(data["pasos"][1], depende=[2], retoma=[]))
    view = editor_tools.knowledge(
        rehearsal.Score.model_validate(data), "autor", None, 1
    )
    assert view["decisiones_a_revisar"] == [2, 3]
    assert view["retomas_a_revisar"] == [2]
