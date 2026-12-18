"""Build a self-contained ballot. Its sealed key protects against accidental spoilers, not inspection."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

from app.services.blind_pairs import Vote, AXES


def checksum(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def compose(pairs):
    public = [
        dict(row["public"], hashes=[checksum(t) for t in row["public"]["texts"]])
        for row in pairs
    ]
    if not public or len({item["id"] for item in public}) != len(public):
        raise ValueError("Pares ausentes o repetidos.")
    return dict(round=checksum(public), cases=public)


def build(pairs):
    data = compose(pairs)
    data["key"] = base64.b64encode(
        json.dumps([p["secret"] for p in pairs]).encode()
    ).decode()
    template = Path(__file__).with_suffix(".html").read_text()
    return template.replace(
        "__TRIAL_DATA__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    )


def unpack(html):
    """Read an offline copy for a later tally, without executing any HTML."""
    raw = html.split('<script type="application/json" id="trial">', 1)[1].split(
        "</script>", 1
    )[0]
    data = json.loads(raw)
    keys = json.loads(base64.b64decode(data["key"], validate=True))
    pairs = [
        dict(public=entry, secret=key)
        for entry, key in zip(data["cases"], keys, strict=True)
    ]
    if data["round"] != compose(pairs)["round"]:
        raise ValueError("Cambió el contenido de la lectura.")
    return pairs


def tally(pairs, ballot):
    """Verify round, text fingerprints and choices before matching methods."""
    data = compose(pairs)
    if ballot["round"] != data["round"] or not ballot.get("locked"):
        raise ValueError("Boleta de otra ronda o sin confirmar.")
    result = []
    for case, pair in zip(data["cases"], pairs):
        cid = case["id"]
        if ballot["hashes"][cid] != case["hashes"]:
            raise ValueError("Versiones distintas.")
        human = ballot["votes"][cid]
        choices = {k: human[k] for k in AXES}
        Vote(**choices, motivo="lector humano")
        key = pair["secret"]
        replacements = dict(zip("AB", key["methods"]))

        def decode(v):
            return {k: replacements.get(v[k], v[k]) for k in AXES}

        result.append(
            dict(
                id=cid,
                group=case["group"],
                title=case["title"],
                human=decode(choices),
                reads=[decode(v) for v in key["votes"]],
                changed=key["changed"],
                note=human.get("note", ""),
                costs=dict(zip(key["methods"], key["costs"])),
            )
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pairs", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=Path)
    group.add_argument("--tally", type=Path)
    args = parser.parse_args()
    pairs = (
        unpack(args.pairs.read_text())
        if args.pairs.suffix.lower() == ".html"
        else json.loads(args.pairs.read_text())
    )
    if args.out:
        args.out.write_text(build(pairs))
    else:
        print(
            json.dumps(
                tally(pairs, json.loads(args.tally.read_text())),
                ensure_ascii=False,
                indent=2,
            )
        )
