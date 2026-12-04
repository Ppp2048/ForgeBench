"""Read-only recovery volumes must not advertise analysis as runnable."""

import importlib.util
import http.client
import json
from pathlib import Path
import threading
from types import SimpleNamespace


SPEC = importlib.util.spec_from_file_location(
    "dashboard_readonly", Path(__file__).resolve().parents[1] / "web" / "server.py"
)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


def test_readonly_volume_disables_analysis(monkeypatch, tmp_path):
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(dashboard, "CHECKOUT", tmp_path)
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard.shutil, "disk_usage", lambda _: SimpleNamespace(free=8 * 1024**3))
    monkeypatch.setattr(dashboard.os, "statvfs", lambda _: SimpleNamespace(f_flag=dashboard.os.ST_RDONLY))

    assert dashboard.preflight() == (
        False, "The ForgeBenchRuns volume is read-only; use captured evidence."
    )


def test_http_readonly_preflight_rejects_start_without_lock(monkeypatch, tmp_path):
    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(dashboard, "CHECKOUT", tmp_path)
    monkeypatch.setattr(dashboard, "storage_ready", lambda: True)
    monkeypatch.setattr(dashboard.shutil, "disk_usage", lambda _: SimpleNamespace(free=8 * 1024**3))
    monkeypatch.setattr(dashboard.os, "statvfs", lambda _: SimpleNamespace(f_flag=dashboard.os.ST_RDONLY))
    def unexpected_lock():
        raise AssertionError("read-only request must not acquire a job lock")
    monkeypatch.setattr(dashboard, "locked_file", unexpected_lock)
    server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        connection.request("GET", "/api/status")
        response = connection.getresponse()
        assert response.status == 200
        assert json.loads(response.read())["available"] is False
        connection.request("POST", "/api/runs", '{"preset":"click-analysis"}',
                           {"Origin": origin, "Content-Type": "application/json"})
        response = connection.getresponse()
        assert response.status == 409
        assert "read-only" in json.loads(response.read())["error"]
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join()
