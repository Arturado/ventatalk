"""
Normaliza la URL de PostgreSQL para SQLAlchemy async (asyncpg).

Proveedores como Neon entregan URLs del tipo
  postgresql://user:pass@host/db?sslmode=require&channel_binding=require
asyncpg no acepta `sslmode` ni `channel_binding` como parámetros de query,
así que se quitan y el SSL se pasa vía connect_args.
"""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_UNSUPPORTED = {"sslmode", "channel_binding"}


def async_db_url(raw: str) -> tuple[str, dict]:
    """Devuelve (url_asyncpg, connect_args)."""
    parts = urlsplit(raw)
    scheme = parts.scheme
    if scheme in ("postgres", "postgresql"):
        scheme = "postgresql+asyncpg"

    query = dict(parse_qsl(parts.query))
    sslmode = query.get("sslmode")
    for key in _UNSUPPORTED:
        query.pop(key, None)

    connect_args: dict = {}
    if sslmode in ("require", "verify-ca", "verify-full") or parts.hostname and parts.hostname.endswith(".neon.tech"):
        connect_args["ssl"] = "require"
    # Compatible con poolers en modo transacción (PgBouncer / Neon -pooler)
    connect_args["statement_cache_size"] = 0

    url = urlunsplit((scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
    return url, connect_args
