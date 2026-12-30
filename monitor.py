"""Read public issuer pages only. A change never edits a financial rule."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
import difflib, json, re
import httpx

state = Path(".local/review.json")


class Visible(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "svg"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ("style", "script", "svg"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def signals(html):
    parser = Visible()
    parser.feed(html)
    body = " ".join(" ".join(parser.parts).lower().split())
    return sorted(
        set(
            re.findall(
                r"(?:\$[\d,]+|\d[\d,]*(?:\.\d+)?\s*(?:%|x\b|points?|avios|miles?|days?|months?)|no annual fee|no foreign transaction fees?)",
                body,
            )
        )
    )


def read():
    return json.loads(state.read_text()) if state.exists() else {}


def check(url, prior):
    try:
        r = httpx.get(url, follow_redirects=True, timeout=12)
        r.raise_for_status()
        current = signals(r.text)
        if len(current) < 3:
            raise ValueError("Insufficient readable terms")
        base = prior.get("baseline", current)
        return dict(
            baseline=base,
            latest=current,
            added=sorted(set(current) - set(base)),
            removed=sorted(set(base) - set(current)),
            status=(
                "Changed"
                if base != current
                else ("Stable" if prior.get("baseline") else "Baseline")
            ),
        )
    except (httpx.HTTPError, ValueError) as e:
        return {**prior, "status": "Unavailable", "error": str(e)[:150]}


def scan():
    state.parent.mkdir(mode=0o700, exist_ok=True)
    old = read()
    urls = sorted(
        {c["source"] for c in json.loads(Path("cards.json").read_text())}
        | set(json.loads(Path("travel.json").read_text())["sources"])
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        data = dict(zip(urls, pool.map(lambda u: check(u, old.get(u, {})), urls)))
    for item in data.values():
        item["checked"] = datetime.now(timezone.utc).isoformat()
    tmp = state.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(state)
    return {k: v["status"] for k, v in data.items()}


if __name__ == "__main__":
    print(scan())
