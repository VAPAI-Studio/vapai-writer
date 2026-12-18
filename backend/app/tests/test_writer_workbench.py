"""Regressions exercise the real API with SQLite, generated text and Studio mocked."""

import json
import uuid
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from app.models import database as m
from app.services import screenplays as scripts, editorial as ed, doctrine_service as ds
from app.services.knowledge_extraction_service import KnowledgeExtractionService
from app.utils.screenplay_split import split_by_headings, render_document
from app.api.endpoints.wizards import apply_wizard_result_to_db

OWNER = "12345678-1234-5678-1234-567812345678"
TEXT = "INT. BAR - DÍA\n\nAna entra.\n\nE/I. AUTO - DÍA\n\nSale Leo."


@pytest.fixture
def story(db_session):
    p = m.Project(
        id=str(uuid.uuid4()),
        owner_id=OWNER,
        title="Prueba",
        template=m.TemplateType.SHORT_MOVIE,
        episode_summary="Antes",
    )
    db_session.add(p)
    db_session.commit()
    return p


def test_batch_replaces_instead_of_resurrecting_deleted_rows(db_session, story):
    def write(s):
        return apply_wizard_result_to_db(
            db_session, story, "write", "script_writer_wizard", {"screenplays": s}
        )

    pages = split_by_headings(TEXT)
    assert render_document(pages) == TEXT
    first = write(pages)
    assert write(pages) == first
    assert story.episode_summary_stale
    write(pages[:1])
    assert db_session.query(m.ScreenplayContent).filter_by(project_id=story.id).count() == 1
    assert scripts.read_document(db_session, story.id) == TEXT.split("\n\nE/I")[0]
    for bad in [
        {"content": "[Generation failed: x]"},
        {"content": "", "error": "x"},
        {"content": "incomplete", "finish_reason": "length"},
        "not a scene",
    ]:
        with pytest.raises(HTTPException):
            write([*pages, bad])
    assert len(scripts.current(db_session, story.id)["screenplays"]) == 1
    assert scripts.records(db_session, story.id, "revision").count() == 2


def test_real_editor_approve_restore_and_delivery(client, db_session, mock_auth_headers, story):
    client.headers.update(mock_auth_headers)
    root = f"/api/projects/{story.id}/editorial"
    patch_path = f"/api/phase-data/{story.id}/write/screenplay_editor"
    send = f"/api/projects/{story.id}/send-to-vapai"

    def save(text, base):
        return client.patch(
            patch_path, json={"content": {"screenplays": split_by_headings(text), "base_revision": base}}
        )

    first = save(TEXT, "").json()["content"]["revision"]
    assert save("stale", "").status_code == 409
    second = save("Revisión", first).json()["content"]["revision"]
    assert client.post(send).status_code == 409
    assert client.get(root + "/revision/" + first).json()["text"] == TEXT
    assert (
        client.post(
            root + "/action", json={"action": "restore", "target": first, "base_revision": second}
        ).status_code
        == 200
    )
    state = client.get(root).json()
    assert state["text"] == TEXT and state["revision"] not in (first, second)
    assert (
        client.post(
            root + "/action", json={"action": "approve", "base_revision": state["revision"]}
        ).status_code
        == 200
    )
    with patch(
        "app.api.endpoints.projects.vapai_service.send_screenplay",
        new_callable=AsyncMock,
        return_value={"vapai_project_id": "abc", "vapai_episode_id": "xyz"},
    ) as remote:
        assert client.post(send).status_code == 200
        assert client.post(send).status_code == 200
        assert remote.await_count == 1
        assert remote.call_args.kwargs["fountain_text"] == TEXT


def test_detect_divergence_and_pending_delivery(db_session, story):
    pd = scripts.save(db_session, story.id, split_by_headings(TEXT))
    pd.content = {**pd.content, "approved_revision": pd.content["revision"]}
    db_session.commit()
    db_session.query(m.ScreenplayContent).filter_by(project_id=story.id).first().content = "Wrong!"
    db_session.commit()
    with pytest.raises(HTTPException):
        scripts.read_document(db_session, story.id, verify=True)
    scripts.begin_delivery(db_session, story, "studio", TEXT)
    with pytest.raises(HTTPException):
        scripts.begin_delivery(db_session, story, "studio", TEXT)


