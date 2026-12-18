from unittest.mock import patch
import asyncio
from types import SimpleNamespace
import pytest

from scripts import blind_reader, blind_rehearsal as trial


def test_blind_export_and_fingerprints():
    vote = dict(descubrimiento="A", decision="B", cierre="ninguna", filmar="empate")
    pairs = [
        dict(
            public=dict(
                id="c1", title="Encuentro", group="Cortos", texts=["Hola", "</script>"]
            ),
            secret=dict(
                methods=["privado", "segundo"],
                votes=[vote, vote],
                changed=[],
                costs=[1, 2],
            ),
        )
    ]
    html = blind_reader.build(pairs)
    assert "privado" not in html and "__TRIAL_DATA__" not in html
    assert html.count("</script>") == 2
    data = blind_reader.compose(pairs)
    ballot = dict(
        locked=True,
        round=data["round"],
        hashes={"c1": data["cases"][0]["hashes"]},
        votes={"c1": vote},
    )
    entry = blind_reader.tally(pairs, ballot)[0]
    assert blind_reader.tally(blind_reader.unpack(html), ballot) == [entry]
    with pytest.raises(ValueError):
        blind_reader.unpack(html.replace("Encuentro", "Otro"))
    assert entry["human"] == dict(vote, descubrimiento="privado", decision="segundo")
    with pytest.raises(ValueError):
        blind_reader.tally(pairs, dict(ballot, locked=False))
    pairs[0]["public"]["texts"].reverse()
    with pytest.raises(ValueError):
        blind_reader.tally(pairs, ballot)


def test_order_is_balanced_within_each_group():
    cases = [dict(id=str(i), group=i < 5) for i in range(7)]
    for _ in range(20):
        order = trial.orders(cases)
        assert sum(order[str(i)] for i in range(5)) in [2, 3]
        assert order["5"] + order["6"] == 1


def test_budget_is_reserved_before_sending(tmp_path, monkeypatch):
    monkeypatch.setattr(trial.settings, "AI_PROVIDER", "anthropic")
    client = SimpleNamespace(messages=SimpleNamespace(create=None))
    with patch.object(trial.ai_provider, "_get_anthropic_client", return_value=client):
        ledger = trial.meter(tmp_path, 0.01)
        trial.arm.set(("c1/0", 0.75))
        with pytest.raises(trial.usage_budget.BudgetExceeded):
            asyncio.run(client.messages.create(model=trial.DRAFT, max_tokens=8000))
        assert not ledger
        with pytest.raises(ValueError):
            trial.meter(tmp_path, 10)
