"""Veritabanı bağlantı havuzu. Repository'ler bunu kullanır; router'lar SQL bilmez."""
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def make_pool(dsn: str) -> ConnectionPool:
    return ConnectionPool(dsn, min_size=1, max_size=5, open=False,
                          kwargs={"autocommit": True, "row_factory": dict_row})


def plain(rows):
    """NUMERIC kolonlar psycopg'den Decimal gelir; JSON'da metne dönüşmesin diye float yap."""
    from decimal import Decimal

    def conv(v):
        return float(v) if isinstance(v, Decimal) else v
    if isinstance(rows, dict):
        return {k: conv(v) for k, v in rows.items()}
    return [{k: conv(v) for k, v in r.items()} for r in rows]
