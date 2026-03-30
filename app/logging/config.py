# app/logging/config.py
"""Structlog configuration with multi-format rendering and contextvars support."""
from __future__ import annotations

import logging
import sys

import structlog


def configure_logging(fmt: str = "json", level: str = "INFO") -> None:
    """
    Configures structlog globally. Must be called once at startup.

    Parameters
    ----------
    fmt:   "json" | "console" | "logstash" | "gcloud"
    level: Python logging level string (e.g. "INFO", "DEBUG")
    """
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.ExceptionRenderer(),
    ]

    match fmt:
        case "console":
            renderer = structlog.dev.ConsoleRenderer(colors=True)
        case "logstash":
            renderer = _logstash_renderer()
        case "gcloud":
            renderer = _gcloud_renderer()
        case _:  # "json" — default
            renderer = structlog.processors.JSONRenderer()

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelName(level.upper())
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    # Also configure stdlib logging to route through structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.getLevelName(level.upper()),
    )


def _logstash_renderer():
    """Logstash/Elastic compatible renderer."""
    import json

    def renderer(_, __, event_dict: dict) -> str:
        return json.dumps(
            {
                "@timestamp": event_dict.pop("timestamp", ""),
                "@version": "1",
                "message": event_dict.pop("event", ""),
                "level": event_dict.pop("level", "info").upper(),
                **event_dict,
            }
        )

    return renderer


def _gcloud_renderer():
    """Google Cloud Logging (severity) renderer."""
    import json

    LEVEL_MAP = {
        "debug": "DEBUG",
        "info": "INFO",
        "warning": "WARNING",
        "error": "ERROR",
        "critical": "CRITICAL",
    }

    def renderer(_, __, event_dict: dict) -> str:
        return json.dumps(
            {
                "severity": LEVEL_MAP.get(event_dict.pop("level", "info"), "DEFAULT"),
                "message": event_dict.pop("event", ""),
                "timestamp": event_dict.pop("timestamp", ""),
                **event_dict,
            }
        )

    return renderer
