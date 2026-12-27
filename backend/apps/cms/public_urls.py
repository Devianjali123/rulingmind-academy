"""Public read API of the website (Phase 2D). See public_views.py."""

from django.urls import path

from . import public_views

app_name = "public"

urlpatterns = [
    path("site/", public_views.SiteView.as_view(), name="site"),
    path("pages/", public_views.PageView.as_view(), name="page"),
    path("live/", public_views.LiveView.as_view(), name="live"),
    path(
        "media/<str:uid>/<int:number>/<slug:size>/",
        public_views.MediaView.as_view(),
        name="media",
    ),
]
