import asyncio
import json
import random
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.api.endpoints import treatments as api
from app.config import settings
from app.models import database as m
from app.services import ai_provider, editorial, screenplays, treatments as t

OWNER = "12345678-1234-5678-1234-567812345678"


def new_project(db, owner=OWNER):
    p = m.Project(
        id=str(uuid4()),
        owner_id=owner,
        title="Prueba",
        template=m.TemplateType.SHORT_MOVIE,
    )
    db.add(p)
    db.commit()
    return p


@pytest.fixture
def project(db_session, client, mock_auth_headers):
    client.headers.update(mock_auth_headers)
    return new_project(db_session)


def path(project):
    return f"/api/projects/{project.id}/editorial/treatments"


def result():
    entries = [
        dict(
            text=(letter + " ") * 200,
            route="reservado",
            model="modelo oculto",
            references=[{"source": "libro reservado"}],
        )
        for letter in t.LETTERS
    ]
    return dict(
        entries=entries,
        fingerprint=screenplays.digest([r["text"] for r in entries]),
        reviews=[dict(model="evaluador", vote="C", reason="oculto")],
        collisions=[],
        redrafts=0,
    )


def seed(db, p):
    row = m.WriterRecord(
        project_id=p.id,
        kind="treatment",
        payload={"status": "ready", "brief": "Premisa", **result()},
    )
    db.add(row)
    db.commit()
    return row


def test_activation_and_blind_profile_are_separate(client, db_session, project):
    row = seed(db_session, project)
    other = new_project(db_session)
    outsider = new_project(db_session, str(uuid4()))
    root = path(project)
    data = client.get(root).json()
    assert data["rounds"][0]["texts"][1].startswith("B ")
    assert "oculto" not in json.dumps(data) and "reservado" not in json.dumps(data)
    assert client.get(path(outsider)).status_code == 404
    select = dict(
        round_id=str(row.id), letter="B", development_note="Que reconozca el recibo."
    )
    assert client.post(root + "/select", json=select).status_code == 409
    vote = dict(
        fingerprint=row.payload["fingerprint"],
        choice="B",
        note="nota privada",
        remember=True,
        signals=["final", "final"],
    )
    assert client.post(path(other) + f"/{row.id}/vote", json=vote).status_code == 404
    assert (
        client.post(
            root + f"/{row.id}/vote", json={**vote, "fingerprint": "a" * 64}
        ).status_code
        == 409
    )
    assert client.post(root + f"/{row.id}/vote", json=vote).json()["remembered"]
    assert client.post(root + f"/{row.id}/vote", json=vote).status_code == 409
    data = client.get(root).json()
    assert data["rounds"][0]["reviews"][0]["vote"] == "C"
    assert not data["active"]
    assert data["profile"] == {"final": 1}
    assert t.profile(db_session, outsider.owner_id) == {}
    assert t.SIGNALS["final"] in editorial.project_direction(db_session, other)
    assert "nota privada" not in editorial.project_direction(db_session, other)
    assert not t.direction(db_session, other, False)
    assert client.post(root + "/select", json=select).status_code == 200
    assert "B B B" in editorial.project_direction(db_session, project)
    assert "Que reconozca el recibo." in editorial.project_direction(
        db_session, project
    )
    assert "Que reconozca el recibo." not in editorial.project_direction(
        db_session, other
    )
    assert "B B B" not in editorial.project_direction(db_session, other)
    assert screenplays.current(db_session, project.id) == {}
    assert client.post(root + "/select", json={}).status_code == 200
    assert "Que reconozca el recibo." not in editorial.project_direction(
        db_session, project
    )
    assert client.post(root + "/forget", json={}).status_code == 200
    assert not t.direction(db_session, project, True)
    assert client.get(root).json()["rounds"][0]["vote"]["choice"] == "B"


def test_portable_vote_validated_and_single_use(client, project):
    data = result()
    body = dict(
        schema_id="writer-tratamientos-1",
        texts=[e["text"] for e in data["entries"]],
        brief="Lo tuyo, lo mío",
        choice="A",
        signals=["voz"],
        fingerprint=data["fingerprint"],
    )
    root = path(project)
    assert (
        client.post(
            root + "/import", json={**body, "texts": body["texts"][::-1]}
        ).status_code
        == 422
    )
    assert client.post(root + "/import", json=body).status_code == 200
    assert client.post(root + "/import", json=body).status_code == 409
    dash = client.get(root).json()
    assert not dash["profile"] and dash["rounds"][0]["vote"]["external"]
    assert not dash["active"]


