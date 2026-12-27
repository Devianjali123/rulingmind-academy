"""Child program for test_concurrency.py (a separate operating-system process).

Not a test file (no ``test_`` prefix). Started by the test only, with:

    python -m apps.enquiries.tests.concurrency_child <test-db> <token> <dir> <id> <hold>

It sends ONE General Contact submission through the real view, as a separate
server process would: its own Python, its own database connection and its
own (empty) local-memory cache. Before writing anything it proves it is
connected to the protected TEST database and stops otherwise.

Synchronisation: it writes ``ready-<id>`` once connected, waits for ``go``,
then posts. ``hold`` > 0 keeps its insert open (uncommitted) that many
seconds, so the other processes' inserts must genuinely overlap it.
The result (status code and JSON body only) is written to ``result-<id>.json``.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

SAFE_PREFIX = "test_rulingmind_academy_"


def main() -> int:
    test_db, token, folder, ident, hold = sys.argv[1:6]
    folder_path = Path(folder)
    if not test_db.startswith(SAFE_PREFIX):
        return 3  # never connect anywhere but a protected test database

    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
    import django

    django.setup()

    from django.db import connections

    default = connections["default"]
    if default.connection is not None:
        return 4
    default.settings_dict["NAME"] = test_db
    with default.cursor() as cursor:
        cursor.execute("SELECT DATABASE()")
        active = cursor.fetchone()[0]
    if active != test_db or not active.startswith(SAFE_PREFIX):
        return 5

    from django.test import override_settings
    from django.test.utils import setup_test_environment
    from rest_framework.test import APIClient

    from apps.enquiries.models import Submission

    setup_test_environment()
    seconds = float(hold)
    if seconds > 0:
        original = Submission.save

        def held_save(self, *args, **kwargs):
            original(self, *args, **kwargs)
            time.sleep(seconds)  # the row is inserted but not committed yet

        Submission.save = held_save

    from django.conf import settings

    forms = {**settings.ACADEMY_FORMS, "ENABLED": True, "MIN_FILL_SECONDS": 0}
    forms["RATES"] = {"burst": "1000/min", "sustained": "1000/hour"}
    origin = "http://localhost:3000"
    payload = {
        "name": "Test Person",
        "role": "parent_guardian",
        "email": "person.test@example.com",
        "mobile": "",
        "category": "general",
        "message": "Synthetic concurrency check.",
        "privacy_acknowledged": True,
        "website": "",
        "form_token": token,
    }
    (folder_path / f"ready-{ident}").write_text("ready", encoding="utf-8")
    deadline = time.monotonic() + 60
    while not (folder_path / "go").exists():
        if time.monotonic() > deadline:
            return 6
        time.sleep(0.005)

    with override_settings(ACADEMY_FORMS=forms, CSRF_TRUSTED_ORIGINS=[origin]):
        response = APIClient().post(
            "/api/forms/contact/",
            payload,
            format="json",
            HTTP_ORIGIN=origin,
            HTTP_X_ACADEMY_FORM="1",
        )
    result = {"status_code": response.status_code, "body": response.json()}
    (folder_path / f"result-{ident}.json").write_text(json.dumps(result), encoding="utf-8")
    connections.close_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
