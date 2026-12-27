from django.urls import path

from . import views

app_name = "enquiries"

urlpatterns = [
    path("forms/config/", views.FormConfigView.as_view(), name="config"),
    path("forms/options/", views.FormOptionsView.as_view(), name="options"),
    *(path(f"forms/{name}/", view.as_view(), name=name) for name, view in views.FORM_VIEWS.items()),
]
