"""Where a Django request's wall time goes.

An in-memory SQLite database driven through the test client, so the numbers
exclude the network and the WSGI server. What matters is the ratio between the
phases — middleware chain, ORM, template — not the absolute microseconds.

Run:
    experiments/.venv/bin/python experiments/djangoreq/requesttime.py
"""

import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402
from django.test.client import Client  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from bench.models import Article, Author  # noqa: E402

ROUNDS = 300

ROUTES = (
    ("empty view", "/empty/"),
    ("N+1 list", "/naive/"),
    ("N+1, no template", "/naive-str/"),
    ("select_related list", "/joined/"),
)


def build_database(rows: int = 50) -> None:
    with connection.schema_editor() as editor:
        editor.create_model(Author)
        editor.create_model(Article)
    authors = Author.objects.bulk_create(Author(name=f"author {i}") for i in range(rows))
    Article.objects.bulk_create(
        Article(title=f"article {i}", author=authors[i]) for i in range(rows)
    )


def time_path(client: Client, path: str) -> float:
    """Median milliseconds for one GET."""
    samples = []
    for _ in range(ROUNDS):
        start = time.perf_counter()
        response = client.get(path)
        samples.append((time.perf_counter() - start) * 1000)
        assert response.status_code == 200, response.status_code
    return statistics.median(samples)


def count_queries(client: Client, path: str) -> int:
    with CaptureQueriesContext(connection) as captured:
        client.get(path)
    return len(captured)


def main() -> None:
    print(f"python {sys.version.split()[0]}, django {django.get_version()}, sqlite in memory")
    print(f"median of {ROUNDS} requests, 50 rows per page\n")

    build_database()
    client = Client()

    print(f"{'route':<24}{'queries':>9}{'median':>11}")
    for label, path in ROUTES:
        print(f"{label:<24}{count_queries(client, path):>9}{time_path(client, path):>9.2f}ms")

    print(f"\nsame {len(ROUTES)} routes with MIDDLEWARE = []")
    settings.MIDDLEWARE = []
    bare = Client()
    # Prove the chain is really gone rather than trusting the setting.
    assert "X-Frame-Options" in client.get("/empty/").headers
    assert "X-Frame-Options" not in bare.get("/empty/").headers
    for label, path in ROUTES:
        print(f"{label:<24}{'':>9}{time_path(bare, path):>9.2f}ms")


if __name__ == "__main__":
    main()
