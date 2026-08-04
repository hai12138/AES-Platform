"""S13 E1: first-run CLI output (human-readable default, --json for machines)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from aes_cli.cli import app

runner = CliRunner()


@pytest.fixture
def aes_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "aes-home"
    monkeypatch.setenv("AES_LAB_HOME", str(home))
    return home


def test_setup_run_default_is_human_readable(aes_home: Path) -> None:
    result = runner.invoke(app, ["setup", "run"])
    assert result.exit_code == 0
    output = result.output
    assert "AES Lab 初始化成功" in output
    assert "工作区" in output
    assert "Web UI" in output
    assert "下一步" in output
    assert "1. 启动 AES Lab" in output
    assert "2. 打开 Web UI" in output
    assert "3. 导入示例项目" in output
    # Default output must not be a raw JSON blob.
    assert "setup_run_id" not in output


def test_setup_run_json_keeps_machine_output(aes_home: Path) -> None:
    result = runner.invoke(app, ["setup", "run", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["status"] == "COMPLETED"
    assert "setup_run_id" in data


def test_setup_status_default_is_human_readable(aes_home: Path) -> None:
    assert runner.invoke(app, ["setup", "run"]).exit_code == 0
    result = runner.invoke(app, ["setup", "status"])
    assert result.exit_code == 0
    assert "初始化" in result.output
    assert "产品版本" in result.output
    assert "运行模式" in result.output
    assert "健康状态" in result.output


def test_setup_status_json_keeps_machine_output(aes_home: Path) -> None:
    assert runner.invoke(app, ["setup", "run"]).exit_code == 0
    result = runner.invoke(app, ["setup", "status", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["initialized"] is True
    assert data["product_version"] == "1.0.0-rc.4"
