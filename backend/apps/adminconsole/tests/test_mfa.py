"""MFA: set-up, verification, replay protection, attempt limits, recovery codes."""

from __future__ import annotations

import pytest
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.models import RecoveryCode
from apps.audit import actions
from apps.audit.models import AuditEvent

from .helpers import (
    AUDIT_URL,
    CONFIRM_URL,
    DASHBOARD_URL,
    MFA_DISABLE_URL,
    PASSWORD,
    RECOVERY_URL,
    SETUP_URL,
    USERS_URL,
    VERIFY_URL,
    AdminClient,
    admin_settings,
    device_of,
    make_admin,
    signed_in,
    totp_code,
)

pytestmark = pytest.mark.django_db


def _enrol(client: AdminClient, user) -> dict:
    setup = client.post(SETUP_URL)
    assert setup.status_code == 200, setup.content
    device = TOTPDevice.objects.get(user=user, confirmed=False)
    response = client.post(CONFIRM_URL, {"code": totp_code(device)})
    assert response.status_code == 200, response.content
    return response.json()


def test_first_sign_in_enrolment_flow():
    user = make_admin("super_admin", mfa=False)
    client = AdminClient()
    assert client.login(user.email).json()["state"] == "mfa_setup_required"

    setup = client.post(SETUP_URL).json()
    assert setup["qrSvgDataUri"].startswith("data:image/svg+xml")
    assert setup["otpauthUri"].startswith("otpauth://totp/RULINGMIND%20Academy")
    assert len(setup["secret"]) >= 32

    wrong = client.post(CONFIRM_URL, {"code": "000000"})
    assert wrong.status_code == 400 and wrong.json()["attemptsLeft"] == 4

    device = TOTPDevice.objects.get(user=user, confirmed=False)
    # After a wrong code the device enforces a short delay (1 s, 2 s, 4 s ...).
    TOTPDevice.objects.filter(pk=device.pk).update(throttling_failure_count=0)
    body = client.post(CONFIRM_URL, {"code": totp_code(device)}).json()
    assert body["state"] == "authenticated"
    assert len(body["recoveryCodes"]) == 10
    assert body["user"]["mfaEnabled"] is True
    assert client.get(DASHBOARD_URL).status_code == 200
    assert AuditEvent.objects.filter(action=actions.MFA_ENROLLED, actor=user).exists()


def test_recovery_codes_are_stored_hashed_only():
    user = make_admin("publisher", mfa=False)
    client = AdminClient()
    client.login(user.email)
    codes = _enrol(client, user)["recoveryCodes"]
    stored = list(RecoveryCode.objects.filter(user=user).values_list("code_hash", flat=True))
    assert len(stored) == 10 and len(set(codes)) == 10
    for code in codes:
        plain = code.replace("-", "")
        assert all(plain not in value and code not in value for value in stored)


def test_pending_sign_in_cannot_reach_anything():
    user = make_admin("super_admin")
    client = AdminClient()
    assert client.login(user.email).json()["state"] == "mfa_required"
    for url in (DASHBOARD_URL, AUDIT_URL, USERS_URL):
        assert client.get(url).status_code == 401
    assert client.post(SETUP_URL).status_code == 409  # already enrolled: no second device


def test_valid_code_signs_in_and_reused_code_is_rejected():
    user = make_admin("super_admin")
    first = AdminClient()
    first.login(user.email)
    code = totp_code(device_of(user))
    assert first.post(VERIFY_URL, {"code": code, "method": "totp"}).status_code == 200

    second = AdminClient()
    second.login(user.email)
    replay = second.post(VERIFY_URL, {"code": code, "method": "totp"})
    assert replay.status_code == 400 and replay.json()["code"] == "invalid_code"