def test_preserve_other_ten_even_when_reordered():
    order = [str(i) for i in range(12)]
    old = [{"source_id": k, "scene_id": "stable" + k, "content": k} for k in order]
    result = scripts.merge_selection(
        old, [{"source_id": k, "content": "edited"} for k in ("2", "6")], order[::-1]
    )
    assert [r["scene_id"] for r in result] == ["stable" + k for k in order[::-1]]
    assert [r["source_id"] for r in result if r["content"] == "edited"] == ["6", "2"]


def test_action_reading_starts_from_pages_without_author_rationale(client, mock_auth_headers, db_session, story):
    client.headers.update(mock_auth_headers)
    root = f"/api/projects/{story.id}/editorial"
    rid = scripts.save(db_session, story.id, split_by_headings(TEXT)).content["revision"]
    db_session.commit()
    query = "Ella disimula porque sabe algo."
    with patch(
        "app.api.endpoints.editorial.ask", new_callable=AsyncMock,
        side_effect=[{"duda": "¿Se va?"}, {"nota": "Falta el indicio."}],
    ) as calls:
        response = client.post(root + "/read", json={"mode":"action", "base_revision":rid,"question":query})
    assert response.status_code == 200
    first, second = calls.await_args_list
    assert query not in str(first) and "Ana entra." in str(first)
    assert "justo ahí" in first.args[0] and "relación con el pasado" in second.args[0]
    assert query == second.args[1]["consulta"] and "¿Se va?" in str(second)
    assert scripts.current(db_session, story.id)["revision"] == rid


def test_blind_pass_then_partial_edit(client, mock_auth_headers, db_session, story):
    client.headers.update(mock_auth_headers)
    root = f"/api/projects/{story.id}/editorial"
    rid = scripts.save(db_session, story.id, split_by_headings(TEXT)).content["revision"]
    db_session.commit()
    assert (
        client.put(
            root + "/brief",
            json={"decisions": "La puerta es azul", "protect": "Sale Leo.", "books": "off"},
        ).status_code
        == 200
    )
    assert client.put(root + "/brief", json={"protect": "ABC", "forbid": "ABC"}).status_code == 422
    answers = [
        json.dumps({"duda": "¿Se va?"}),
        json.dumps(
            {
                "nota": "test",
                "cambios": [
                    {"escena": 1, "antes": "Ana entra.", "despues": "Ana deja una moneda."},
                    {"escena": 2, "antes": "Sale Leo.", "despues": "Sale Ana."},
                    {"escena": 1, "antes": "Inventado", "despues": "Nada"},
                ],
            }
        ),
    ]
    with patch(
        "app.api.endpoints.editorial.chat_completion", new_callable=AsyncMock, side_effect=answers
    ) as ai:
        response = client.post(root + "/read", json={"base_revision": rid, "use_books": True})
        assert response.status_code == 200, response.text
        calls = [c.kwargs["messages"][1]["content"] for c in ai.call_args_list]
        assert "puerta" not in calls[0] and "puerta" in calls[1]
        assert response.json()["sent"] == []
    changes = response.json()["answer"]["cambios"]
    assert len(changes) == 2
    req = {"base_revision": rid, "reading_id": response.json()["id"]}
    assert (
        client.post(
            root + "/apply", json={**req, "changes": [{**changes[0], "despues": "Inventado"}]}
        ).status_code
        == 409
    )
    assert client.post(root + "/apply", json={**req, "changes": changes}).status_code == 409
    assert client.post(root + "/apply", json={**req, "changes": changes[:1]}).status_code == 200
    assert client.get(root).json()["text"] == TEXT.replace("Ana entra.", "Ana deja una moneda.")


def test_access_is_project_scoped(client, mock_auth_headers, story, db_session):
    story.owner_id = str(uuid.uuid4())
    db_session.commit()
    root = f"/api/projects/{story.id}/editorial"
    assert client.get(root, headers=mock_auth_headers).status_code == 404
    assert client.put(root + "/brief", json={}, headers=mock_auth_headers).status_code == 404


