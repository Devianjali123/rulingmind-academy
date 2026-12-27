"""Saving a submission, with the database as the final authority on duplicates.

How two requests with the same form token are kept to ONE row:

* Every row stores ``form_token_hash`` (plain SHA-256 of the signed token)
  under a UNIQUE index. The insert runs in its own transaction.
* MySQL (InnoDB) makes a second insert of the same hash wait until the first
  transaction ends. If the first is committed, the second fails with a
  duplicate-key error; if the first is rolled back, the second succeeds.
  Exactly one row exists either way, whatever the cache, the number of server
  processes or restarts.
* After a duplicate-key error the row is looked up by its token hash, as a
  new statement outside the failed transaction (the project does not wrap
  requests in one transaction, and Django uses READ COMMITTED on MySQL), so
  the committed first row is found and its reference is returned.
* A duplicate-key error on ``reference`` (two random references alike) is a
  different case: it is recognised because no row has the token hash, and a
  new reference is tried.
* A deadlock or lock-wait timeout ends the transaction without saving; the
  insert is tried again a limited number of times.

Nothing from the submission or the database error is logged here.
"""

from __future__ import annotations

import hashlib

from django.db import IntegrityError, OperationalError, transaction

from .models import REFERENCE_PREFIX, Submission, new_reference

REFERENCE_ATTEMPTS = 5
LOCK_RETRIES = 3
_LOCK_ERRORS = {1205, 1213}  # MySQL: lock wait timeout, deadlock


class DuplicateSubmission(Exception):
    """This form token was already used; ``reference`` is the saved copy's."""

    def __init__(self, reference: str):
        super().__init__("duplicate submission")
        self.reference = reference


def token_hash(token: str) -> str:
    """Plain SHA-256 (64 lowercase hex characters) of the complete signed token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _earlier_reference(digest: str) -> str | None:
    return (
        Submission.objects.filter(form_token_hash=digest)
        .values_list("reference", flat=True)
        .first()
    )


def save_submission(submission: Submission, token: str) -> Submission:
    """Insert ``submission`` once per form token.

    Returns the saved row, or raises ``DuplicateSubmission`` with the
    reference of the row already saved for this token. Any other database
    problem is raised unchanged: nothing was saved.
    """
    submission.form_token_hash = token_hash(token)
    prefix = REFERENCE_PREFIX[submission.form]
    attempts = lock_retries = 0
    while True:
        submission.reference = new_reference(prefix)
        try:
            with transaction.atomic():
                submission.save(force_insert=True)
            return submission
        except IntegrityError:
            submission.pk = None
            earlier = _earlier_reference(submission.form_token_hash)
            if earlier is not None:
                raise DuplicateSubmission(earlier) from None
            attempts += 1
            if attempts < REFERENCE_ATTEMPTS and (
                Submission.objects.filter(reference=submission.reference).exists()
            ):
                continue  # only the random reference clashed
            raise
        except OperationalError as error:
            submission.pk = None
            code = error.args[0] if error.args else None
            if code in _LOCK_ERRORS and lock_retries < LOCK_RETRIES:
                lock_retries += 1
                continue
            raise
