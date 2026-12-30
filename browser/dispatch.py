"""Fixed browser routes. Only plain JSON data crosses the worker boundary."""

import json
from urllib.parse import parse_qs
import app
from imports import ImportFile, preview
from fastapi.encoders import jsonable_encoder


def invoke(path, body):
    route, _, query = path.partition("?")
    data = json.loads(body or "null")
    try:
        if route == "compare":
            result = app.compare(app.Purchase(**data))
        elif route == "cards":
            result = app.cards
        elif route == "reviews":
            result = json.load(open("reviews.json"))
        elif route == "validate-wallet":
            wallet = app.Saved(**data)
            wallet.candidates()
            result = data
        elif route == "import":
            result = preview(ImportFile(**data))
        elif route == "simulate":
            result = app.simulate(
                [app.Purchase(**p) for p in data], parse_qs(query).get("included")
            )
        elif route == "optimize":
            result = app.plan(app.Plan(**data))
        elif route == "insights":
            result = app.insights(app.Plan(**data))
        elif route == "travel":
            result = app.travel(app.Trip(**data)) if data else app.partners()
        elif route == "reconcile":
            result = json.loads(app.reconcile(app.Statement(**data)).body)
        else:
            raise ValueError("Unknown action")
        return json.dumps([200, jsonable_encoder(result)])
    except app.HTTPException as exc:
        return json.dumps([exc.status_code, dict(detail=exc.detail)])
    except ValueError as exc:
        return json.dumps([422, dict(detail=str(exc).splitlines()[0])])
