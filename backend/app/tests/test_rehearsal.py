import asyncio
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from app.models import database as m
from app.services import edit_memory, editorial, screenplays
from app.services import rehearsal as r
from app.services.template_ai_service import template_ai_service as writer


def example():
    return dict(
        reparto=[
            dict(nombre="Eva", quiere="cobrar", sabe="deuda", supone="huyó"),
            dict(nombre="Raúl", quiere="irse", sabe="el secreto", supone=""),
        ],
        pasos=[
            dict(
                actor="Raúl",
                accion="Oculta la llave.",
                perciben=["público"],
                depende=[],
                retoma=[],
                motivo="escapar",
                si_se_niega="",
                cambia="Cierra.",
                cita="Oculta la llave.",
            ),
            dict(
                actor="Eva",
                accion="Golpea la puerta.",
                perciben=["público", "Raúl"],
                depende=[],
                retoma=[1],
                motivo="reclamar",
                si_se_niega="pierde",
                cambia="Se oye.",
                cita="Golpea la puerta.",
            ),
        ],
    )


def test_individual_knowledge_and_temporal_order():
    data = example()
    plan = r.Score.model_validate(data)
    assert plan.view("Eva", 2)["observado"] == []
    assert "el secreto" not in str(plan.view("Eva", 2))
    assert plan.view("público", 2)["observado"][0]["paso"] == 1
    plan.verify_page("Oculta la llave. Golpea la puerta.")
    with pytest.raises(ValueError):
        plan.verify_page("Golpea la puerta. Oculta la llave.")
    for bad in (0, 1, 2):
        data["pasos"][1]["depende"] = [bad]
        with pytest.raises(ValueError):
            r.Score.model_validate(data)


def test_wizard_uses_plan_only_when_requested():
    with (
        patch.object(
            r,
            "simulate",
            new_callable=AsyncMock,
            return_value=r.Score.model_validate(example()),
        ) as simulation,
        patch(
            "app.services.template_ai_service.chat_completion",
            new_callable=AsyncMock,
            return_value="TITLE: Bar\nINT. BAR - DÍA\nEntra.",
        ) as write,
    ):
        for enabled in [False, True]:
            result = asyncio.run(
                writer._generate_one_scene(
                    {},
                    0,
                    1,
                    "contexto",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    simulate_action=enabled,
                )
            )
            assert ("_rehearsal" in result) == enabled
            assert (
                "Oculta la llave." in write.await_args.kwargs["messages"][-1]["content"]
            ) == enabled
        simulation.assert_awaited_once()


def test_pages_and_bible_are_independent():
    results = r.find_evidence(
        [dict(content="Escena\nSaca el sobre.")],
        {"Biblia": "El sobre es de Raúl."},
        "sobre",
    )
    assert [(x["tipo"], x["linea"]) for x in results] == [
        ("Guion", 2),
        ("Referencia", 1),
    ]


OWNER = "12345678-1234-5678-1234-567812345678"
PAGE = "Oculta la llave.\n\nGolpea la puerta.\n\nGolpea la puerta."


def project(db, owner=OWNER):
    p = m.Project(
        id=str(uuid4()),
        owner_id=owner,
        title="Bar",
        template=m.TemplateType.SHORT_MOVIE,
    )
    db.add(p)
    db.commit()
    return p


@pytest.fixture
def book(client, db_session, mock_auth_headers):
    client.headers.update(mock_auth_headers)
    p = project(db_session)
    state = screenplays.save(
        db_session,
        p.id,
        [dict(content=PAGE, episode_index=0), dict(content="Sigue.", episode_index=1)],
    ).content
    db_session.commit()
    root = f"/api/projects/{p.id}/editorial/rehearsals"
    return (
        p,
        root,
        dict(
            base_revision=state["revision"],
            scene=0,
            text="Golpea la puerta.",
            start=PAGE.rfind("Golpea"),
            books=False,
        ),
    )


def fake_create(client, path, body):
    with (
        patch.object(
            r,
            "simulate",
            new_callable=AsyncMock,
            return_value=r.Score.model_validate(example()),
        ),
        patch.object(
            r,
            "fragments",
            new_callable=AsyncMock,
            return_value=[
                dict(
                    texto=f"Prueba {i}.",
                    prueba=f"Prueba {i}.",
                    maniobra="algo",
                    costo="algo",
                )
                for i in range(3)
            ],
        ),
    ):
        res = client.post(path, json=body)
    assert res.status_code == 200, res.text
    return dict(base_revision=body["base_revision"], id=res.json()["id"], option=2)


def test_apply_exact_range_even_when_repeated(client, db_session, book):
    p, path, body = book
    req = fake_create(client, path, body)
    other = project(db_session, str(uuid4()))
    assert client.get(path.replace(str(p.id), str(other.id))).status_code == 404
    assert (
        client.post(
            path + "/apply", json=dict(req, edited="INT. OTRA - NOCHE")
        ).status_code
        == 422
    )
    assert client.post(path + "/apply", json=req).status_code == 200
    assert client.post(path + "/apply", json=req).status_code == 409
    d = client.get(path).json()
    assert d["pages"] == [PAGE[: body["start"]] + "Prueba 1.", "Sigue."]
    assert not d["edits"] and d["outcomes"][0]["retained"]


