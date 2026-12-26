import pytest
import requests

from apps.ride import routing
from integrations.routing.base import RoutingUnavailable
from integrations.routing.osrm import OsrmRouter

from .conftest import GULISTAN, SADARGHAT

pytestmark = pytest.mark.django_db


class Answer:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        if self.body is None:
            raise ValueError("not JSON")
        return self.body


@pytest.fixture
def osrm(settings, monkeypatch):
    """``osrm(answer)``: what the routing server says; returns the list of addresses asked."""
    settings.OSRM_URL = "http://osrm:5000/"
    asked = []

    def install(answer):
        def get(url, params, timeout):
            asked.append((url, timeout))
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(requests, "get", get)
        return asked

    return install


ROUTE = Answer({"code": "Ok", "routes": [{"distance": 2310.4, "duration": 612.7}]})


def test_the_road_distance_of_the_server(osrm):
    asked = osrm(ROUTE)
    assert routing.distance(SADARGHAT, GULISTAN) == routing.Distance(2310, 613, False)
    url, timeout = asked[0]
    assert url == "http://osrm:5000/route/v1/driving/90.412500,23.708500;90.412000,23.726500"
    assert timeout == 2


def test_the_same_trip_is_asked_once(osrm):
    asked = osrm(ROUTE)
    first = routing.distance(SADARGHAT, GULISTAN)
    # a metre's difference is the same trip
    assert routing.distance((SADARGHAT[0] + 0.000001, SADARGHAT[1]), GULISTAN) == first
    assert len(asked) == 1


@pytest.mark.parametrize(
    "fault",
    [
        requests.Timeout("90.4125,23.7085"),
        Answer({"code": "NoRoute"}, 400),
        Answer(None, 502),
        Answer({"code": "Ok", "routes": []}),
    ],
)
def test_without_the_server_the_straight_line_is_used(osrm, fault, setting, caplog):
    osrm(fault)
    setting("RIDE_ROAD_FACTOR", "1.5")
    setting("RIDE_AVERAGE_SPEED_KMH", 10)
    found = routing.distance(SADARGHAT, GULISTAN)
    straight = routing.straight_line_m(SADARGHAT, GULISTAN)
    assert found.approximate is True
    assert found.distance_m == pytest.approx(straight * 1.5, abs=1)
    assert found.duration_s == pytest.approx(found.distance_m * 0.36, abs=1)
    assert "23.7085" not in caplog.text  # a person's position is never logged


def test_no_server_configured(settings):
    settings.OSRM_URL = ""
    assert routing.distance(SADARGHAT, GULISTAN).approximate is True
    assert routing.street(SADARGHAT) == ""


def test_the_street_at_a_point(osrm):
    osrm(Answer({"code": "Ok", "waypoints": [{"name": "Johnson Road"}]}))
    assert routing.street(SADARGHAT) == "Johnson Road"
    osrm(requests.ConnectionError())
    assert routing.street(SADARGHAT) == ""


def test_an_error_never_names_the_place(osrm):
    osrm(requests.Timeout("route/v1/driving/90.4125,23.7085"))
    with pytest.raises(RoutingUnavailable) as fault:
        OsrmRouter("http://osrm:5000").route(SADARGHAT, GULISTAN)
    assert str(fault.value) == "Timeout"
    assert fault.value.__cause__ is None


def test_the_straight_line():
    # Sadarghat to Gulistan is about two kilometres
    assert routing.straight_line_m(SADARGHAT, GULISTAN) == pytest.approx(2002, abs=10)


def test_a_silent_server_is_not_asked_by_every_trip(osrm):
    asked = osrm(requests.ConnectTimeout())
    assert routing.distance(SADARGHAT, GULISTAN).approximate
    assert routing.distance(GULISTAN, SADARGHAT).approximate  # another trip, no second wait
    assert len(asked) == 1
