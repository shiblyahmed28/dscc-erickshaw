"""The realtime service ``ride-rt`` (ADR-RD-02): the web socket of the ride app, served by
uvicorn beside the API. ``/health`` is for the container's own check."""

import os
from typing import Any

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
get_asgi_application()  # loads the apps before anything imports a model

from channels.routing import ProtocolTypeRouter  # noqa: E402

from apps.ride.consumers import RideConsumer  # noqa: E402

PATH = "/ride/ws/"


async def http(scope: Any, receive: Any, send: Any) -> None:
    good = scope["path"] == "/health"
    await send(
        {
            "type": "http.response.start",
            "status": 200 if good else 404,
            "headers": [(b"content-type", b"text/plain"), (b"cache-control", b"no-store")],
        }
    )
    await send({"type": "http.response.body", "body": b"ok" if good else b"not found"})


_consumer = RideConsumer.as_asgi()


async def websocket(scope: Any, receive: Any, send: Any) -> None:
    if scope["path"] != PATH:
        await receive()
        await send({"type": "websocket.close", "code": 4404})
        return
    await _consumer(scope, receive, send)


application = ProtocolTypeRouter({"http": http, "websocket": websocket})