def test_library_filters_disabled_and_source(db_session):
    for name in ("Uno", "Dos", "Tres"):
        db_session.add(
            m.Book(
                owner_id=OWNER,
                title=name,
                filename="a",
                file_type="epub",
                status=m.BookStatus.COMPLETED,
                metadata_={
                    "active": name != "Tres",
                    "index": [
                        dict(title="Electrician", family="occupation", location="a")
                    ],
                },
            )
        )
    db_session.commit()
    assert len(t.library(db_session, "short_movie")[1]) == 2
    assert [i["source"] for i in t.library(db_session, "short_movie", "Uno")[1]] == [
        "Uno"
    ]
    assert not t.library(db_session, "short_movie", "Tres")[1]


def test_problem_matching_does_not_force_a_book():
    idx = [
        dict(
            title="DISCOVERING A SPOUSE’S SECRET", family="conflict", source="Tesauro"
        ),
        dict(title="SECRET PASSAGEWAY", family="urban", source="Ciudad"),
        dict(title="CRIME SCENE CLEANER", family="occupation", source="Oficios"),
    ]
    idea = "Una limpiadora clandestina descubre el secreto de su marido."
    assert t.aids(idea, "Conflicto", [], idx)[0]["source"] == "Tesauro"
    assert t.aids(idea, "Personaje y oficio", [], idx)[0]["source"] == "Oficios"
    assert not t.aids(idea, "Punto de vista", [], idx)
    assert not t.aids(idea, "Directo", [], idx)


def plan(i):
    return {k: f"Una acción {k} distinta número {i}" for k in t.STEPS}


def test_two_blind_judges_and_stable_choice(monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "anthropic")
    monkeypatch.setattr(settings, "ANTHROPIC_MODEL", "claude-opus-5-5")
    monkeypatch.setattr(settings, "WRITER_ALTERNATE_MODEL", "claude-sonnet-5-5")
    drafts = []

    async def reply(model, instruction, data, limit):
        if "ejercicios" in data:
            return {"caminos": [plan(i) for i in range(4)]}
        if "propuestas" in data:
            assert set(data) == {"propuestas", "encargo"}
            return dict(
                eleccion=next(
                    i + 1
                    for i, s in enumerate(data["propuestas"])
                    if s["texto"].startswith("1 ")
                ),
                motivo="una acción",
                repetidas=[],
            )
        drafts.append(data)
        return {"tratamiento": (str(len(drafts)) + " ") * 200}

    with patch.object(t, "ask", side_effect=reply):
        r = asyncio.run(
            t.generate("Historia", [], [], ["Mi preferencia"], rng=random.Random(7))
        )
    assert len(r["reviews"]) == 2
    assert len({j["vote"] for j in r["reviews"]}) == 1
    assert sum("preferencias_optativas" in d for d in drafts) == 4
    assert sum(set(d) == {"encargo"} for d in drafts) == 1
    assert (
        len({d["camino_elegido"]["entrada"] for d in drafts if "ejercicio" in d}) == 4
    )
    assert len({entry["model"] for entry in r["entries"]}) == 2
    assert not r["collisions"]


@pytest.mark.parametrize("collision_reads", [1, 2, 3])
def test_semantic_collision_changes_only_experimental_entry(collision_reads):
    producer = AsyncMock()

    async def produce(brief, route, model, tools, taste, avoid, plan):
        return {
            "text": (str(producer.await_count) + " ") * 200,
            "route": route,
            "model": model,
        }

    producer.side_effect = produce

    async def reviewer(model, brief, entries, rng):
        base = t.LETTERS[
            next(i for i, e in enumerate(entries) if e["route"] == "Directo")
        ]
        other = next(letter for letter in t.LETTERS if letter != base)
        return dict(
            vote=base,
            reason="ok",
            pairs=[[other, base]] if producer.await_count < 5 + collision_reads else [],
        )

    with (
        patch.object(t, "draft", producer),
        patch.object(t, "judge", side_effect=reviewer),
        patch.object(t, "design", return_value={}),
        patch.object(t, "ask", return_value={"caminos": [plan(6)]}) as replan,
    ):
        r = asyncio.run(t.generate("Historia", [], [], [], False))
    assert r["redrafts"] == min(collision_reads, 2)
    assert producer.await_count == 5 + r["redrafts"]
    assert all(c.args[1] != "Directo" for c in producer.await_args_list[5:])
    assert "descartar" in producer.await_args_list[5].args[-2]
    assert bool(r["collisions"]) == (collision_reads == 3)
    assert replan.await_count == int(collision_reads > 1)
    if collision_reads > 1:
        assert producer.await_args.args[-1] == plan(6)
        assert len(replan.await_args.args[2]["descartados"]) == 5


