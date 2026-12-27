from django.urls import path, re_path

from . import views

UID = r"(?P<uid>[0-9a-f]{32})"
NUMBER = r"(?P<number>[0-9]{1,6})"

urlpatterns = [
    path("", views.MediaListView.as_view(), name="media"),
    path("folders/", views.FolderListView.as_view(), name="media-folders"),
    path("folders/<int:pk>/", views.FolderDetailView.as_view(), name="media-folder"),
    re_path(rf"^{UID}/$", views.MediaDetailView.as_view(), name="media-image"),
    re_path(rf"^{UID}/replace/$", views.MediaReplaceView.as_view(), name="media-replace"),
    re_path(rf"^{UID}/bin/$", views.MediaBinView.as_view(), name="media-bin"),
    re_path(rf"^{UID}/restore/$", views.MediaRestoreView.as_view(), name="media-restore"),
    re_path(rf"^{UID}/purge/$", views.MediaPurgeView.as_view(), name="media-purge"),
    re_path(
        rf"^{UID}/versions/{NUMBER}/use/$",
        views.MediaUseVersionView.as_view(),
        name="media-use-version",
    ),
    re_path(
        rf"^{UID}/file/{NUMBER}/(?P<size>[a-z]{{1,8}})/$",
        views.MediaFileView.as_view(),
        name="media-file",
    ),
]
