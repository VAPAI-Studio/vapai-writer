"""Reproducible paired trial. Run with PYTHONPATH=. from backend and a private, separate output directory."""

import argparse
import asyncio
from contextvars import ContextVar
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import random
import secrets

from app.config import settings
from app.services import ai_provider, blind_pairs, rehearsal, usage_budget
from app.services.template_ai_service import template_ai_service as writer
from app.utils.screenplay_split import render_document, clean_generated_headings

DRAFT = "claude-opus-5-5"
READER = "claude-sonnet-5-5"
FORMAT = """Escribí el guion literario completo del corto en español rioplatense. Duración objetivo de 4 minutos.
Una escena continua en un solo lugar, con un solo encabezado INT. o EXT., lugar y hora. En texto plano.
Primera línea TITLE: y el título. Después, solo el guion. Dejá blancos entre bloques. Nombre en mayúsculas
y diálogo debajo. Sin markdown, comentarios, rótulos de fin ni créditos."""
arm = ContextVar("arm")


def digest(item):
    return hashlib.sha256(
        json.dumps(item, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    tmp = path.with_suffix(".new")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2))
    tmp.replace(path)


def orders(cases):
    """Counterbalance within each group, with a fair draw for an odd last case."""
    rng = random.SystemRandom()
    result = {}
    for group in sorted({c["group"] for c in cases}):
        ids = [c["id"] for c in cases if c["group"] == group]
        bits = [0, 1] * (len(ids) // 2)
        if len(ids) % 2:
            bits.append(secrets.randbits(1))
        rng.shuffle(bits)
        result.update(zip(ids, bits))
    return result


def meter(folder, cap):
    """Single-process CLI only. Reserve each call before sending, including failed calls."""
    from anthropic.types import Message

    if settings.AI_PROVIDER != "anthropic" or not 0 < cap <= 9:
        raise ValueError("Requiere Anthropic y un límite de hasta USD 9.")
    client = ai_provider._get_anthropic_client()
    send = client.messages.create
    path = folder / "ledger.json"
    rows = read(path) if path.exists() else []

    async def measured(**kwargs):
        name, limit = arm.get()
        key = digest([name, kwargs])
        dest = folder / (key + ".cache")
        if dest.exists():
            return Message.model_validate_json(dest.read_text())
        model = kwargs["model"]
        hold = usage_budget.estimate(model, kwargs, kwargs["max_tokens"]) * 1.25
        if (
            sum(r["micros"] for r in rows) + hold > cap * 1e6
            or sum(r["micros"] for r in rows if r["arm"] == name) + hold > limit * 1e6
        ):
            raise usage_budget.BudgetExceeded(name)
        if any(r["key"] == key for r in rows):
            raise ValueError("Revisar llamada pendiente antes de repetir.")
        row = dict(
            key=key, arm=name, model=model, micros=math.ceil(hold), state="reserved"
        )
        rows.append(row)
        write(path, rows)
        result = await send(**kwargs)
        u = result.usage
        i, o = settings.WRITER_PRICES[model]
        count = (
            u.input_tokens
            + 1.25 * (u.cache_creation_input_tokens or 0)
            + 0.1 * (u.cache_read_input_tokens or 0)
        )
        row.update(
            micros=math.ceil(count * i + u.output_tokens * o),
            state=result.stop_reason,
            input=u.input_tokens,
            output=u.output_tokens,
            actual_model=result.model,
        )
        write(path, rows)
        dest.write_text(result.model_dump_json())
        return result

    client.messages.create = measured
    return rows


async def script(case, assisted):
    brief = case["brief"]
    if assisted:
        scene = await writer._generate_one_scene(
            {"summary": case["title"]},
            0,
            1,
            brief,
            "",
            case["title"],
            "4 minutos",
            FORMAT,
            "",
            "",
            is_final=True,
            draft_model=DRAFT,
            simulate_action=True,
            single_take=True,
        )
        if scene.get("error") or not scene.get("_rehearsal"):
            raise RuntimeError("Falta guion o ensayo")
    else:
        raw = await ai_provider.chat_completion(
            messages=[
                dict(role="system", content=FORMAT),
                dict(role="user", content=brief),
            ],
            max_tokens=8000,
            effort="medium",
            thinking=False,
            cache_system=False,
            anthropic_model=DRAFT,
        )
        scene = writer._parse_native_scene(raw, case["title"], 0)
    return render_document(clean_generated_headings([scene])).strip()


async def pair(case, flip, folder, catalog, index, ledger):
    cid = case["id"]
    moment = "frame" in case
    labels = ["Sin ficha", "Con ficha"] if moment else ["Directo", "Writer"]
    frame = {
        "genero": case["genre"],
        "formato": "Fragmento" if moment else "Corto de 4 minutos",
    }
    card = None
    if moment:
        src = case["frame"]
        frame.update(antes=src["antes"], despues=src["despues"])
        card = rehearsal.book_tool(case["brief"], src["problema"], catalog, index)
        if not card:
            raise ValueError("Falta ficha")
        arm.set((cid + "/shared", 0.45))
        page = "\n\n".join(
            filter(None, [src[k] for k in ("antes", "fragmento", "despues")])
        )
        plan = await rehearsal.simulate({}, page=page, model=DRAFT)
        context = dict(**src, encargo=case["brief"], ensayo=plan.playable())

    drafts = []
    for which in (flip, 1 - flip):
        arm.set((f"{cid}/{which}", 0.3 if moment else 0.75))
        if moment:
            result = await rehearsal.fragments(
                context, card=card if which else None, model=DRAFT, count=1
            )
            drafts.append(result[0]["texto"])
        else:
            drafts.append(await script(case, which))
    if not all(drafts):
        raise ValueError("Texto vacío")
    public = {k: case[k] for k in ("title", "id", "genre", "group")}
    public.update(
        texts=drafts, **{k: frame[k] for k in ("antes", "despues") if k in frame}
    )
    arm.set((cid + "/judge", 0.45))
    vote = await blind_pairs.compare(drafts, frame, model=READER)

    def costs(suffix):
        items = [r for r in ledger if r["arm"] == cid + "/" + str(suffix)]
        return dict(
            usd=round(sum(r["micros"] for r in items) / 1e6, 5), calls=len(items)
        )

    secret = dict(
        methods=[labels[flip], labels[1 - flip]],
        card=card,
        **vote,
        costs=[costs(flip), costs(1 - flip)],
        shared=costs("shared"),
        judge=costs("judge"),
        human_edits=0,
        model=DRAFT,
        reader=READER,
    )
    write(folder / (cid + ".json"), dict(public=public, secret=secret))
    print(cid, "ok", flush=True)


async def main(args):
    import fcntl
    import re

    folder = args.output
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = (folder / ".lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    cases, catalog, index = map(read, [args.cases, args.catalog, args.index])
    if (
        not cases
        or not all(re.fullmatch("[a-z][0-9]{1,4}", x["id"]) for x in cases)
        or len({x["id"] for x in cases}) != len(cases)
    ):
        raise ValueError("Identificadores inválidos o repetidos.")
    identity = digest([cases, catalog, index, DRAFT, READER, FORMAT])
    spec = folder / "manifest.json"
    if not spec.exists():
        write(spec, dict(signature=identity, flips=orders(cases)))
    manifest = read(spec)
    if manifest["signature"] != identity:
        raise ValueError("El directorio corresponde a otro ensayo.")
    ledger = meter(folder, args.cap)
    pool = asyncio.Semaphore(4)

    async def run(case):
        cid = case["id"]
        if (folder / (cid + ".json")).exists():
            return True
        async with pool:
            try:
                await pair(case, manifest["flips"][cid], folder, catalog, index, ledger)
                return True
            except Exception as exc:
                print(
                    cid,
                    "falló",
                    type(exc).__name__,
                    getattr(exc, "status_code", ""),
                    flush=True,
                )
                return False

    done = await asyncio.gather(*(run(case) for case in cases))
    print(
        sum(done),
        "pares completos.",
        len(ledger),
        "llamadas.",
        sum(r["micros"] for r in ledger) / 1e6,
        "USD medidos o reservados.",
    )
    if not all(done):
        raise SystemExit(1)
    write(
        folder / "pairs.json", [read(folder / (case["id"] + ".json")) for case in cases]
    )


if __name__ == "__main__":
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser()
    for field in ("cases", "catalog", "index", "output"):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--cap", required=True, type=float)
    asyncio.run(main(parser.parse_args()))
