"""Membership changes share project data, including when called over MCP."""

import json
from datetime import datetime
from uuid import uuid4

import pytest

from app.models import database as m
from app.services import editorial, screenplays
from app.tests.test_rehearsal import project


@pytest.fixture
def library(client, mock_auth_headers):
    client.headers.update(mock_auth_headers)
    response = client.post("/api/shows/", json={"title": "Historias sueltas"})
    assert response.status_code == 201, response.text
    sid = response.json()["id"]
    return client, sid, f"/api/shows/{sid}/episodes"


def test_move_keeps_originals_and_history(library, db_session):
    client, sid, path = library
    db = db_session
    existing = client.post(path, json={"title": "Piloto", "episode_number": 4})
    assert existing.status_code == 201, existing.text
    old, new = project(db), project(db)
    old.created_at = datetime(2025, 1, 2)
    new.created_at = datetime(2025, 2, 3)
    old.template_config = {"framework": "save_the_cat"}
    old.vapai_project_id = "studio-original"
    old.vapai_episode_id = "studio-ep"
    old.episode_summary = "Una llave."
    db.add(
        m.PhaseData(
            project_id=old.id,
            phase=m.PhaseType.IDEA,
            subsection_key="seed",
            content={"text": "La idea"},
        )
    )
    first = screenplays.save(
        db, old.id, [dict(content="Abre.", episode_index=0)]
    ).content
    screenplays.save(
        db, old.id, [dict(content="Cierra.", episode_index=0)], base=first["revision"]
    )
    db.commit()
    ids = [str(new.id), str(old.id)]

    def snapshot():
        db.expire_all()
        return (
            old.created_at,
            old.template,
            old.template_config,
            old.current_phase,
            old.episode_summary,
            old.vapai_project_id,
            old.vapai_episode_id,
            {str(r.id): r.content for r in old.phase_data},
            {
                str(r.id): r.payload
                for r in db.query(m.WriterRecord).filter_by(project_id=old.id)
            },
        )

    before = snapshot()
    assert before[-1]
    request = {"project_ids": ids}
    response = client.post(path + "/attach", json=request)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["continuity_mode"] == "anthology" and result["moved_count"] == 2
    assert [(p["project_id"], p["episode_number"]) for p in result["episodes"]] == [
        (ids[1], 5),
        (ids[0], 6),
    ]
    assert snapshot() == before
    config = {}
    editorial.configure(db, old, config)
    assert config["_format"] == "short_movie"
    assert editorial.project_direction(db, old).startswith("Corto.")
    assert {p["id"] for p in client.get("/api/projects/").json()}.isdisjoint(ids)
    assert [p["id"] for p in client.get(path).json()] == [
        existing.json()["id"],
        *reversed(ids),
    ]
    assert client.post(path + "/attach", json=request).json()["moved_count"] == 0
    assert (
        client.post(path, json={"title": "Duplicado", "episode_number": 5}).status_code
        == 409
    )
    assert client.get(f"/api/projects/{old.id}").json()["show_id"] == sid

    season = m.Season(show_id=sid, number=1)
    db.add(season)
    db.flush()
    slot = m.EpisodeSlot(
        season_id=season.id,
        slot_number=1,
        title="El plan",
        project_id=old.id,
        plan_stale=True,
    )
    old.season_id = season.id
    db.add(slot)
    db.commit()
    one = {"project_ids": [ids[1]]}
    assert client.post(path + "/detach", json=one).json()["moved_count"] == 1
    assert client.post(path + "/detach", json=one).json()["moved_count"] == 0
    assert snapshot() == before
    assert slot.title == "El plan" and slot.project_id is None and not slot.plan_stale
    assert old.season_id is old.show_id is old.episode_number is None
    assert new.episode_number == 6
    assert ids[1] in {p["id"] for p in client.get("/api/projects/").json()}


