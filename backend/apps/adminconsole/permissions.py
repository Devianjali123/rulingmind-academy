"""Server-side access checks for every Admin API endpoint."""

from __future__ import annotations

from rest_framework import exceptions
from rest_framework.permissions import BasePermission

from . import session


class Denied(exceptions.PermissionDenied):
    """403 with a machine-readable code."""

    def __init__(self, code: str, message: str = "You do not have access to this."):
        super().__init__(detail=message, code=code)
        self.error_code = code


class NotSignedIn(exceptions.NotAuthenticated):
    pass


class IsAdminSession(BasePermission):
    """Signed in through the Admin Console, with a valid role.

    View attributes:
        required_perm               permission string, e.g. roles.MANAGE_USERS
        allow_during_password_change  True for the few endpoints a user with a
                                    temporary password may use
    """

    def has_permission(self, request, view) -> bool:
        user = request.user
        if user is None or not user.is_authenticated or not session.is_admin_session(request):
            raise NotSignedIn()
        role = session.console_role(user)
        if role is None:
            raise Denied("no_role")
        if role.mfa_required and request.session.get(session.MFA) not in ("totp", "recovery"):
            raise Denied("mfa_setup_required", "Set up multi-factor authentication first.")
        if user.must_change_password and not getattr(view, "allow_during_password_change", False):
            raise Denied("password_change_required", "Choose a new password first.")
        required = getattr(view, "required_perm", None)
        if required and not user.has_perm(required):
            raise Denied("forbidden")
        return True
