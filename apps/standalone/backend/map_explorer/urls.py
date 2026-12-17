from django.contrib import admin
from django.urls import include, path

from connections.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("catalogue.urls")),
    path("health", health, name="health"),
]