def test_final_cut_and_reveal():
    brief = ed.Brief(cut="¿Alguna me ve?", reveals="2 | Ana | La foto")
    assert ed.redact({"line": "La foto"}, brief, 1) == {"line": "[reservado]"}
    assert ed.redact("La foto", brief, 2) == "La foto"
    assert len(ed.issues([{"content": "La foto\n¿Alguna me ve?\nGrita."}], brief)) == 2
    assert ed.issues([{"content": "¿Alguna me ve?"}], brief) == []


def test_agent_cannot_replace_structure_or_protected_lines():
    raw = {
        "screenplays": [{"episode_index": 0, "content": "Final", "scene_id": "s1"}],
        "rubric_scores": [1],
    }
    for after in [
        [],
        [{"episode_index": 0, "content": "Después"}],
        [{"episode_index": 1, "content": "Final"}],
    ]:
        assert (
            ed.checked_review(
                raw, {"screenplays": after}, {"auto_rewrite": True, "_brief": {"cut": "Final"}}
            )
            == raw
        )


def test_sources_and_normalized_tags():
    def c(i, body):
        return SimpleNamespace(id=i, book_id=1, chunk_index=i, content=body, is_deleted=False)

    snip = c(0, "primero segundo tercero")
    assert (
        ds.verified_passage(snip, [c(0, "primero segundo"), c(1, "segundo tercero")])["end_chunk"] == "1"
    )
    assert ds.verified_passage(snip, [c(0, "primero segundo"), c(2, "segundo tercero")]) is None
    assert ds.normalize_tag("From: Pacing") == "pacing"
    assert not ds.rank([], "nada", "short_movie")


def test_long_chapter_includes_tail_without_repeating_concepts():
    service = KnowledgeExtractionService()
    seen = []

    async def extract(text, *args):
        seen.append(text)
        return []

    with patch.object(service, "extract_concepts", side_effect=extract):
        asyncio.run(service.process_chapter("x" * 27000 + "The End", "Largo", "Libro"))
    assert seen[-1].endswith("The End") and all(len(s) <= 8000 for s in seen)


def test_cap_reserves_before_concurrent_calls_and_accounts_for_failure(monkeypatch):
    from sqlalchemy import create_engine, text
    from app import db
    from app.services.usage_budget import reserve, BudgetExceeded, settings

    engine = create_engine("sqlite://")
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(settings, "WRITER_PRICES", {"test": (1, 1)})
    monkeypatch.setattr(settings, "WRITER_LIMIT_USD", 0.0016)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE writer_budget(period TEXT PRIMARY KEY, spent INTEGER)"))
        conn.execute(
            text(
                "CREATE TABLE writer_usage(id TEXT PRIMARY KEY, period TEXT, model TEXT, micros INTEGER, state TEXT)"
            )
        )
    with reserve("test", "a", 100) as record:
        with pytest.raises(BudgetExceeded):
            with reserve("test", "b", 100):
                pytest.fail("Double reservation")
        record(SimpleNamespace(usage=SimpleNamespace(input_tokens=20, output_tokens=30)))
    with pytest.raises(ValueError):
        with reserve("test", "b", 100):
            raise ValueError("lost network response")
    with engine.connect() as conn:
        assert conn.execute(text("select spent from writer_budget")).scalar() > 1100
        assert conn.execute(text("select count(*) from writer_usage where state='failed'")).scalar() == 1


