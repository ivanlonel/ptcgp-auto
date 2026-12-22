"""Tests for running the package as ``python -m ptcgp_auto``."""

import importlib
import runpy

import pytest

import ptcgp_auto


def test_the_package_runs_the_command_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m ptcgp_auto --version`` prints the version and succeeds."""
    monkeypatch.setattr("sys.argv", ["ptcgp-auto", "--version"])

    with pytest.raises(SystemExit) as caught:
        runpy.run_module("ptcgp_auto", run_name="__main__")

    assert caught.value.code == 0
    assert capsys.readouterr().out.strip() == ptcgp_auto.__version__


def test_importing_the_module_runs_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    """Only running the package starts the command line: the docs import every module."""
    importlib.import_module("ptcgp_auto.__main__")

    assert capsys.readouterr().out == ""
