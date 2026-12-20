from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from urllib import request
import os
import sys
import time

import pytest


def run_readiness_check(monkeypatch, health, alive=lambda _pid, _signal: None):
    launcher = Path(__file__).resolve().parents[1] / "config" / "unified-start.sh"
    check = launcher.read_text(encoding="utf-8").split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
    clock = SimpleNamespace(now=0.0)

    def sleep(seconds):
        clock.now += seconds

    monkeypatch.setattr(sys, "argv", ["-", "101", "102"])
    monkeypatch.setattr(os, "kill", alive)
    monkeypatch.setattr(time, "monotonic", lambda: clock.now)
    monkeypatch.setattr(time, "sleep", sleep)
    monkeypatch.setattr(request, "urlopen", health)
    monkeypatch.setenv("UNIFIED_STARTUP_TIMEOUT_SECONDS", "2")
    exec(compile(check, str(launcher), "exec"), {})


def test_one_delayed_backend_does_not_hold_up_other_health_probe(monkeypatch, capsys):
    pending = {8000: 2, 8011: 0}
    probes = []

    def probe(url, *, timeout):
        port = int(url.split(":")[2].partition("/")[0])
        probes.append(port)
        assert 0 < timeout <= 2
        if pending[port]:
            pending[port] -= 1
            raise OSError("Starting")
        response = MagicMock()
        response.__enter__.return_value.status = 200
        return response

    run_readiness_check(monkeypatch, probe)
    assert probes == [8000, 8011, 8000, 8000]
    assert "port 8011 passed" in capsys.readouterr().out


def test_exited_backend_fails_before_probing(monkeypatch):
    def alive(pid, _signal):
        if pid == 102:
            raise ProcessLookupError

    probe = MagicMock()
    with pytest.raises(SystemExit, match="8011 exited before gateway startup"):
        run_readiness_check(monkeypatch, probe, alive)
    probe.assert_not_called()


def test_health_deadline_identifies_only_pending_backend(monkeypatch):
    def probe(url, **_options):
        if ":8011/" in url:
            raise OSError("Still starting")
        response = MagicMock()
        response.__enter__.return_value.status = 200
        return response

    with pytest.raises(SystemExit, match=r"timed out on port\(s\) 8011"):
        run_readiness_check(monkeypatch, probe)
