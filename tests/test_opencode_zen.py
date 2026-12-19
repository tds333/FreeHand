"""OpenCode Zen: the pay-as-you-go OpenCode API preset, separate from OpenCode Go."""
from __future__ import annotations

import io
import json
import sys

import pytest

from freehand import cli, connections, modelicons, server, session
from freehand.runtime import auth, providers

KEY = "opencode-zen-key-never-shown"
BASE = "https://opencode.ai/zen/v1"
GO_BASE = "https://opencode.ai/inference/go/openai/v1"
MODEL = "claude-sonnet-5-5"


@pytest.fixture(autouse=True)
def no_opencode_key(monkeypatch):
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)


def login(monkeypatch, *args):
    monkeypatch.setattr(sys, "stdin", io.StringIO(KEY + "\n"))
    return cli.main(["login", *args])


def new_config(tmp_path):
    return json.loads((session.create(tmp_path, interactive=True) / "config.json").read_text())


def test_login_opencode_zen_saves_key_and_uses_chat_preset(tmp_path, monkeypatch, capsys):
    assert login(monkeypatch, "opencode-zen") == 0
    out = capsys.readouterr().out
    assert "New sessions use OpenCode Zen" in out and KEY not in out
    assert auth.Store().api_keys()["OPENCODE_API_KEY"] == KEY
    cfg = new_config(tmp_path)
    assert cfg["provider"] == providers.CHAT and cfg["api_key_env"] == "OPENCODE_API_KEY"
    assert cfg["api_base"] == BASE and cfg["model"] == MODEL
    assert session.credentials_problem(cfg) is None


def test_opencode_zen_and_go_are_separate_connections_on_one_key(monkeypatch):
    assert login(monkeypatch, "opencode-go") == 0
    assert login(monkeypatch, "opencode-zen") == 0
    assert session.load_settings()["api_base"] == GO_BASE
    assert login(monkeypatch, "opencode-zen", "--default") == 0
    settings = session.load_settings()
    assert settings["api_base"] == BASE
    configs = {p["name"]: p["config"] for p in settings["connections"].values()}
    assert configs["OpenCode Go"]["api_base"] == GO_BASE
    assert configs["OpenCode Zen"]["api_base"] == BASE
    assert server.Hub.current_service(configs["OpenCode Go"]) == "opencode-go"
    assert server.Hub.current_service(configs["OpenCode Zen"]) == "opencode-zen"
    assert connections.label(configs["OpenCode Go"]) == "OpenCode Go"
    assert connections.label(configs["OpenCode Zen"]) == "OpenCode Zen"
    assert auth.Store().api_keys()["OPENCODE_API_KEY"] == KEY


def test_opencode_zen_is_listed_as_a_branded_service_preset():
    presets = {p["id"]: p for p in connections.overview()["presets"]}
    preset = presets["opencode-zen"]
    assert preset["name"] == "OpenCode Zen"
    assert preset["config"] == {
        "provider": providers.CHAT, "api_key_env": "OPENCODE_API_KEY", "api_base": BASE,
        "model": MODEL, "auth": "api_key",
    }
    assert modelicons.icon_for("opencode-zen") == "opencode"
    saved = connections.mutate({"name": "OpenCode Zen", "key": KEY, "default": True, "config": preset["config"]})
    assert saved["ok"] and auth.Store().api_keys()["OPENCODE_API_KEY"] == KEY
    settings = session.load_settings()
    assert settings["provider"] == providers.CHAT and settings["api_base"] == BASE
    assert settings["api_key_env"] == "OPENCODE_API_KEY" and settings["model"] == MODEL
