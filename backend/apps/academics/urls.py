from django.urls import path

from . import views

urlpatterns = [
    path("state/", views.StateView.as_view(), name="academics-state"),
    path("offers/", views.ClassOfferListView.as_view(), name="academics-offers"),
    path("<slug:resource>/deleted/", views.DeletedView.as_view(), name="academics-deleted"),
    path(
        "<slug:resource>/<int:pk>/history/", views.HistoryView.as_view(), name="academics-history"
    ),
    path(
        "<slug:resource>/<int:pk>/history/<int:number>/restore/",
        views.RestoreView.as_view(),
        name="academics-restore",
    ),
    path("class-levels/<int:pk>/offer/", views.ClassOfferView.as_view(), name="academics-offer"),
    path("<slug:resource>/order/", views.ResourceOrderView.as_view(), name="academics-order"),
    path("<slug:resource>/<int:pk>/uses/", views.ResourceUsesView.as_view(), name="academics-uses"),
    path("<slug:resource>/", views.ResourceListView.as_view(), name="academics-list"),
    path("<slug:resource>/<int:pk>/", views.ResourceDetailView.as_view(), name="academics-detail"),
]
