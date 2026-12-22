"""Configure the Sphinx documentation site."""

from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Final

from cyclopts.docs.rst import generate_rst_docs

from ptcgp_auto.cli import make_app

project: Final[str] = "ptcgp-auto"
author: Final[str] = "Ivan Donisete Lonel"
copyright: Final[str] = f"2026, {author}"  # noqa: A001  # Sphinx reads this exact name
release: Final[str] = installed_version(project)
version: Final[str] = release

extensions: Final[list[str]] = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.intersphinx",
    "sphinx.ext.viewcode",
    "myst_parser",
    "sphinx_autodoc_typehints",  # after sphinx.ext.autodoc, whose output it post-processes
    "sphinx_copybutton",
    "sphinx_rtd_theme",
]
source_suffix: Final[dict[str, str]] = {".md": "markdown", ".rst": "restructuredtext"}
exclude_patterns: Final[list[str]] = ["_build"]

# Unresolved cross-references are warnings, and the build treats warnings as errors.
nitpicky: Final[bool] = True
# numpy documents these two, but not as the classes Sphinx looks for.
nitpick_ignore: Final[list[tuple[str, str]]] = [
    ("py:class", "numpy._typing._array_like.NDArray"),
    ("py:class", "numpy.uint8"),
]

autodoc_default_options: Final[dict[str, bool]] = {"members": True, "undoc-members": True}
autodoc_member_order: Final[str] = "bysource"
autosummary_generate: Final[bool] = True
# Honour a module's __all__, which keeps the names it imports out.
autosummary_ignore_module_all: Final[bool] = False
# Sphinx 9.2 waits forever for an inventory by default.
intersphinx_timeout: Final[int] = 30
intersphinx_mapping: Final[dict[str, tuple[str, None]]] = {
    "cyclopts": ("https://cyclopts.readthedocs.io/en/stable/", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
    "pydantic": ("https://docs.pydantic.dev/latest/", None),
    "python": ("https://docs.python.org/3/", None),
}

myst_enable_extensions: Final[list[str]] = ["colon_fence", "deflist", "linkify"]
myst_heading_anchors: Final[int] = 3

copybutton_exclude: Final[str] = ".linenos, .go, .gp"

html_theme: Final[str] = "sphinx_rtd_theme"


def write_command_reference(target: Path) -> None:
    """
    Write the command line's reference page from its commands' docstrings, as ``--help`` shows.

    :param target: The page to write.
    """
    reference = generate_rst_docs(make_app(), recursive=True, no_root_title=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    # LF on every platform, as the repository's files.
    target.write_bytes(f"Commands\n========\n\n{reference}".encode())


write_command_reference(Path(__file__).parent / "reference" / "generated" / "commands.rst")
