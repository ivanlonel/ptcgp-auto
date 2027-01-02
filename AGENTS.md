# AGENTS.md

Guidance for coding agents working in this repository.

## Project

ptcgp-auto plays Pokémon TCG Pocket's online matches on BlueStacks by itself: it puts a Basic Pokémon down, waits for the opponent to give up, and surrenders when they don't. It also wins the solo step-up battles with the game's own auto-battle. It is public and must work for anyone whose game is in a supported language at 900x1600: nothing about one person's computer or account is built in. Like BlueStacks, it only runs on Windows, and so do its tests.

**Design**: `docs/design.md`. It is normative: read it before changing behaviour, and amend it in the same change that alters behaviour.

Runtime is Python 3.15+. Dependencies via **uv** (`pyproject.toml`, `uv.lock`); git hooks via **prek** (`.pre-commit-config.yaml`); common tasks via **just** (`just` lists them), which is optional: every recipe is a plain `uv run` command.

`tests/` mirrors `src/` one to one: every module `src/ptcgp_auto/a.py` has `tests/ptcgp_auto/test_a.py`.

## Rules (MUST)

1. **Test first.** No production code without a test that was seen failing first. Use the `superpowers:test-driven-development` skill.
1. **Private data stays private.** No player name, support ID or friend code in the repository. A whole screenshot shows all three: commit only what `scripts/blank_screenshot.py` leaves of it.
1. **Report, don't drop.** A screen the bot doesn't recognise is logged and saved, never ignored.
1. **Typing.** Annotate everything, tests and scripts included, except obviously-typed locals. Parameters take abstract types (`Iterable`, `Mapping`, `Sequence`); return types are specific. Use `@override`, `Final`, `ClassVar`, `Protocol` and `TypedDict` where they fit, and `if TYPE_CHECKING:` for checker-only imports.
1. **Docstrings** are Sphinx style: `:param:`, `:return:` (when not `None`), `:yield:`, `:raise:` (one per known exception). Never `:type:` or `:rtype:`; the types are in the signature. The first line is a summary of at most 99 characters ending in a period, imperative for library callables; a test's docstring states the behaviour it pins, declaratively. Attributes get their own docstring.
1. **Suppression comments** (`# noqa`, `# type: ignore`, `# ty: ignore`, `# pylint: disable`, `# pragma: no cover`) always name the rule and carry a reason.
1. **Paths** are `pathlib.Path`, never `os.path` or string concatenation.
1. **No global mutable state.** Pass configuration as arguments.
1. **Dependencies** are declared by the change that first imports them; deptry fails on an unused or undeclared one.
1. **English only** in identifiers, literals, docstrings, comments and file names, except when quoting the game's own text.
1. **NumPy arrays** are compared in tests with the assertion functions of `numpy.testing`, never with `assert a == b`.
1. **Verify, don't trust.** Before relying on a remembered fact about an API, a library, BlueStacks or the game, look it up or try it again. BlueStacks' files and the game's screens are undocumented and change.
1. **Commits, branches and pull requests**: use the `atomic-commits` skill. The tests and the documentation a change affects go in the same commit where possible, and always in the same pull request.

## Style (SHOULD)

- Lines up to 99 characters. Prefer f-strings, except in logging calls, which use `%`-style deferred interpolation.
- Fail fast on a wrong setup or a bug: a missing BlueStacks or a broken language folder ends the command with a message. What goes wrong in the game (a lost connection, a crash, an unknown screen) goes through recovery instead.
- The laziest solution that works: the standard library before a dependency, no abstraction with a single implementation, no code for a need that has not arrived.
- Python 3.15 syntax is welcome. Every tool in the gate parses `lazy import` and unpacking in comprehensions (checked 2026-11-14).

## Pull requests

- Never open a draft: the Sourcery reviewer skips drafts.
- Before opening one, run locally what CI runs: `just check`, and `just docs` when docs or docstrings changed (the API pages are built from the docstrings, and the build fails on their warnings).
- Keep each pull request self-contained, with CI able to pass, and under 150,000 diff characters when that is possible without an arbitrary cut (Sourcery does not review larger ones). Check with `git diff main...HEAD | wc -c` in Git Bash: PowerShell has no `wc`.
- Evaluate the reviewer's findings on their merits before merging. Merges are always by rebase.

## Known constraints

- Reach a real instance only through `HD-Adb.exe -P 5038`: 5037 is the port of the user's other adb.
- Start a recorder, or any other program that connects to an instance, only once the bot has the game open there. They share one adb server, and `Instance._connect` drops the connection that is there before it makes its own. In a live run that probably cost the bot two restarts before the game opened.
- Close an instance only through its window (`ptcgp_auto.window`). `BstkVMMgr controlvm` on a running one saves its temporary settings, and it no longer starts; `reboot -p` in Android leaves an error box.
- To test a lost connection, make Android resolve no names, which leaves adb working: `settings put global private_dns_specifier nothing.invalid`, then `settings put global private_dns_mode hostname`. Undo it with `settings delete global` for each. Never cut the network with `BstkVMMgr controlvm`, for the reason above. Tried on Android 9 only, and from before the game started: a connection that is already open may live on.
- To see what the bot does when another device logs in, log in to the account on a phone, or update it on Pokémon Zone. The game only says so once it next needs the server: on its home screen or after a battle, but not on the solo battles' pages and lists. Its *OK* closes the game.
- A list doesn't always come to rest at the same place after a scroll. For some seconds the game shows a handle at its right edge, and the header casts a shadow on its top: both can hide a sign. The bot replayed finished battles because of it, which only a long live run showed. So let a live run go on until the bot stops by itself, and compare the game's list with what the bot does.
- Events change the game's pages for some days: they put sections on top of lists, which moves the headings below, and bring boxes with other titles. A number changes a text, too: *Deslize a carta* is for one new card, *Deslize as cartas* for several. Cut the sign for such a page from a shape that stays, such as the bar behind a heading, the ribbon of a box or the icon beside a request. `collect` knew all three by their text: it looped during the New Year event, and didn't know the page with several new cards.
- An event can lay a translucent notice that pulses over a list. What is behind it reads right in most looks and wrong for a moment of each pulse, so judge nothing there. `random` read 146 pictures of such a list right, and then took a finished level for an open one in a live run of a minute.
- Two pages can have the same button in the same place. The tap then works on both, so a live run looks right while the bot takes one page for the other: `collect` took the box of a mission that gives a pack for an error, because of its *OK*, and didn't tell the reward. Cut the sign for such a button with something beside it that only its own page has, such as the edge of the error's dark box. Look for a new or changed sign on all recorded screens, not only on those that should have it.
- The look right after a tap can still show the page from before, above all on a slow computer, where a look can take seconds. A bot that answers it taps whatever the next page has in that place. So `collect` ignores that look. Give a new bot's simulated game the same delay, as in `tests/ptcgp_auto/_collect.py`: without it, all tests passed while the bot was wrong.
- With the debug bridge off, `screencap` still works, while every other command answers `error: closed`.
- BlueStacks writes `bluestacks.conf` whenever it likes: read it again instead of keeping it, and expect it half written.
- prek only checks tracked files: `git add` new files before running it.
- Give every new module an `__all__` of its own names. Without it, the docs document the names it imports too, and fail on their annotations.
- After a failed docs build, or to prove a fix, build fresh: `just clean` first. A build over an old one doesn't repeat the warnings of pages that didn't change, and passes.
- Never install the `hook` dependency group into the project environment (`uv sync --group hook`, `uv run --group hook`): it breaks cyclopts. `pyproject.toml` says why.
