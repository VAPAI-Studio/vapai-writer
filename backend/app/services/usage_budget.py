"""Optional shared budget for Writer text models and embeddings.

Prices are deployment settings, USD per million tokens. Reservations include a
pessimistic byte estimate plus framing and full output. Missing usage, including
streams and ambiguous errors, holds the reservation pending reconciliation.
"""

import json
import math
import uuid
from contextlib import contextmanager

from sqlalchemy import text
from ..config import settings


class BudgetExceeded(RuntimeError):
    pass


def estimate(model, payload, maximum):
    rates = settings.WRITER_PRICES.get(model)
    if not rates or len(rates) != 2 or rates[0] <= 0 or (maximum and rates[1] <= 0):
        raise BudgetExceeded(f"Falta configurar tarifas para {model}")
    size = len(json.dumps(payload, ensure_ascii=False, default=str).encode()) + 1024
    return math.ceil(size * rates[0] + maximum * rates[1])


@contextmanager
def reserve(model, payload, maximum):
    limit = settings.WRITER_LIMIT_USD
    if limit is None:
        yield lambda response: None
        return
    from ..db import engine

    cap = math.floor(limit * 1_000_000)
    amount = estimate(model, payload, maximum)
    scope = settings.WRITER_BUDGET_PERIOD
    rid = str(uuid.uuid4())
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO writer_budget(period,spent) VALUES(:p,0) ON CONFLICT(period) DO NOTHING"),
            {"p": scope},
        )
        held = conn.execute(
            text("UPDATE writer_budget SET spent=spent+:a WHERE period=:p AND spent+:a<=:cap"),
            {"p": scope, "a": amount, "cap": cap},
        )
        if held.rowcount != 1:
            raise BudgetExceeded("Se alcanzó el presupuesto configurado para Writer.")
        conn.execute(
            text(
                "INSERT INTO writer_usage(id,period,model,micros,state) VALUES(:id,:p,:m,:a,'reserved')"
            ),
            {"id": rid, "p": scope, "m": model, "a": amount},
        )
    actual = None

    def record(response):
        nonlocal actual
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        count = getattr(usage, "input_tokens", None)
        if count is None:
            count = getattr(usage, "prompt_tokens", None)
        out = getattr(usage, "output_tokens", None)
        if out is None:
            out = getattr(usage, "completion_tokens", 0 if maximum == 0 else None)
        if type(count) is int and type(out) is int:
            for field in ("cache_creation_input_tokens", "cache_read_input_tokens"):
                count += getattr(usage, field, 0) or 0
            price = settings.WRITER_PRICES[model]
            actual = math.ceil(count * price[0] + out * price[1])

    state = "unconfirmed"
    try:
        yield record
        if actual is not None:
            state = "metered"
    except BaseException:
        state = "failed"
        raise
    finally:
        cost = actual if actual is not None else amount
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE writer_budget SET spent=spent+:delta WHERE period=:p"),
                {"p": scope, "delta": cost - amount},
            )
            conn.execute(
                text("UPDATE writer_usage SET micros=:c,state=:s WHERE id=:id"),
                {"id": rid, "c": cost, "s": state},
            )
