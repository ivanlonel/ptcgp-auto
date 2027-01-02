# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `ptcgp-auto collect` takes the rewards of all completed missions, then all gifts, opens the packs among them, registers the cards that are new, and thanks the friends who sent one
- When the game keeps crashing, the bot restarts BlueStacks, too
- When another device logs in to the account, the bot closes BlueStacks and stops. With `--resume-after` it waits as many minutes instead, takes the account back and goes on
- With `--wins`, `ptcgp-auto random` and `ptcgp-auto step-up` play on until as many battles are won, even when no reward is left, for events that give something for each win
- `ptcgp-auto random` plays the solo random battles with the game's own auto-battle, until every level has paid all its rewards
- `--deck` names the deck for `ptcgp-auto step-up` and `ptcgp-auto random`, by its number in the game
- `ptcgp-auto step-up` wins the solo step-up battles with the game's own auto-battle, until none is left. It plays with the decks the game recommends, and tries the next one after a loss
- `ptcgp-auto event` plays event matches: until Ctrl+C, or until as many are played or won as asked for. If it plays first, it passes, and waits in its next turn. It gets past crashes, lost connections and screens it doesn't know by itself
- Reads the game's screen: tells which of its buttons and titles are there, in Portuguese at 900x1600
- Finds BlueStacks and its instances, opens and closes them, and starts, stops and taps the game