def test_keep_does_not_write_a_revision(client, book):
    _, path, body = book
    req = fake_create(client, path, body)
    assert (
        client.post(path + "/apply", json=dict(req, option=0)).json()["revision"]
        == body["base_revision"]
    )
    assert client.post(path + "/apply", json=req).status_code == 409


def test_learning_requires_human_change_and_explicit_consent(client, db_session, book):
    p, path, body = book
    req = fake_create(client, path, body)
    custom = "Guarda el resguardo secreto."
    assert (
        client.post(path + "/apply", json=dict(req, edited=custom)).status_code == 200
    )
    d = client.get(path).json()
    assert not d["saved"] and d["edits"][0]["after"] == custom
    assert not edit_memory.direction(db_session, p)
    consent = dict(
        base_revision=d["revision"],
        key=d["edits"][0]["key"],
        signal="imagen",
        scope="account",
    )
    assert client.post(path + "/learn", json=consent).status_code == 200
    assert client.post(path + "/learn", json=consent).status_code == 409
    assert custom in editorial.project_direction(db_session, p)
    other = project(db_session)
    assert "imagen" in editorial.project_direction(db_session, other)
    assert custom not in editorial.project_direction(db_session, other)
    assert not edit_memory.direction(db_session, project(db_session, str(uuid4())))
    pages = screenplays.current(db_session, p.id)["screenplays"]
    screenplays.save(
        db_session, p.id, [dict(pages[0], content=PAGE), pages[1]], base=d["revision"]
    )
    db_session.commit()
    assert not edit_memory.direction(db_session, other)
    saved = client.get(path).json()["saved"][0]
    assert not saved["active"]
    assert client.post(path + "/forget", json={"id": saved["id"]}).status_code == 200
    assert not client.get(path).json()["saved"]


def test_one_card_and_index_filter():
    index = [
        dict(
            title="DISCOVERING A SPOUSE’S SECRET",
            family="conflict",
            source="Conflict Thesaurus",
            location="12",
        )
    ]
    assert not r.book_tool("Mitad de la tarde", "decision", [], index)
    c = r.book_tool("Es el secreto del marido", "decision", [], index)
    assert c["name"] == index[0]["title"] and all(
        c[k] for k in ("test", "operation", "limit", "location")
    )


def test_disposition_expires_with_page(client, db_session, book):
    p, path, body = book
    item = m.WriterRecord(
        project_id=p.id,
        kind="reading",
        payload=dict(
            revision=body["base_revision"],
            answer={"cambios": [dict(escena=1, antes="Oculta la llave.")]},
        ),
    )
    db_session.add(item)
    db_session.commit()
    res = client.post(
        path + "/disposition",
        json=dict(
            base_revision=body["base_revision"],
            reading=item.id,
            change=0,
            kind="intentional_keep",
        ),
    )
    assert res.status_code == 200
    assert edit_memory.preserved(db_session, p.id, [dict(content=PAGE)])
    assert not edit_memory.preserved(db_session, p.id, [dict(content="Nuevo " + PAGE)])


def test_only_active_participants_need_objectives():
    data = example()
    data["reparto"].append(dict(nombre="Delegación", quiere="", sabe="", supone=""))
    data["pasos"][1]["perciben"].append("Delegación")
    plan = r.Score.model_validate(data)
    assert len(plan.view("Delegación", 3)["observado"]) == 1
    data["reparto"][0]["quiere"] = ""
    with pytest.raises(ValueError):
        r.Score.model_validate(data)


def test_two_independent_reads_do_not_see_process_or_apply_a_change(client, book):
    _, path, body = book
    req = fake_create(client, path, body)
    with patch(
        "app.services.blind_pairs.structured",
        new_callable=AsyncMock,
        return_value=dict(
            descubrimiento="empate",
            decision="B",
            cierre="no_aplica",
            filmar="A",
            motivo="El gesto.",
        ),
    ) as read:
        res = client.post(path + "/compare", json=req)
    assert res.status_code == 200, res.text
    result = res.json()
    assert result["changed"] == ["decision", "filmar"]
    assert [v["filmar"] for v in result["votes"]] == ["A", "B"]
    first, second = [a.args[1] for a in read.await_args_list]
    assert first["A"] == second["B"] == body["text"]
    assert first["B"] == second["A"] == "Prueba 1."
    assert set(first) == {"A", "B", "contexto"}
    assert set(first["contexto"]) == {"antes", "despues", "formato"}
    assert client.get(path).json()["revision"] == body["base_revision"]


def test_extended_comment_does_not_change_text():
    text = "Se oye la puerta."
    data = {
        "alternativas": [
            dict(texto=text, prueba=text, maniobra="a" * 380, costo="Costo")
        ]
    }
    with patch.object(r, "structured", new_callable=AsyncMock, return_value=data):
        assert (
            asyncio.run(r.fragments({"fragmento": "Original"}, count=1))[0]["texto"]
            == text
        )
        data["alternativas"][0]["prueba"] = "Inventado."
        with pytest.raises(ValueError):
            asyncio.run(r.fragments({"fragmento": "Original"}, count=1))


def test_rehearsal_never_changes_part_of_a_heading():
    from fastapi import HTTPException
    from app.api.endpoints.rehearsals import replacement

    page = "INT. BAR - DÍA\n\nAna bebe."
    for start, old, new in ((5, "BAR", "CASA"), (page.index("Ana"), "Ana", "INT.")):
        with pytest.raises(HTTPException):
            replacement([dict(content=page)], editorial.Brief(), 0, start, old, new)
