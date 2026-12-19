"""Keep NVIDIA keys out of every log line.

People can save their own key, so a key passes through this process. Nothing logs one on
purpose; this covers the accident, such as a library putting a request into an exception.
"""
from __future__ import annotations

import logging
import re
import traceback

_KEY = re.compile(r"nvapi-[A-Za-z0-9_-]+")
_MASK = "nvapi-[hidden]"


def mask_keys(text: str) -> str:
    return _KEY.sub(_MASK, text)


def _mask_value(value):
    return mask_keys(value) if isinstance(value, str) else value


def _mask_record(record: logging.LogRecord) -> None:
    record.msg = _mask_value(record.msg)
    if isinstance(record.args, tuple):
        record.args = tuple(_mask_value(value) for value in record.args)
    elif isinstance(record.args, dict):
        record.args = {name: _mask_value(value) for name, value in record.args.items()}
    try:
        message = record.getMessage()
    except Exception:  # a malformed log call; logging reports it itself, printing the arguments
        if _KEY.search(repr(record.args)):
            record.msg, record.args = mask_keys(f"{record.msg} {record.args!r}"), ()
    else:
        if _KEY.search(message):  # inside an object that only becomes text when it is formatted
            record.msg, record.args = mask_keys(message), ()
    if record.exc_info and record.exc_info[0] is not None:
        text = "".join(traceback.format_exception(*record.exc_info)).rstrip("\n")
        if _KEY.search(text):
            record.exc_text, record.exc_info = mask_keys(text), None
    if record.stack_info:
        record.stack_info = mask_keys(record.stack_info)


class KeyMaskingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        _mask_record(record)
        return True


def install() -> None:
    """Mask at the point where records are made, so it holds for every logger and handler.

    A filter on a logger or a handler misses records of loggers with their own handlers,
    which uvicorn has.
    """
    make = logging.getLogRecordFactory()
    if getattr(make, "masks_keys", False):
        return

    def factory(*args, **kwargs):
        record = make(*args, **kwargs)
        _mask_record(record)
        return record

    factory.masks_keys = True
    logging.setLogRecordFactory(factory)
