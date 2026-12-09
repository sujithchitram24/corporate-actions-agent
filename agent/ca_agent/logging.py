"""Structured JSON logging with structlog."""

from __future__ import annotations

import logging
import os

import structlog


def configure_logging(json: bool | None = None) -> None:
    json = json if json is not None else os.environ.get("LOG_FORMAT", "json") == "json"
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer() if json else structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )
