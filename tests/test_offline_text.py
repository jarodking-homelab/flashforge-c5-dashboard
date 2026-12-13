"""What the page is told while the printer is off (hl-1dr.3).

The 12-13 check found aiohttp's own text on the page ("Cannot connect to host 192.168.4.44:8898
ssl:default [Connect call failed ...]") and an event ending in a bare colon, because a timeout's
str() is empty. The browser gets one plain sentence; the detail goes to the log and the event list.
"""
import asyncio
import logging
import sys
from pathlib import Path

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

RAW = "Cannot connect to host 192.168.4.44:8898 ssl:default [Connect call failed ('192.168.4.44', 8898)]"


class OffPrinter:
    """Every call fails the way aiohttp fails when the printer is switched off."""

    def __init__(self, error):
        self.error = error

    async def gcode_list(self):
        raise self.error

    async def control(self, cmd, args):
        raise self.error


class Store:
    def __init__(self):
        self.events = []

    def event(self, kind, message, source="system"):
        self.events.append((kind, message))


class Dash:
    def __init__(self, error):
        self.state = {}
        self.printer = OffPrinter(error)
        self.store = Store()
        self.files_cache = (0, None)


def call(method, path, dash, body=None):
    async def go():
        app = web.Application()
        app["dash"] = dash
        app.add_routes(server.routes)
        async with TestClient(TestServer(app)) as client:
            resp = await client.request(method, path, json=body)
            return resp.status, await resp.json()
    return asyncio.run(go())


def test_file_list_says_printer_is_off_in_plain_words(caplog):
    caplog.set_level(logging.WARNING, logger="printer-dash")
    status, body = call("GET", "/api/files", Dash(OSError(RAW)))
    assert status == 504
    assert body == {"ok": False, "error": server.UNREACHABLE}
    assert RAW in caplog.text, "the detail still reaches the log"


def test_failed_command_hides_the_raw_error_but_records_it():
    dash = Dash(OSError(RAW))
    status, body = call("POST", "/api/light", dash, {"on": True})
    assert status == 504
    assert body["error"] == server.UNREACHABLE
    assert dash.store.events == [("command_failed", f"light on: {RAW}")]


def test_timeout_is_named_rather_than_left_blank():
    dash = Dash(asyncio.TimeoutError())
    call("POST", "/api/light", dash, {"on": False})
    assert dash.store.events == [("command_failed", "light off: TimeoutError")]


def test_describe_keeps_a_real_message():
    assert server.describe(ValueError("bad reply")) == "bad reply"
    assert server.describe(asyncio.TimeoutError()) == "TimeoutError"
