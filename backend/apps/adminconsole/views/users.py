"""Users and roles (Super Admin only).

GET   /api/admin/users/                         admin accounts (students never listed)
POST  /api/admin/users/                         {email, firstName, lastName, role}
                                                -> temporary password (shown once)
GET   /api/admin/users/<id>/
PATCH /api/admin/users/<id>/                    {firstName, lastName, role, isActive}
POST  /api/admin/users/<id>/reset-password/     -> temporary password (shown once)
POST  /api/admin/users/<id>/reset-mfa/
POST  /api/admin/users/<id>/clear-lockout/

Safeguards: you cannot change your own role, deactivate yourself, or reset
your own password/MFA here (use My account); the last active Super Admin can
never be demoted or deactivated. Every change rotates the target's security
stamp where it affects access, which signs them out everywhere.
"""

from __future__ import annotations

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework import status
from rest_framework.response import Response

from apps.accounts import roles
from apps.accounts.models import RecoveryCode, User, normalise_email
from apps.audit import actions
from apps.audit.service import record

from .. import security
from ..api import AdminAPIView, ApiError

NAME_LIMIT = 150


def admin_queryset():
    return User.objects.filter(is_staff=True, role=User.Role.STAFF)


def user_row(user: User) -> dict:
    role = _role_ignoring_active(user)
    return {
        "id": user.pk,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "role": {"key": role.key, "name": role.name} if role else None,
        "isActive": user.is_active,
        "mfaEnabled": TOTPDevice.objects.filter(user=user, confirmed=True).exists(),
        "mustChangePassword": user.must_change_password,
        "lockedOut": security.lockout_active(user.email),
        "lastLogin": user.last_login.isoformat() if user.last_login else None,
        "dateJoined": user.date_joined.isoformat(),
    }


def _role_ignoring_active(user: User) -> roles.Role | None:
    names = list(user.groups.filter(name__in=roles.ROLES_BY_NAME).values_list("name", flat=True))
    return roles.ROLES_BY_NAME[names[0]] if len(names) == 1 else None


def _set_role(user: User, role: roles.Role) -> None:
    user.groups.remove(*Group.objects.filter(name__in=roles.ROLES_BY_NAME))
    user.groups.add(Group.objects.get(name=role.name))
    roles.clear_role_cache(user)


def _other_active_super_admins(user: User) -> int:
    return (
        admin_queryset()
        .select_for_update()
        .filter(is_active=True, groups__name=roles.SUPER_ADMIN.name)
        .exclude(pk=user.pk)
        .count()
    )


def _invalid(fields: dict) -> ApiError:
    return ApiError(
        status.HTTP_400_BAD_REQUEST,
        "invalid",
        "Please check the highlighted fields.",
        fields=fields,
    )


def _clean_name(data: dict, key: str, errors: dict) -> str | None:
    if key not in data:
        return None
    value = data[key]
    if not isinstance(value, str) or len(value.strip()) > NAME_LIMIT:
        errors[key] = [f"Use at most {NAME_LIMIT} characters."]
        return None
    return value.strip()


def _role_from(data: dict, errors: dict, required: bool) -> roles.Role | None:
    if "role" not in data:
        if required:
            errors["role"] = ["Choose a role."]
        return None
    role = roles.ROLES_BY_KEY.get(data["role"]) if isinstance(data["role"], str) else None
    if role is None:
        errors["role"] = ["Choose one of the listed roles."]
    return role


class _SuperAdminView(AdminAPIView):
    required_perm = roles.MANAGE_USERS

    def target(self, pk: int) -> User:
        user = admin_queryset().filter(pk=pk).first()
        if user is None:
            raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Admin user not found.")
        return user

    def not_self(self, user: User, message: str) -> None:
        if user.pk == self.request.user.pk:
            raise ApiError(status.HTTP_409_CONFLICT, "self_change", message)


class UserListView(_SuperAdminView):
    def get(self, request):
        users = admin_queryset().prefetch_related("groups").order_by("email")
        return Response(
            {
                "results": [user_row(u) for u in users],
                "roles": [
                    {"key": r.key, "name": r.name, "mfaRequired": r.mfa_required}
                    for r in roles.ROLES
                ],
            }
        )

    def post(self, request):
        data = self.body()
        errors: dict = {}
        raw_email = data.get("email", "")
        email = normalise_email(raw_email if isinstance(raw_email, str) else "")
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = ["Enter a valid email address."]
        first = _clean_name(data, "firstName", errors) or ""
        last = _clean_name(data, "lastName", errors) or ""
        role = _role_from(data, errors, required=True)
        if not errors and User.objects.filter(email=email).exists():
            errors["email"] = ["An account with this email address already exists."]
        if errors:
            raise _invalid(errors)

        temporary = security.generate_temporary_password()
        with transaction.atomic():
            user = User.objects.create_user(
                email=email,
                password=temporary,
                first_name=first,
                last_name=last,
                is_staff=True,
                role=User.Role.STAFF,
                must_change_password=True,
            )
            _set_role(user, role)
            record(actions.USER_CREATED, request=request, target=user, reason=f"role_{role.key}")
        return Response(
            {"user": user_row(user), "temporaryPassword": temporary},
            status=status.HTTP_201_CREATED,
        )