def test_epub_anchors_and_spanish_alias(tmp_path):
    from ebooklib import epub
    from app.services.reference_catalog import index_entries, find
    from app.services.document_service import document_service

    book = epub.EpubBook()
    book.set_identifier("test")
    book.set_title("Urban Setting Thesaurus")
    book.set_language("en")
    chapter = epub.EpubHtml(title="Two", file_name="part.xhtml")
    chapter.content = '<h2 id="a">One</h2><p>POSSIBLE SOURCES OF CONFLICT</p><h2 id="b">Two</h2><p>POSSIBLE SOURCES OF CONFLICT</p>'
    book.add_item(chapter)
    book.toc = [
        epub.Link("part.xhtml#a", "Ice Cream Parlor", "a"),
        epub.Link("part.xhtml#b", "City Bus", "b"),
    ]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = [chapter]
    path = str(tmp_path / "two.epub")
    epub.write_epub(path, book)
    pages = document_service.extract_text_from_epub(path)
    entries = index_entries(book.title, pages)
    assert [e["location"] for e in entries] == ["part.xhtml#a", "part.xhtml#b"]
    assert find(entries, "heladería")[0]["title"] == "Ice Cream Parlor"
    assert find(entries, "Ómnibus")[0]["title"] == "City Bus"


def test_retrieval_respects_edition_quality_source_and_exceptions(db_session):
    for active in (True, False):
        book = m.Book(
            owner_id=OWNER,
            title="Writing Short Films",
            filename="short.pdf",
            file_type="pdf",
            metadata_={"active": active},
            status=m.BookStatus.COMPLETED,
        )
        db_session.add(book)
        db_session.flush()
        db_session.add(
            m.Concept(
                book_id=book.id,
                name="On-the-Nose Dialogue Correction",
                definition="Dialogue",
                tags=["short_film", "from: subtext"],
                quality_score=0.9,
            )
        )
    db_session.flush()
    cards = ds.search_problem(db_session, "short_movie", "subtexto")
    assert len(cards) == 1 and "confesión" in cards[0]["questions"][2]
    assert not ds.search_problem(db_session, "short_movie", "subtexto", "No existe")
    assert not ds.search_problem(db_session, "short_movie", "continuidad")


def test_default_rewrite_off_and_missing_rubric_axis_is_distinct_from_na():
    from app.services.template_ai_service import template_ai_service as ai

    scores = {a: 5 for a in ai.RUBRIC_AXES}
    scores["voice_distinction"] = None
    with patch(
        "app.services.template_ai_service.chat_completion",
        new_callable=AsyncMock,
        return_value=json.dumps(scores),
    ):
        critique = asyncio.run(ai._critique_scene("Silencio.", {}, "", ""))
        assert ai._weak_axes(critique, 4) == []
    assert ed.Brief().auto_rewrite is False


def test_blind_trial_counts_disagreement_and_zero_approvals(tmp_path):
    from scripts.editorial_trial import prepare, report

    folder = tmp_path / "trial"
    variant = {"text": "A", "minutes": 12, "usd": 0.1, "approved": False, "critical": False}
    prepare(
        [
            {
                "story": "s1",
                "brief": "test",
                "original": "old",
                "control": variant,
                "candidate": {**variant, "text": "B"},
            }
        ],
        folder,
        39,
    )
    with pytest.raises(ValueError):
        report(folder)
    for path in (folder / "uno.json", folder / "dos.json"):
        deck = json.loads(path.read_text())
        deck[0].update(vote="empate", reason="igual")
        path.write_text(json.dumps(deck))
    result = report(folder)
    assert result["wins"] == 0 and not result["pilot_pass"]
    assert result["candidate"]["cost_per_approved"] is None


def test_world_comparison_preserves_manual_text():
    original = {"id": "goal", "text": "Ana entra.", "revealAt": 2, "learnedAt": 1}
    incoming = {**original, "revealAt": 4}
    before = split_by_headings(TEXT)
    changes = ed.world_changes({"visibleFacts": [original]}, {"visibleFacts": [incoming]}, before)
    assert changes[0]["scenes"] == [1] and changes[0]["incoming"]["revealAt"] == 4
    assert render_document(before) == TEXT