def test_background_round_persists_without_exposing_key(client, db_session, project):
    from sqlalchemy.orm import sessionmaker

    factory = sessionmaker(bind=db_session.get_bind())
    root = path(project)
    with (
        patch.object(api, "SessionLocal", factory),
        patch.object(
            t, "generate", new_callable=AsyncMock, return_value=result()
        ) as run,
    ):
        res = client.post(root, json={"idea": "Un secreto familiar.", "books": False})
    assert res.status_code == 202
    assert run.await_args.args[1:3] == ([], [])
    r = client.get(root).json()["rounds"][0]
    assert r["status"] == "ready" and "key" not in r and "reviews" not in r


def test_models_are_per_request_and_ignore_sampling(monkeypatch):
    original = settings.ANTHROPIC_MODEL
    monkeypatch.setattr(settings, "WRITER_LIMIT_USD", None)

    async def report(**kwargs):
        assert "temperature" not in kwargs
        assert kwargs["output_config"]["effort"] == "medium"
        await asyncio.sleep(0)
        return SimpleNamespace(
            content=[
                SimpleNamespace(type="thinking"),
                SimpleNamespace(type="text", text=kwargs["model"]),
            ],
            stop_reason="end_turn",
        )

    client = SimpleNamespace(messages=SimpleNamespace(create=report))
    models = ["claude-sonnet-5-5", "claude-opus-5-5"]

    async def run():
        return await asyncio.gather(
            *(
                ai_provider.chat_completion(
                    [{"role": "user", "content": "hola"}],
                    anthropic_model=m,
                    provider="anthropic",
                    effort="medium",
                )
                for m in models
            )
        )

    with patch.object(ai_provider, "_get_anthropic_client", return_value=client):
        assert asyncio.run(run()) == models
    assert settings.ANTHROPIC_MODEL == original


def test_selected_model_is_scoped_to_project_and_not_freely_addressable(
    client, db_session, project, monkeypatch
):
    monkeypatch.setattr(settings, "AI_PROVIDER", "anthropic")
    row = seed(db_session, project)
    root = path(project)
    client.post(
        root + f"/{row.id}/vote",
        json={"choice": "B", "fingerprint": row.payload["fingerprint"]},
    )
    body = {"round_id": row.id, "letter": "B", "draft_model": "untrusted"}
    assert client.post(root + "/select", json=body).status_code == 422
    body["draft_model"] = settings.WRITER_ALTERNATE_MODEL
    assert client.post(root + "/select", json=body).status_code == 200
    cfg = {}
    editorial.configure(db_session, project, cfg)
    assert cfg["_draft_model"] == settings.WRITER_ALTERNATE_MODEL
    other = new_project(db_session)
    editorial.configure(db_session, other, cfg)
    assert "_draft_model" not in cfg


def test_blind_reader_html_escapes_data_and_keeps_the_key_out_of_plain_text():
    from scripts.treatment_reader import build

    page = build(dict(brief="</script><div>x", **result()))
    assert "modelo oculto" not in page and "libro reservado" not in page
    assert page.count("</script>") == 1 and "writer-tratamientos-1" in page


def test_treatment_length_retry_and_incomplete_response():
    with patch.object(
        t,
        "chat_completion",
        new_callable=AsyncMock,
        side_effect=[
            ai_provider.OutputTruncated("Incomplete provider response"),
            json.dumps({"tratamiento": "corto"}),
            json.dumps({"tratamiento": "bien " * 201}),
        ],
    ) as ask:
        output = asyncio.run(t.draft("Premisa", "Directo", "claude-opus-5-5", [], []))
    assert len(output["text"].split()) == 201
    assert (
        ask.await_args_list[1].kwargs["max_tokens"]
        > ask.await_args_list[0].kwargs["max_tokens"]
    )


def test_changed_ending_alone_is_not_a_new_plan():
    items = [plan(i) for i in range(4)]
    items[-1] = dict(items[0], decision="Entrega el recibo", corte="Salta del tren.")
    assert t.parse_plans({"caminos": items}, 4) is None
    items[-1] = dict(plan(4), corte=items[0]["corte"])
    assert t.parse_plans({"caminos": items}, 4)
    del items[-1]["presion"]
    assert t.parse_plans({"caminos": items}, 4) is None