def test_five_wrong_codes_end_the_sign_in():
    user = make_admin("enquiry_manager")
    client = AdminClient()
    client.login(user.email)
    device = device_of(user)
    responses = []
    for _ in range(5):
        TOTPDevice.objects.filter(pk=device.pk).update(throttling_failure_count=0)
        responses.append(client.post(VERIFY_URL, {"code": "123456", "method": "totp"}))
    assert [r.status_code for r in responses] == [400, 400, 400, 400, 401]
    assert responses[-1].json()["code"] == "mfa_attempts_exceeded"
    after = client.post(VERIFY_URL, {"code": totp_code(device), "method": "totp"})
    assert after.status_code == 401 and after.json()["code"] == "login_expired"
    assert AuditEvent.objects.filter(action=actions.MFA_ATTEMPTS_EXCEEDED).count() == 1


def test_device_throttle_blocks_rapid_guessing():
    user = make_admin("super_admin")
    client = AdminClient()
    client.login(user.email)
    client.post(VERIFY_URL, {"code": "123456", "method": "totp"})
    # The device now requires a delay: even the right code is refused at once.
    response = client.post(VERIFY_URL, {"code": totp_code(device_of(user)), "method": "totp"})
    assert response.status_code == 400


def test_recovery_code_works_once():
    user = make_admin("super_admin", mfa=False)
    setup_client = AdminClient()
    setup_client.login(user.email)
    codes = _enrol(setup_client, user)["recoveryCodes"]

    client = AdminClient()
    client.login(user.email)
    used = client.post(VERIFY_URL, {"code": codes[0].upper(), "method": "recovery"})
    assert used.status_code == 200 and used.json()["state"] == "authenticated"
    assert used.json()["user"]["recoveryCodesRemaining"] == 9

    again = AdminClient()
    again.login(user.email)
    assert again.post(VERIFY_URL, {"code": codes[0], "method": "recovery"}).status_code == 400
    assert AuditEvent.objects.filter(action=actions.RECOVERY_CODE_USED, actor=user).count() == 1


def test_pending_sign_in_expires():
    user = make_admin("super_admin")
    client = AdminClient()
    client.login(user.email)
    with admin_settings(PENDING_LOGIN_SECONDS=-1):
        response = client.post(VERIFY_URL, {"code": totp_code(device_of(user)), "method": "totp"})
    assert response.status_code == 401 and response.json()["code"] == "login_expired"


def test_regenerating_recovery_codes_needs_password_and_replaces_old_codes():
    user = make_admin("super_admin", mfa=False)
    client = AdminClient()
    client.login(user.email)
    old = _enrol(client, user)["recoveryCodes"]

    assert client.post(RECOVERY_URL, {"password": "wrong-password-1"}).status_code == 400
    fresh = client.post(RECOVERY_URL, {"password": PASSWORD})
    assert fresh.status_code == 200
    new = fresh.json()["recoveryCodes"]
    assert len(new) == 10 and not set(new) & set(old)

    other = AdminClient()
    other.login(user.email)
    assert other.post(VERIFY_URL, {"code": old[1], "method": "recovery"}).status_code == 400
    assert AuditEvent.objects.filter(action=actions.RECOVERY_CODES_REGENERATED).exists()


@pytest.mark.parametrize(
    "role", ["super_admin", "publisher", "editor", "enquiry_manager", "viewer"]
)
def test_no_role_can_turn_mfa_off(role):
    user = make_admin(role)
    client = signed_in(user)
    response = client.post(
        MFA_DISABLE_URL, {"password": PASSWORD, "code": totp_code(device_of(user))}
    )
    assert response.status_code == 403
    assert TOTPDevice.objects.filter(user=user).exists()


@pytest.mark.parametrize(
    "role", ["super_admin", "publisher", "editor", "enquiry_manager", "viewer"]
)
def test_every_role_enrols_at_its_first_sign_in(role):
    """An existing account without MFA must set it up before anything else."""
    user = make_admin(role, mfa=False)
    client = AdminClient()
    assert client.login(user.email).json()["state"] == "mfa_setup_required"
    assert client.get(DASHBOARD_URL).status_code == 401
    body = _enrol(client, user)
    assert body["state"] == "authenticated" and len(body["recoveryCodes"]) == 10
    assert body["user"]["mfaEnabled"] is True
    assert client.get(DASHBOARD_URL).status_code == 200
