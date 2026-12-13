"""Officer routes, mounted at /api/v1/homepage/ (X10.8)."""

from django.urls import path

from . import views

urlpatterns = [
    path("overview/", views.OverviewView.as_view(), name="homepage-overview"),
    path("pages/", views.PageListView.as_view(), name="homepage-pages"),
    path("pages/reorder/", views.PageReorderView.as_view(), name="homepage-pages-reorder"),
    path("pages/<str:page_id>/", views.PageDetailView.as_view(), name="homepage-page"),
    path("pages/<str:page_id>/blocks/", views.BlockListView.as_view(), name="homepage-blocks"),
    path(
        "pages/<str:page_id>/blocks/reorder/",
        views.BlockReorderView.as_view(),
        name="homepage-blocks-reorder",
    ),
    path("blocks/<str:block_id>/", views.BlockDetailView.as_view(), name="homepage-block"),
    path("media/", views.MediaListView.as_view(), name="homepage-media-list"),
    path("media/<str:media_id>/", views.MediaDetailView.as_view(), name="homepage-media"),
    path("site/", views.SiteView.as_view(), name="homepage-site"),
    path("notices/", views.NoticeListView.as_view(), name="homepage-notices"),
    path("notices/<str:notice_id>/", views.NoticeDetailView.as_view(), name="homepage-notice"),
    path("versions/", views.VersionListView.as_view(), name="homepage-versions"),
    path("restore/", views.RestoreView.as_view(), name="homepage-restore"),
    path("preview/", views.PreviewView.as_view(), name="homepage-preview"),
]