def test_atomic_ownership_validation_and_cross_show_conflicts(library, db_session):
    client, sid, path = library
    a, b = project(db_session), project(db_session)
    own, other = str(a.id), str(b.id)
    foreign_id = str(project(db_session, str(uuid4())).id)
    foreign_show = m.Show(owner_id=str(uuid4()), title="Ajena")
    db_session.add(foreign_show)
    db_session.commit()
    assert (
        client.post(
            f"/api/shows/{foreign_show.id}/episodes/attach", json={"project_ids": [own]}
        ).status_code
        == 404
    )
    another = client.post("/api/shows/", json={"title": "Otra"}).json()["id"]
    elsewhere = f"/api/shows/{another}/episodes"
    assert (
        client.post(elsewhere + "/attach", json={"project_ids": [other]}).status_code
        == 200
    )
    for ids, status in [
        ([], 422),
        ([own, own], 422),
        ([own, "bad"], 422),
        ([own, str(uuid4())], 404),
        ([own, foreign_id], 404),
        ([own, other], 409),
    ]:
        assert (
            client.post(path + "/attach", json={"project_ids": ids}).status_code
            == status
        )
    assert (
        client.post(path + "/detach", json={"project_ids": [other]}).status_code == 409
    )
    assert client.get(path).json() == []
    assert client.get(f"/api/projects/{own}").json()["show_id"] is None
    assert client.get(f"/api/projects/{other}").json()["show_id"] == another


def test_slot_cannot_duplicate_number_after_move(library, db_session):
    client, sid, path = library
    p = project(db_session)
    season = m.Season(show_id=sid, number=1)
    db_session.add(season)
    db_session.flush()
    slot = m.EpisodeSlot(season_id=season.id, slot_number=1, title="Plan original")
    db_session.add(slot)
    db_session.commit()
    assert (
        client.post(path + "/attach", json={"project_ids": [str(p.id)]}).status_code
        == 200
    )
    url = f"/api/slots/{slot.id}"
    assert (
        client.post(url + "/create-episode", json={"template": "episode"}).status_code
        == 409
    )
    assert client.put(url, json={"project_id": str(p.id)}).status_code == 200
    assert (
        client.post(path + "/detach", json={"project_ids": [str(p.id)]}).status_code
        == 200
    )
    assert (
        client.post(url + "/create-episode", json={"template": "episode"}).status_code
        == 201
    )


@pytest.mark.parametrize("mode", ["connected", "anthology", "standalone"])
def test_previous_promises_only_in_connected_shows(library, db_session, mode):
    client, sid, path = library
    old, new = project(db_session), project(db_session)
    old.created_at = datetime(2024, 1, 1)
    db_session.query(m.Show).filter_by(id=sid).one().continuity_mode = mode
    db_session.add(
        m.WriterRecord(
            project_id=old.id, kind="brief", payload={"promises": "Recuperar la llave"}
        )
    )
    db_session.commit()
    response = client.post(
        path + "/attach", json={"project_ids": [str(new.id), str(old.id)]}
    )
    assert response.json()["continuity_mode"] == mode
    db_session.expire_all()
    assert ("Recuperar la llave" in editorial.project_direction(db_session, new)) == (
        mode == "connected"
    )


async def exercise_membership_transport(session, tool_names):
    assert {"episode_attach", "episode_detach"} <= set(tool_names)

    async def call(name, **params):
        result = await session.call_tool(name, params)
        assert not result.isError, result.content
        return result.structuredContent or json.loads(result.content[0].text)

    pid = (await call("project_create", title="La mudanza"))["data"]["project_id"]
    sid = (await call("show_create", title="Antología"))["data"]["show_id"]
    args = dict(show_id=sid, project_ids=[pid])
    assert (await call("episode_attach", **args))["moved_count"] == 1
    assert (await call("episode_attach", **args))["moved_count"] == 0
    assert (await call("episode_list", show_id=sid))["episodes"][0]["project_id"] == pid
    assert (await call("episode_detach", **args))["moved_count"] == 1
    assert (await call("project_get", project_id=pid))["data"]["show_id"] is None
