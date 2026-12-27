from django.urls import include, path

from .views import account, audit, auth, users

app_name = "adminconsole"

urlpatterns = [
    path("auth/session/", auth.SessionStateView.as_view(), name="session"),
    path("auth/login/", auth.LoginView.as_view(), name="login"),
    path("auth/mfa/verify/", auth.MfaVerifyView.as_view(), name="mfa-verify"),
    path("auth/mfa/setup/", auth.MfaSetupView.as_view(), name="mfa-setup"),
    path("auth/mfa/confirm/", auth.MfaConfirmView.as_view(), name="mfa-confirm"),
    path("auth/logout/", auth.LogoutView.as_view(), name="logout"),
    path("auth/password/", auth.PasswordChangeView.as_view(), name="password"),
    path("account/profile/", account.ProfileView.as_view(), name="profile"),
    path("account/recovery-codes/", account.RecoveryCodesView.as_view(), name="recovery-codes"),
    path("account/mfa/disable/", account.MfaDisableView.as_view(), name="mfa-disable"),
    path("dashboard/", audit.DashboardView.as_view(), name="dashboard"),
    path("audit/", audit.AuditListView.as_view(), name="audit"),
    path("users/", users.UserListView.as_view(), name="users"),
    path("users/<int:pk>/", users.UserDetailView.as_view(), name="user"),
    path(
        "users/<int:pk>/reset-password/",
        users.UserResetPasswordView.as_view(),
        name="user-reset-password",
    ),
    path("users/<int:pk>/reset-mfa/", users.UserResetMfaView.as_view(), name="user-reset-mfa"),
    path(
        "users/<int:pk>/clear-lockout/",
        users.UserClearLockoutView.as_view(),
        name="user-clear-lockout",
    ),
    path("cms/", include("apps.cms.urls")),
    path("academics/", include("apps.academics.urls")),
    path("media/", include("apps.media_library.urls")),
    path("reports/", include("apps.reports.urls")),
    path("enquiries/", include("apps.enquiries.admin_urls")),
    path("testimonials/", include("apps.testimonials.admin_urls")),
]
