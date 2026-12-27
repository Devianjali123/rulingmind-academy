from django.urls import path

from . import site_views, views

urlpatterns = [
    path("overview/", views.OverviewView.as_view(), name="cms-overview"),
    path("subject-pages/", views.SubjectPageListView.as_view(), name="cms-subject-pages"),
    path("board-pages/", views.BoardPageListView.as_view(), name="cms-board-pages"),
    path("classes/", views.ClassListView.as_view(), name="cms-classes"),
    path("forms/", views.FormListView.as_view(), name="cms-forms"),
    path("forms/<str:form>/fields/", views.FormFieldsView.as_view(), name="cms-form-fields"),
    path("section-types/", views.SectionTypesView.as_view(), name="cms-section-types"),
    path("pages/", views.PageListView.as_view(), name="cms-pages"),
    path("pages/<int:pk>/", views.PageDetailView.as_view(), name="cms-page"),
    path("reviews/", views.ReviewListView.as_view(), name="cms-reviews"),
    path("pages/<int:pk>/delete/", views.PageDeleteView.as_view(), name="cms-page-delete"),
    path("pages/<int:pk>/checks/", views.PageChecksView.as_view(), name="cms-page-checks"),
    path("pages/<int:pk>/wording/", views.PageWordingView.as_view(), name="cms-page-wording"),
    path("pages/<int:pk>/draft/", views.PageDraftView.as_view(), name="cms-page-draft"),
    path(
        "pages/<int:pk>/academic-update/",
        views.AcademicUpdateView.as_view(),
        name="cms-page-academic-update",
    ),
    path("pages/<int:pk>/preview/", views.PagePreviewView.as_view(), name="cms-page-preview"),
    path("pages/<int:pk>/submit/", views.PageSubmitView.as_view(), name="cms-page-submit"),
    path("pages/<int:pk>/reject/", views.PageRejectView.as_view(), name="cms-page-reject"),
    path("pages/<int:pk>/publish/", views.PagePublishView.as_view(), name="cms-page-publish"),
    path("pages/<int:pk>/unpublish/", views.PageUnpublishView.as_view(), name="cms-page-unpublish"),
    path("pages/<int:pk>/revisions/", views.RevisionListView.as_view(), name="cms-revisions"),
    path(
        "pages/<int:pk>/revisions/<int:number>/",
        views.RevisionDetailView.as_view(),
        name="cms-revision",
    ),
    path(
        "pages/<int:pk>/revisions/<int:number>/preview/",
        views.RevisionPreviewView.as_view(),
        name="cms-revision-preview",
    ),
    path(
        "pages/<int:pk>/revisions/<int:number>/restore/",
        views.RevisionRestoreView.as_view(),
        name="cms-revision-restore",
    ),
    path("site/", site_views.AreaListView.as_view(), name="cms-site"),
    path("site/<slug:key>/", site_views.AreaView.as_view(), name="cms-area"),
    path("site/<slug:key>/draft/", site_views.AreaDraftView.as_view(), name="cms-area-draft"),
    path("site/<slug:key>/submit/", site_views.AreaSubmitView.as_view(), name="cms-area-submit"),
    path("site/<slug:key>/reject/", site_views.AreaRejectView.as_view(), name="cms-area-reject"),
    path("site/<slug:key>/publish/", site_views.AreaPublishView.as_view(), name="cms-area-publish"),
    path(
        "site/<slug:key>/revisions/",
        site_views.AreaRevisionListView.as_view(),
        name="cms-area-revisions",
    ),
    path(
        "site/<slug:key>/revisions/<int:number>/",
        site_views.AreaRevisionView.as_view(),
        name="cms-area-revision",
    ),
    path(
        "site/<slug:key>/revisions/<int:number>/restore/",
        site_views.AreaRestoreView.as_view(),
        name="cms-area-restore",
    ),
]
