"""X2.1 (ADR-X01, rule 2): showing the NID in full never puts it in a URL. No route of the API
takes a NID as a path parameter, and the person search refuses a full NID in the query string."""

import re

from django.urls import URLPattern, URLResolver, get_resolver


def _patterns(patterns, prefix=""):
    for p in patterns:
        route = prefix + str(p.pattern)
        if isinstance(p, URLResolver):
            yield from _patterns(p.url_patterns, route)
        elif isinstance(p, URLPattern):
            yield route


def test_no_route_takes_a_nid_parameter():
    routes = list(_patterns(get_resolver().url_patterns))
    assert len(routes) > 100
    params = [
        (route, name)
        for route in routes
        for name in re.findall(r"<(?:\w+:)?(\w+)>|\(\?P<(\w+)>", route)
        for name in name
        if name
    ]
    assert params  # the walk sees parameters at all
    bad = [(route, name) for route, name in params if "nid" in name.lower()]
    assert bad == [], bad
    assert not [r for r in routes if "reveal" in r]  # the reveal endpoint is gone
