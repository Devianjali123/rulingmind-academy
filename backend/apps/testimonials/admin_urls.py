from django.urls import path

from . import admin_views as v

app_name = "testimonials-admin"

_ONE = "<str:reference>/"

urlpatterns = [
    path("", v.ListView.as_view(), name="list"),
    path("overview/", v.OverviewView.as_view(), name="overview"),
    path("search/", v.SearchView.as_view(), name="search"),
    path("create/", v.CreateView.as_view(), name="create"),
    path("preview/", v.PreviewView.as_view(), name="preview"),
    path(_ONE, v.DetailView.as_view(), name="detail"),
    path(_ONE + "history/", v.HistoryView.as_view(), name="history"),
    path(_ONE + "edit/", v.EditView.as_view(), name="edit"),
    path(_ONE + "submit/", v.SubmitView.as_view(), name="submit"),
    path(_ONE + "return/", v.ReturnView.as_view(), name="return"),
    path(_ONE + "publish/", v.PublishView.as_view(), name="publish"),
    path(_ONE + "unpublish/", v.UnpublishView.as_view(), name="unpublish"),
    path(_ONE + "archive/", v.ArchiveView.as_view(), name="archive"),
    path(_ONE + "restore/", v.RestoreView.as_view(), name="restore"),
    path(_ONE + "withdraw-consent/", v.WithdrawConsentView.as_view(), name="withdraw-consent"),
    path(
        _ONE + "history/<int:number>/restore/",
        v.RestoreRevisionView.as_view(),
        name="restore-revision",
    ),
]
