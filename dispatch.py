"""Fixed browser routes. Only plain JSON data crosses the worker boundary."""

import json
from urllib.parse import parse_qs
import engine
from imports import ImportFile, preview
from errors import InputError


def invoke(path, body):
    route, _, query = path.partition("?")
    data = json.loads(body or "null")
    try:
        if route == "compare":
            result = engine.compare(engine.Purchase(**data))
        elif route == "cards":
            result = engine.cards
        elif route == "reviews":
            result = json.load(open("reviews.json"))
        elif route == "validate-wallet":
            wallet = engine.Saved(**data)
            wallet.candidates()
            result = data
        elif route == "import":
            result = preview(ImportFile(**data))
        elif route == "simulate":
            result = engine.simulate(
                [engine.Purchase(**p) for p in data], parse_qs(query).get("included")
            )
        elif route == "optimize":
            result = engine.plan(engine.Plan(**data))
        elif route == "insights":
            result = engine.insights(engine.Plan(**data))
        elif route == "travel":
            result = engine.travel(engine.Trip(**data)) if data else engine.partners()
        elif route == "reconcile":
            result = engine.reconcile(engine.Statement(**data))
        else:
            raise ValueError("Unknown action")
        return json.dumps([200, result], default=float)
    except InputError as exc:
        return json.dumps([exc.status_code, dict(detail=exc.detail)])
    except ValueError as exc:
        return json.dumps([422, dict(detail=str(exc).splitlines()[0])])
