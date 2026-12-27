"""Root URL configuration. Every backend endpoint lives under /api/."""

from django.urls import include, path

urlpatterns = [
    path("api/", include("apps.core.urls")),
    path("api/", include("apps.enquiries.urls")),
    path("api/admin/", include("apps.adminconsole.urls")),
    path("api/public/", include("apps.cms.public_urls")),
]
