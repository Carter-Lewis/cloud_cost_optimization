from django.urls import include, path

urlpatterns = [
    path("auth/", include("api.v1.auth.urls")),
    path("", include("api.v1.cloud_accounts.urls")),
    path("", include("api.v1.cost_data.urls")),
]
