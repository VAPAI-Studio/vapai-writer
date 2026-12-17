"""Contract test using World’s restricted vertical from contracts/vapai-brief/v1."""
import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest

from app.main import app
from app.middleware import RateLimitMiddleware
from app.models.database import Project, PhaseData, Show, User
from app.services.world_brief import WorldBrief, receive_brief


URL = "/api/projects/world-brief"


@pytest.fixture
def brief():
    node = app.middleware_stack
    while node is not None:
        if isinstance(node, RateLimitMiddleware):
            node.requests = {}
            break
        node = getattr(node, "app", None)
    return json.loads((Path(__file__).parent / "fixtures/alf-v01.json").read_text("utf-8"))


def test_review_receive_edit_and_retry(client, db_session, mock_auth_headers, brief):
    def post(query=""):
        return client.post(URL + query, headers=mock_auth_headers, json=brief)

    before = db_session.query(Project).count()
    preview = post("?preview=true")
    assert preview.status_code == 200, preview.text
    assert preview.json()["project_id"] is None
    assert db_session.query(Project).count() == before
    result = post()
    assert result.status_code == 200, result.text
    receipt = result.json()
    assert not receipt["reused"] and receipt["sha256"] == preview.json()["sha256"]
    pid = receipt["project_id"]
    project = db_session.query(Project).filter_by(id=pid).one()
    assert project.template == "vertical_drama"
    assert project.template_config["world_brief"] == brief
    loaded = client.get(f"/api/projects/{pid}", headers=mock_auth_headers)
    assert loaded.status_code == 200, loaded.text
    listed = client.get("/api/projects/", headers=mock_auth_headers)
    assert any(p["id"] == pid for p in listed.json())
    assert loaded.json()["template_config"]["world_sha256"] == receipt["sha256"]
    idea = db_session.query(PhaseData).filter_by(project_id=pid, subsection_key="idea_wizard").one()
    assert idea.content == receipt["idea"]
    assert brief["visibleFacts"][0]["text"] in idea.content["initial_idea"]
    assert "dorso" not in json.dumps(idea.content)
    assert brief["direction"] in idea.content["initial_idea"]
    assert idea.content["runtime_target"] == "60 s"
    url = f"/api/phase-data/{pid}/idea/idea_wizard"
    initial = client.get(url, headers=mock_auth_headers)
    assert initial.status_code == 200, initial.text
    assert initial.json()["content"] == receipt["idea"]
    edited = client.patch(url, headers=mock_auth_headers,
                          json={"content": {"initial_idea": "Guion en revisión"}})
    assert edited.status_code == 200, edited.text
    retry = post().json()
    assert retry["reused"] and retry["project_id"] == pid
    assert db_session.query(Project).count() == before + 1
    assert client.get(url, headers=mock_auth_headers).json()["content"]["initial_idea"] == "Guion en revisión"
    with patch("app.api.endpoints.projects.vapai_service.send_screenplay") as send:
        r = client.post(f"/api/projects/{pid}/send-to-vapai", headers=mock_auth_headers)
        assert r.status_code == 409 and "rehearsal" in r.text
        send.assert_not_called()
    brief["title"] = "Cambio sin nueva revisión"
    assert post("?preview=true").status_code == post().status_code == 409
    brief.update(key=brief["key"].replace("/1/", "/2/"), revision=2, storyVersion=2)
    assert post().json()["project_id"] != pid


@pytest.mark.parametrize("field,value", [
    ("target", "vapai-autopilot"), ("release", "public"), ("key", "other"),
    ("storyVersion", 2), ("scope", "canon"), ("seconds", True), ("session", {}),
    ("eventIds", ["other"]), ("withhold", ["frente"]), ("visibleFacts", []),
])
def test_rejects_invalid_envelope(brief, field, value, client, mock_auth_headers):
    brief[field] = value
    if field == "scope":
        brief["key"] = brief["key"].replace("/sandbox/", "/canon/")
    assert client.post(URL, headers=mock_auth_headers, json=brief).status_code == 422


def test_rejects_early_and_extra_details(brief, client, mock_auth_headers):
    fact = brief["visibleFacts"][0]
    fact["learnedAt"] = 1
    assert client.post(URL, headers=mock_auth_headers, json=brief).status_code == 422
    fact.update(learnedAt=0, session="private")
    assert client.post(URL, headers=mock_auth_headers, json=brief).status_code == 422


@pytest.mark.parametrize("format,template", [("episodio", "episode"), ("corto", "short_movie")])
def test_separate_projects_per_writer(brief, db_session, format, template):
    doc = WorldBrief.model_validate({**brief, "format": format})
    a = receive_brief(db_session, uuid4(), doc)
    b = receive_brief(db_session, uuid4(), doc)
    assert a["project_id"] != b["project_id"]
    assert a["template"] == b["template"] == template
    for result in (a, b):
        idea = db_session.query(PhaseData).filter_by(
            project_id=result["project_id"], subsection_key="idea_wizard").one()
        assert idea.content == result["idea"]


def test_series_with_a_rehearsal_stops_before_any_upload(client, db_session, mock_auth_headers, brief):
    brief.update(format="episodio", storyVersion=3, revision=3,
                 key=brief["key"].replace("/1/", "/3/"))
    receipt = client.post(URL, headers=mock_auth_headers, json=brief).json()
    project = db_session.query(Project).filter_by(id=receipt["project_id"]).one()
    show = Show(id=str(uuid4()), owner_id=project.owner_id, title="Prueba")
    if not db_session.get(User, project.owner_id):
        db_session.add(User(id=project.owner_id, email="world-test@example.invalid", hashed_password="disabled"))
        db_session.flush()
    db_session.add(show)
    db_session.flush()
    project.show_id = show.id
    project.episode_number = 1
    db_session.commit()
    with patch("app.api.endpoints.shows.vapai_service.send_series") as send:
        result = client.post(f"/api/shows/{show.id}/send-to-vapai", headers=mock_auth_headers)
        assert result.status_code == 409 and "rehearsal" in result.text
        send.assert_not_called()
