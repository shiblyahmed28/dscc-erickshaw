"""JSON logging with request_id, user_id and path."""

import logging

from pythonjsonlogger.json import JsonFormatter as _JsonFormatter

from .middleware import get_request_id


class RequestContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


class JsonFormatter(_JsonFormatter):
    """Adds request_id (and user_id/path when the record carries them) to every line."""

    def add_fields(self, log_data: dict, record: logging.LogRecord, message_dict: dict) -> None:
        super().add_fields(log_data, record, message_dict)
        log_data["request_id"] = getattr(record, "request_id", "") or get_request_id()
        for key in ("user_id", "path"):
            if hasattr(record, key):
                log_data[key] = getattr(record, key)
