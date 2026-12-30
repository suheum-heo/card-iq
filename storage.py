from redis.retry import Retry
from redis.backoff import NoBackoff
from pathlib import Path
import hashlib, json
import psycopg, redis
from fastapi import HTTPException
from psycopg.types.json import Jsonb

root = Path(__file__).resolve().parent / ".local"
cache = redis.Redis(
    unix_socket_path=str(root / "redis.sock"),
    socket_timeout=1,
    retry=Retry(NoBackoff(), 0),
)


def database():
    try:
        db = psycopg.connect(host=str(root), dbname="postgres", connect_timeout=2)
        db.execute(
            "CREATE TABLE IF NOT EXISTS wallets (name text PRIMARY KEY, version integer NOT NULL, data jsonb NOT NULL)"
        )
        return db
    except psycopg.Error:
        raise HTTPException(503, "Start PostgreSQL with sh services.sh")


def wallets():
    with database() as db:
        return [
            dict(name=n, version=v, **data)
            for n, v, data in db.execute(
                "SELECT name,version,data FROM wallets ORDER BY name"
            )
        ]


def save_wallet(name, version, data):
    with database() as db:
        if version:
            row = db.execute(
                "UPDATE wallets SET data=%s,version=version+1 WHERE name=%s AND version=%s RETURNING version",
                (Jsonb(data), name, version),
            ).fetchone()
        else:
            row = db.execute(
                "INSERT INTO wallets VALUES (%s,1,%s) ON CONFLICT DO NOTHING RETURNING version",
                (name, Jsonb(data)),
            ).fetchone()
        if not row:
            raise HTTPException(
                409, "Name already used or wallet changed. Reload or choose a new name."
            )
        return dict(name=name, version=row[0], **data)


def cached(payload, compute):
    key = "cardiq:" + hashlib.sha256(payload.encode()).hexdigest()
    try:
        hit = cache.get(key)
        if hit:
            return json.loads(hit)
    except redis.RedisError:
        return compute()
    result = compute()
    if result["optimal"]:
        try:
            cache.setex(key, 600, json.dumps(result))
        except redis.RedisError:
            pass
    return result
