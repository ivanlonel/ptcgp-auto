"""Tests for the package root."""

import importlib.metadata
import re

import ptcgp_auto


def test_version_matches_the_installed_metadata() -> None:
    """The package reports the version it was installed with."""
    assert ptcgp_auto.__version__ == importlib.metadata.version("ptcgp-auto")


def test_version_is_a_release_number() -> None:
    """The version has the three numeric parts a release tag needs."""
    assert re.fullmatch(r"\d+\.\d+\.\d+", ptcgp_auto.__version__)
