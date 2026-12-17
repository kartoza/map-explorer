from django.urls import path

from . import views

urlpatterns = [
    path("catalogue", views.CatalogueView.as_view(), name="catalogue"),
    path("layers", views.LayerSearchView.as_view(), name="layers"),
    path("collections", views.CollectionListView.as_view(), name="collections"),
    path(
        "collections/<str:collection_id>",
        views.CollectionDetailView.as_view(),
        name="collection-detail",
    ),
    path("proxy/<uuid:conn_id>/<path:key>", views.ProxyView.as_view(), name="proxy"),
    path("presigned/<uuid:conn_id>/<path:key>", views.PresignedURLView.as_view(), name="presigned"),
]
