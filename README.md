# ptcgp-auto

Plays Pokémon TCG Pocket's online matches on [BlueStacks](https://www.bluestacks.com/) by itself, to win the ones the opponent gives up first. It starts a match, puts a Basic Pokémon down, passes if it plays first, waits about 70 seconds for the opponent to give up, surrenders when they don't, thanks them, and starts over.

It also wins the solo step-up battles and all rewards of the solo random battles, with the game's own auto-battle. And it collects the rewards of missions and the gifts, and thanks the friends who sent cards. Ranked matches come when their next season opens.

ptcgp-auto has nothing to do with the game's or BlueStacks' makers. Automating the game may break its terms of use: use it at your own risk.

## Install and use

You need Windows, BlueStacks 5 with the game in Portuguese at 900x1600, and [`uv`](https://docs.astral.sh/uv/). Then:

```text
uv tool install https://github.com/ivanlonel/ptcgp-auto/archive/refs/heads/main.zip
ptcgp-auto event --wins 5
ptcgp-auto step-up
ptcgp-auto random --deck 3
ptcgp-auto collect
```

[Usage](https://ivanlonel.github.io/ptcgp-auto/usage.html) has the details, and the [design](https://ivanlonel.github.io/ptcgp-auto/design.html) says what it does and why.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). In short: install [`uv`](https://docs.astral.sh/uv/), then `uv sync --locked` and `uv run pytest`.

## License

[MIT](LICENSE)
