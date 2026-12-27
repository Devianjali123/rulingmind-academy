from django.urls import path

from . import admin_views

app_name = "enquiries-admin"

_PRIVACY = "<str:reference>/privacy-requests/"

urlpatterns = [
    path("", admin_views.EnquiryListView.as_view(), name="list"),
    path("overview/", admin_views.EnquiryOverviewView.as_view(), name="overview"),
    path("search/", admin_views.EnquirySearchView.as_view(), name="search"),
    path("<str:reference>/", admin_views.EnquiryDetailView.as_view(), name="detail"),
    path("<str:reference>/status/", admin_views.EnquiryStatusView.as_view(), name="status"),
    path("<str:reference>/assignee/", admin_views.EnquiryAssigneeView.as_view(), name="assignee"),
    path("<str:reference>/notes/", admin_views.EnquiryNoteView.as_view(), name="notes"),
    path(
        "<str:reference>/duplicate/", admin_views.EnquiryDuplicateView.as_view(), name="duplicate"
    ),
    path(_PRIVACY, admin_views.PrivacyRequestView.as_view(), name="privacy"),
    path(
        _PRIVACY + "<int:request_id>/verify/",
        admin_views.PrivacyVerifyView.as_view(),
        name="privacy-verify",
    ),
    path(
        _PRIVACY + "<int:request_id>/decline/",
        admin_views.PrivacyDeclineView.as_view(),
        name="privacy-decline",
    ),
    path(
        _PRIVACY + "<int:request_id>/apply/",
        admin_views.PrivacyApplyView.as_view(),
        name="privacy-apply",
    ),
]