def test_missing_scene_retry_and_idempotent_apply(client, db_session, mock_auth_headers, story):
    client.headers.update(mock_auth_headers)
    plan = m.PhaseData(project_id=story.id, phase="scenes", subsection_key="scene_list", content={})
    db_session.add(plan)
    db_session.flush()
    for i in range(3):
        db_session.add(
            m.ListItem(
                phase_data_id=plan.id, item_type="scene", sort_order=i, content={"summary": str(i)}
            )
        )
    db_session.flush()
    from app.api.endpoints.wizards import _scene_episodes_for_regen

    episodes = _scene_episodes_for_regen(db_session, story.id)
    lookup = {s["source_id"]: s for s in episodes}
    pages = [{"episode_index": i, "content": str(i), "title": str(i)} for i in range(3)]
    pages[1]["error"] = "timeout"
    run = m.WizardRun(
        project_id=story.id,
        phase="write",
        wizard_type="script_writer_wizard",
        status="completed",
        config={
            "episodes": episodes,
            "source_ids": list(lookup),
            "outline_hash": scripts.digest(lookup),
            "base_revision": "",
        },
        result={"screenplays": pages},
    )
    db_session.add(run)
    db_session.commit()
    root = f"/api/wizards/{run.id}"
    assert client.post(root + "/apply").status_code == 422
    assert not scripts.current(db_session, story.id)
    with patch(
        "app.api.endpoints.wizards.template_ai_service.regenerate_single_scene",
        new_callable=AsyncMock,
        return_value={"episode_index": 1, "content": "retry", "title": "1"},
    ) as generate:
        assert client.post(root + "/retry-failed").json() == {"remaining": 0}
        assert generate.await_count == 1
    first = client.post(root + "/apply")
    assert first.status_code == 200, first.text
    assert client.post(root + "/apply").json() == first.json()
    assert scripts.records(db_session, story.id, "revision").count() == 1
    assert [s["content"] for s in scripts.current(db_session, story.id)["screenplays"]] == [
        "0",
        "retry",
        "2",
    ]


def test_restart_keeps_completed_chapters(tmp_path, db_session):
    from app.services import book_processing_service as svc

    path = tmp_path / "draft.txt"
    path.write_text("synthetic")
    book = m.Book(
        owner_id=OWNER, title="Craft", filename="draft.txt", file_type="txt", status=m.BookStatus.PENDING
    )
    db_session.add(book)
    db_session.commit()
    chapters = [{"title": "A", "text": "first"}, {"title": "B", "text": "second"}]

    def response(name):
        return {
            "concepts": [{"name": name, "definition": name, "quality_score": 1}],
            "relationships": [],
            "snippets": [],
        }

    async def embed(items):
        return [[0.0] * 1536 for item in items]

    with (
        patch.object(svc.document_service, "split_into_chapters", return_value=chapters),
        patch.object(svc.embedding_service, "embed_batch", side_effect=embed),
        patch.object(
            svc.knowledge_extraction_service,
            "process_chapter",
            side_effect=[response("first"), asyncio.CancelledError(), response("second")],
        ) as process,
    ):
        asyncio.run(svc.book_processing_service.process_book(book.id, str(path), db_session))
        assert (
            book.chapters_processed == 1
            and book.metadata_["checkpoints"][0]["concepts"][0]["name"] == "first"
        )
        asyncio.run(
            svc.book_processing_service.process_book(book.id, str(path), db_session, start_chapter=1)
        )
        assert process.await_count == 3
        assert {c.name for c in db_session.query(m.Concept).filter_by(book_id=book.id)} == {
            "first",
            "second",
        }
        assert "checkpoints" not in book.metadata_


def test_unlinked_import_cannot_be_replaced_by_position():
    with pytest.raises(HTTPException) as err:
        scripts.merge_selection(
            split_by_headings(TEXT), [{"source_id": "b", "content": "edit"}], ["a", "b"]
        )
    assert err.value.status_code == 409


def test_edition_switch_roundtrip_with_same_title(client, db_session, mock_auth_headers, story):
    from app.api.endpoints.books import activate_edition

    ids = []
    for active in [True, False]:
        book = m.Book(
            owner_id=OWNER,
            title="Test de edición",
            filename="test.pdf",
            file_type="pdf",
            status=m.BookStatus.COMPLETED,
            metadata_={"active": active, "index": [{"title": "lugar"}]},
        )
        db_session.add(book)
        db_session.flush()
        ids.append(book.id)
    db_session.commit()
    for idx in [1, 0]:
        activate_edition(uuid.UUID(str(ids[idx])), None, db_session)
        assert [db_session.get(m.Book, k).metadata_["active"] for k in ids] == [idx == 0, idx == 1]
        response = client.get(f"/api/projects/{story.id}/editorial", headers=mock_auth_headers)
        assert response.json()["sources"].count("Test de edición") == 1


