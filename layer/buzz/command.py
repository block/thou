#!/usr/bin/env python3
"""Adapt the native CLI's envelopes to Buzz runCommand's exit-status contract."""

from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import sys

MAX_OUTPUT_BYTES = 1024 * 1024


def _native():
    # -I drops the script directory from sys.path. Load only the installed sibling.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("_thou_buzz_native", Path(__file__).with_name("native.py"))
    native = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    return native


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate member")
    return obj


def _bad_constant(value):
    raise ValueError("non-JSON constant")


def main():
    captured = io.StringIO()
    with redirect_stdout(captured):
        status = _native().main(stdout=captured)
    try:
        response = captured.getvalue().encode("utf-8")
        if len(response) > MAX_OUTPUT_BYTES:
            return 1
        result = json.loads(response, object_pairs_hook=_unique, parse_constant=_bad_constant)
    except (ValueError, RecursionError):
        return 1
    if not isinstance(result, dict):
        return 1

    success = (status == 0 and result.get("ok") is True
               and set(result) == {"ok", "data"} and isinstance(result["data"], dict))
    error = result.get("error")
    # The native bridge catches unexpected exceptions as internal_error. Leave
    # those as failures; Buzz should only expose expected protocol errors as data.
    expected_failure = (status == 1 and result.get("ok") is False
                        and set(result) == {"ok", "error"}
                        and isinstance(error, dict) and set(error) == {"code", "message"}
                        and all(isinstance(value, str) and value for value in error.values())
                        and error["code"] != "internal_error")
    if not (success or expected_failure):
        return 1
    sys.stdout.buffer.write(response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