class UserDetailView(_SuperAdminView):
    def get(self, request, pk: int):
        return Response({"user": user_row(self.target(pk))})

    def patch(self, request, pk: int):
        data = self.body()
        errors: dict = {}
        first = _clean_name(data, "firstName", errors)
        last = _clean_name(data, "lastName", errors)
        role = _role_from(data, errors, required=False)
        is_active = data.get("isActive")
        if "isActive" in data and not isinstance(is_active, bool):
            errors["isActive"] = ["Must be true or false."]
        if errors:
            raise _invalid(errors)

        with transaction.atomic():
            user = admin_queryset().select_for_update().filter(pk=pk).first()
            if user is None:
                raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Admin user not found.")
            current_role = _role_ignoring_active(user)
            changed: list[str] = []
            sign_out = False

            if role is not None and role != current_role:
                self.not_self(user, "You cannot change your own role.")
                if current_role == roles.SUPER_ADMIN and not _other_active_super_admins(user):
                    raise ApiError(
                        status.HTTP_409_CONFLICT,
                        "last_super_admin",
                        "This is the only active Super Admin. Make another Super Admin first.",
                    )
                _set_role(user, role)
                changed.append("role")
                sign_out = True

            if isinstance(is_active, bool) and is_active != user.is_active:
                if not is_active:
                    self.not_self(user, "You cannot deactivate your own account.")
                    if current_role == roles.SUPER_ADMIN and not _other_active_super_admins(user):
                        raise ApiError(
                            status.HTTP_409_CONFLICT,
                            "last_super_admin",
                            "This is the only active Super Admin and cannot be deactivated.",
                        )
                user.is_active = is_active
                changed.append("is_active")
                sign_out = True

            for value, field in ((first, "first_name"), (last, "last_name")):
                if value is not None and getattr(user, field) != value:
                    setattr(user, field, value)
                    changed.append(field)

            if sign_out:
                user.rotate_security_stamp()
            if changed:
                fields = [f for f in changed if f != "role"]
                user.save(update_fields=[*fields, "security_stamp"] if sign_out else fields)
                if "role" in changed:
                    record(
                        actions.ROLE_CHANGED,
                        request=request,
                        target=user,
                        changed_fields=["role"],
                        reason=f"{current_role.key if current_role else 'none'}_to_{role.key}",
                    )
                if "is_active" in changed:
                    record(
                        actions.USER_REACTIVATED if user.is_active else actions.USER_DEACTIVATED,
                        request=request,
                        target=user,
                        changed_fields=["is_active"],
                    )
                names = [f for f in changed if f in ("first_name", "last_name")]
                if names:
                    record(actions.USER_UPDATED, request=request, target=user, changed_fields=names)
        return Response({"user": user_row(user)})


class UserResetPasswordView(_SuperAdminView):
    def post(self, request, pk: int):
        user = self.target(pk)
        self.not_self(user, "Change your own password in My account.")
        temporary = security.generate_temporary_password()
        with transaction.atomic():
            user.set_password(temporary)
            user.must_change_password = True
            user.password_changed_at = timezone.now()
            user.rotate_security_stamp()
            user.save(
                update_fields=[
                    "password",
                    "must_change_password",
                    "password_changed_at",
                    "security_stamp",
                ]
            )
            security.clear_failures(user.email)
            record(actions.PASSWORD_RESET, request=request, target=user)
        return Response({"user": user_row(user), "temporaryPassword": temporary})


class UserResetMfaView(_SuperAdminView):
    def post(self, request, pk: int):
        user = self.target(pk)
        self.not_self(user, "Manage your own MFA in My account.")
        with transaction.atomic():
            TOTPDevice.objects.filter(user=user).delete()
            RecoveryCode.objects.filter(user=user).delete()
            user.rotate_security_stamp()
            user.save(update_fields=["security_stamp"])
            record(actions.MFA_RESET, request=request, target=user)
        return Response({"user": user_row(user)})


class UserClearLockoutView(_SuperAdminView):
    def post(self, request, pk: int):
        user = self.target(pk)
        if security.clear_failures(user.email):
            record(actions.LOCKOUT_CLEARED, request=request, target=user)
        return Response({"user": user_row(user)})