def test_legacy_requires_explicit_reconciliation_and_approval(
    client, db_session, mock_auth_headers, story
):
    client.headers.update(mock_auth_headers)
    root = f"/api/projects/{story.id}"
    db_session.add(
        m.ScreenplayContent(
            project_id=story.id, content="Antiguo", formatted_content={"episode_index": 0}
        )
    )
    db_session.add(
        m.PhaseData(
            project_id=story.id,
            phase="write",
            subsection_key="screenplay_editor",
            content={"screenplays": [{"content": "En pantalla"}]},
        )
    )
    db_session.commit()
    assert client.post(root + "/send-to-vapai").status_code == 409
    state = client.get(root + "/editorial").json()
    assert state["legacy"] == ["Antiguo"]
    assert (
        client.post(
            root + "/editorial/action", json={"action": "approve", "base_revision": ""}
        ).status_code
        == 409
    )
    assert (
        client.post(
            root + "/editorial/action",
            json={"action": "reconcile", "base_revision": "", "target": state["legacy_key"]},
        ).status_code
        == 200
    )
    assert client.post(root + "/send-to-vapai").status_code == 409
    revision = client.get(root + "/editorial").json()["revision"]
    assert (
        client.post(
            root + "/editorial/action", json={"action": "approve", "base_revision": revision}
        ).status_code
        == 200
    )
    assert scripts.read_document(db_session, story.id, verify=True) == "En pantalla"
    assert (
        client.patch(
            f"/api/phase-data/{story.id}/write/screenplay_editor", json={"content": {"screenplays": []}}
        ).status_code
        == 409
    )


def test_index_only_never_sends_the_book(tmp_path, db_session):
    from app.services.book_processing_service import book_processing_service

    src = tmp_path / "index.epub"
    src.write_bytes(b"fixture")
    book = m.Book(
        owner_id=OWNER,
        title="Urban Setting Thesaurus",
        filename=src.name,
        file_type="epub",
        metadata_={"index_only": True},
        status=m.BookStatus.PENDING,
    )
    db_session.add(book)
    db_session.commit()
    pages = [
        {"chapter_title": "Ice Cream Parlor", "text": "POSSIBLE SOURCES OF CONFLICT", "location": "p#a"}
    ]
    with (
        patch("app.services.book_processing_service.document_service.extract_text", return_value=pages),
        patch("app.services.book_processing_service.embedding_service.embed_batch") as api,
    ):
        asyncio.run(book_processing_service.process_book(book.id, str(src), db_session))
        api.assert_not_called()
    assert book.status == m.BookStatus.COMPLETED
    assert book.metadata_["index"][0]["aliases"] == ["heladería"]


def test_comparison_reads_previous_only_after_blind_pass(client, db_session, mock_auth_headers, story):
    pd = scripts.save(db_session, story.id, split_by_headings(TEXT))
    pages = [dict(s) for s in pd.content["screenplays"]]
    pages[0]["content"] = "Ana sale."
    revision = scripts.save(db_session, story.id, pages).content["revision"]
    db_session.commit()
    with patch(
        "app.api.endpoints.editorial.chat_completion",
        new_callable=AsyncMock,
        side_effect=['{"duda":"Se va"}', '{"nota":"Cambió la acción"}'],
    ) as ai:
        response = client.post(
            f"/api/projects/{story.id}/editorial/read",
            headers=mock_auth_headers,
            json={"mode": "balance", "base_revision": revision},
        )
        assert response.status_code == 200, response.text
        calls = [c.kwargs["messages"][1]["content"] for c in ai.call_args_list]
        assert "Ana entra." not in calls[0] and "Ana entra." in calls[1]
        assert response.json()["answer"]["cambios"] == []
