"""Whether the database has everything that the academic records need.

The console can run on a database where the latest migration is not applied
yet. Records can then be read, but not changed."""

from __future__ import annotations

from django.db import connection
from django.db.migrations.recorder import MigrationRecorder

from . import models as m

LATEST = ("academics", "0003_class_setup")
#: Tables and columns that this migration adds.
NEW_TABLES = (m.ClassBoard, m.ClassSubject, m.CourseOffering)
NEW_COLUMNS = {m.Batch: ("timetable",)}

_ready = False


def ready() -> bool:
    """Remembered once it is true."""
    global _ready
    if not _ready:
        _ready = LATEST in MigrationRecorder(connection).applied_migrations()
    return _ready


def rows(model):
    """Every record of a kind, without what the database does not have yet."""
    if ready():
        return model.objects.all()
    if model in NEW_TABLES:
        return model.objects.none()
    return model.objects.defer(*NEW_COLUMNS.get(model, ()))
