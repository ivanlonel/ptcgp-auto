"""Tests for the command line."""

import pytest

from ptcgp_auto.cli import main


def test_help_says_what_the_program_does(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``ptcgp-auto --help`` says what the program is for and succeeds."""
    monkeypatch.setattr("sys.argv", ["ptcgp-auto", "--help"])

    with pytest.raises(SystemExit) as caught:
        main()

    assert caught.value.code == 0
    assert "Pokémon TCG Pocket" in capsys.readouterr().out
