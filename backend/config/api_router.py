"""Mounts every app's API under /api/v1/<app>/ (health lives at /api/v1/health/)."""

from django.urls import include, path, re_path

from apps.core.views import ApiNotFoundView
from apps.fleet import profile_urls
from apps.workflow.search_views import SearchView

APP_ROUTES = [
    "iam",
    "geo",
    "person",
    "fleet",
    "compliance",
    "police",
    "workflow",
    "finance",
    "ops",
    "notify",
    "reports",
    "citizen",
    "enforcement",
    "licensing",
    "manufacturing",
    "driving",
    "garage",
    "mobile",
    "assistant",
    "tags",
    "homepage",
    "ride",
]

urlpatterns = [
    path("", include("apps.core.urls")),
    path("public/", include("apps.iam.public_urls")),
    path("public/", include("apps.geo.public_urls")),
    path("public/", include("apps.compliance.public_urls")),
    path("public/", include("apps.finance.public_urls")),
    path("public/", include("apps.homepage.public_urls")),
    path("public/", include("apps.ride.public_urls")),
    path("fleet/", include("apps.workflow.registration_urls")),
    path("search/", SearchView.as_view(), name="search"),
    path("qr/", include("apps.fleet.qr_urls")),
    path("fleet/", include(profile_urls.fleet_patterns)),
    path("geo/", include(profile_urls.geo_patterns)),
    path("person/", include(profile_urls.person_patterns)),
    # X9.3: the officer pages for citizen accounts (before the generic iam/ routes)
    path("iam/citizen-accounts/", include("apps.citizen.account_admin_urls")),
    *[path(f"{app}/", include(f"apps.{app}.urls")) for app in APP_ROUTES],
    # keep last: unmatched /api/v1/ paths return the JSON error envelope (also when DEBUG=True)
    re_path(r"^.*$", ApiNotFoundView.as_view()),
]
