# ptcgp-auto

Plays Pokémon TCG Pocket's online matches on [BlueStacks](https://www.bluestacks.com/) by itself, to win the ones the opponent gives up first. It starts a match, puts a Basic Pokémon down, waits about 70 seconds for the opponent to give up, surrenders when they don't, thanks them, and starts over.

It is being written: event matches come first, then ranked matches, then the solo battles. The [design](https://ivanlonel.github.io/ptcgp-auto/design.html) says what it is meant to do.

ptcgp-auto has nothing to do with the game's or BlueStacks' makers. Automating the game may break its terms of use: use it at your own risk.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). In short: install [`uv`](https://docs.astral.sh/uv/), then `uv sync --locked` and `uv run pytest`.

## License

[MIT](LICENSE)