def test_critic_anchors_to_correct_anonymous_text_before_revealing():
    entries = [dict(text=f"Sale {letter}. Mira. Mira.") for letter in t.LETTERS]

    async def reply(model, instruction, data, limit):
        i = next(p["numero"] for p in data["propuestas"] if "Sale C." in p["texto"])
        assert all(set(p) == {"numero", "texto"} for p in data["propuestas"])
        return dict(
            eleccion=i,
            motivo="El gesto.",
            repetidas=[],
            examen=[
                dict(numero=i, nexo="salto", cita="Sale C.", prueba="¿Cómo supo dónde?")
            ],
            fallos=[
                dict(numero=i, aspecto="cierre", cita="Mira.", motivo="Ambigua."),
                dict(
                    numero=i,
                    aspecto="encargo",
                    cita="Sale B.",
                    motivo="De otra propuesta.",
                ),
                dict(
                    numero=7,
                    aspecto="decision",
                    cita="Sale C.",
                    motivo="Fuera de rango.",
                ),
                dict(
                    numero=i,
                    aspecto="decision",
                    cita="Sale C.",
                    motivo="¿Por qué ahora?",
                ),
            ],
        )

    with patch.object(t, "ask", side_effect=reply):
        j = asyncio.run(t.judge("prueba", "Consigna", entries, random.Random(31)))
    assert j["vote"] == "C" and list(j["issues"]) == ["C"]
    assert [x["aspect"] for x in j["issues"]["C"]] == ["descubrimiento", "decision"]
    data = {**result(), "reviews": [j]}
    assert "reviews" not in t.public(data)
    assert t.public({**data, "vote": {"choice": "A"}})["reviews"] == [j]


@pytest.mark.parametrize("failed", [True, False])
def test_isolated_gap_rewrites_its_own_text_only_and_never_control(failed):
    calls = []

    async def write(brief, route, model, tools, taste, repair, path):
        calls.append((route, repair))
        if repair and failed:
            raise t.InvalidDraft("Extensión")
        text = ("Nuevo " if repair else "Texto de ") + route + "."
        return dict(text=text, route=route, model=model)

    async def judge(model, brief, entries, rng):
        issues = {
            t.LETTERS[i]: [
                dict(quote=e["text"], note="Falta el indicio.", aspect="descubrimiento")
            ]
            for i, e in enumerate(entries)
            if e["route"] in ("Directo", "Conflicto")
        }
        return dict(vote="A", reason="ok", pairs=[], issues=issues)

    with (
        patch.object(t, "design", return_value={}),
        patch.object(t, "draft", side_effect=write),
        patch.object(t, "judge", side_effect=judge) as read,
    ):
        r = asyncio.run(t.generate("Historia", [], [], [], False))
    assert r["redrafts"] == int(not failed) and read.await_count == 1 + int(not failed)
    route, repair = calls[-1]
    assert route == "Conflicto" and repair["original"] == "Texto de Conflicto."
    assert "Directo" not in json.dumps(repair) and not r["collisions"]


def test_worse_rewrite_restores_matching_texts_and_votes():
    async def writer(brief, route, model, tools, taste, avoid, plan):
        return dict(route=route, text=route + (" corregido" if avoid else " original"))

    async def reader(model, brief, entries, rng):
        i = next(i for i, e in enumerate(entries) if e["route"] == "Conflicto")
        issues = [dict(aspect="decision")]
        if "corregido" in entries[i]["text"]:
            issues.append(dict(aspect="cierre"))
        return dict(
            vote=t.LETTERS[i],
            reason=entries[i]["text"],
            pairs=[],
            issues={t.LETTERS[i]: issues},
        )

    with (
        patch.object(t, "design", return_value={}),
        patch.object(t, "draft", side_effect=writer),
        patch.object(t, "judge", side_effect=reader),
    ):
        r = asyncio.run(t.generate("Prueba", [], [], [], False))
    j = r["reviews"][0]
    assert r["redrafts"] == 1
    assert (
        r["entries"][t.LETTERS.index(j["vote"])]["text"]
        == j["reason"]
        == "Conflicto original"
    )
    assert r["fingerprint"] == screenplays.digest([e["text"] for e in r["entries"]])
