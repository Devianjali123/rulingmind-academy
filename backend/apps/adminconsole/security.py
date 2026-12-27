"""Security helpers for the Admin Console.

Keyed hashes use Django's ``salted_hmac`` with the server's SECRET_KEY and a
purpose-specific salt, so a hash from one purpose is useless for another.
Verification also tries ``SECRET_KEY_FALLBACKS`` so rotating the key does not
instantly invalidate recovery codes or lockout counters.

Client IP addresses are used ONLY to build a short-lived rate-limit key in the
cache. They are never stored in the database, never written to logs and never
included (raw or hashed) in audit events.
"""

from __future__ import annotations

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.accounts.models import LoginLockout, RecoveryCode, normalise_email
from apps.core import net

_SALT_EMAIL = "apps.adminconsole.lockout-email"
_SALT_RECOVERY = "apps.adminconsole.recovery-code"
_SALT_IP = "apps.adminconsole.ip-throttle"

# Unambiguous characters only (no 0/O, 1/l/I).
_TEMP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
_RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def admin_settings() -> dict:
    return settings.ADMIN_SECURITY


def _keyed(salt: str, value: str, secret: str | None = None) -> str:
    return salted_hmac(salt, value, secret=secret, algorithm="sha256").hexdigest()


def _keyed_candidates(salt: str, value: str) -> list[str]:
    secrets_to_try = [None, *getattr(settings, "SECRET_KEY_FALLBACKS", [])]
    return [_keyed(salt, value, secret) for secret in secrets_to_try]


# ---------------------------------------------------------------------------
# Client IP (rate limiting only): one shared implementation in apps.core.net
# ---------------------------------------------------------------------------
def ip_rate_key(request) -> str:
    """Keyed hash of the client's rate-limit identity, used only as a cache key."""
    return net.rate_key(request, salt=_SALT_IP)


# ---------------------------------------------------------------------------
# Temporary passwords and recovery codes
# ---------------------------------------------------------------------------
def generate_temporary_password() -> str:
    """20 random characters in 4 groups (about 116 bits)."""
    groups = ["".join(secrets.choice(_TEMP_ALPHABET) for _ in range(5)) for _ in range(4)]
    return "-".join(groups)


def _normalise_recovery_code(code: str) -> str:
    return "".join(ch for ch in (code or "").lower() if ch.isalnum())


def generate_recovery_codes(user) -> list[str]:
    """Replace the user's recovery codes; return the new codes (shown once)."""
    count = admin_settings()["RECOVERY_CODE_COUNT"]
    codes = []
    with transaction.atomic():
        RecoveryCode.objects.filter(user=user).delete()
        for _ in range(count):
            raw = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(12))
            codes.append(f"{raw[:4]}-{raw[4:8]}-{raw[8:]}")
            RecoveryCode.objects.create(user=user, code_hash=_keyed(_SALT_RECOVERY, raw))
    return codes


def use_recovery_code(user, code: str) -> bool:
    """Consume one unused recovery code. True if it was valid."""
    normalised = _normalise_recovery_code(code)
    if len(normalised) != 12:
        return False
    with transaction.atomic():
        match = (
            RecoveryCode.objects.select_for_update()
            .filter(
                user=user,
                used_at__isnull=True,
                code_hash__in=_keyed_candidates(_SALT_RECOVERY, normalised),
            )
            .first()
        )
        if match is None:
            return False
        match.used_at = timezone.now()
        match.save(update_fields=["used_at"])
    return True


def recovery_codes_remaining(user) -> int:
    return RecoveryCode.objects.filter(user=user, used_at__isnull=True).count()


# ---------------------------------------------------------------------------
# Sign-in lockout (per hashed email address, stored in the database so it
# works across several server instances)
# ---------------------------------------------------------------------------
def _email_hashes(email: str) -> list[str]:
    return _keyed_candidates(_SALT_EMAIL, normalise_email(email))


def lockout_active(email: str) -> bool:
    now = timezone.now()
    return LoginLockout.objects.filter(
        email_hash__in=_email_hashes(email), locked_until__gt=now
    ).exists()


def register_failure(email: str) -> bool:
    """Count a failed sign-in. Returns True if this failure locks the address."""
    config = admin_settings()
    now = timezone.now()
    window = timedelta(seconds=config["LOCKOUT_SECONDS"])
    with transaction.atomic():
        entry, _ = LoginLockout.objects.select_for_update().get_or_create(
            email_hash=_keyed(_SALT_EMAIL, normalise_email(email))
        )
        expired_lock = entry.locked_until is not None and entry.locked_until <= now
        stale = entry.last_failure_at is None or now - entry.last_failure_at > window
        if expired_lock or stale:
            entry.failure_count = 0
            entry.locked_until = None
        entry.failure_count += 1
        entry.last_failure_at = now
        locked = entry.failure_count >= config["LOCKOUT_THRESHOLD"]
        if locked:
            entry.locked_until = now + window
        entry.save()
    return locked


def clear_failures(email: str) -> bool:
    deleted, _ = LoginLockout.objects.filter(email_hash__in=_email_hashes(email)).delete()
    return deleted > 0
