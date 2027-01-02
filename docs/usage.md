# Usage

## What you need

- Windows, with [BlueStacks 5](https://www.bluestacks.com/) and, in it, Pokémon TCG Pocket: set to
  Portuguese, and far enough along to play online matches.
- In the settings of the BlueStacks instance, a screen of 900x1600 (*Settings → Display*) and the
  debug bridge turned on (*Settings → Advanced → Android Debug Bridge*). ptcgp-auto tells you if one
  of them is missing.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which fetches ptcgp-auto and the
  Python it needs.

## Installing

```text
uv tool install https://github.com/ivanlonel/ptcgp-auto/archive/refs/heads/main.zip
```

If your terminal can't find `ptcgp-auto` afterwards, run `uv tool update-shell` and open a new one.
To update it later, run `uv tool upgrade --reinstall ptcgp-auto`.

## Playing event matches

Choose a deck on the event's screen first: the bot plays with the one it finds there. Then:

```text
ptcgp-auto event
```

It opens BlueStacks and the game if they are closed, finds its way to the event, and plays one match
after another until you press Ctrl+C. The [design](design.md) says what it does in a match, and
[Commands](reference/generated/commands.rst) lists every option. The usual ones:

| Command                               | What it does                                                |
| ------------------------------------- | ----------------------------------------------------------- |
| `ptcgp-auto event 1`                  | Plays on *BlueStacks App Player 1*, if there are several    |
| `ptcgp-auto event 1 --wins 5`         | Stops after 5 wins                                          |
| `ptcgp-auto event 1 --matches 20`     | Stops after 20 matches, won or lost                         |
| `ptcgp-auto event 1 --wins 5 --close` | Then closes that instance, too                              |
| `ptcgp-auto event 1 --wait 40`        | Waits 40 seconds for the opponent to give up, instead of 70 |

## Winning the solo step-up battles

```text
ptcgp-auto step-up
```

It plays the open battles of the list one after another, with the game's own auto-battle, and ends
once all are won. It goes by the game's *Recomendado* tag for the deck, so have a few decks of
different types ready: after a loss it takes the next one with the tag. If none has it, it plays with
the deck on the battle's page. With `--deck` it plays with the deck you name, by its number in the
game. A battle's tasks are left alone.

With `--wins` it plays until it has won that many, the last battle again and again once all are won.
That is for events that pay for it: a battle that was won before has nothing left to give but its
tasks.

| Command                           | What it does                                             |
| --------------------------------- | -------------------------------------------------------- |
| `ptcgp-auto step-up 1`            | Plays on *BlueStacks App Player 1*, if there are several |
| `ptcgp-auto step-up 1 --deck 3`   | Plays with your deck 03, whatever the game recommends    |
| `ptcgp-auto step-up 1 --wins 5`   | Stops after 5 wins, with or without open battles left    |
| `ptcgp-auto step-up 1 --losses 5` | Stops after 5 losses in a row, instead of trying on      |
| `ptcgp-auto step-up 1 --close`    | Closes that instance, too, once it stops                 |

## Winning the rewards of the solo random battles

```text
ptcgp-auto random
```

It plays each level, with the game's own auto-battle, until the level has paid all its rewards: the
one for the first win and those for points. That takes some 25 battles of 3 to 4 minutes if you win
them all.

It keeps the deck the game offers, which is the last one played or chosen, after a loss too. To play
with another, name it with `--deck`, by its number in the game.

While an event gives a promo pack for each win, say with `--wins` how many battles to win. Once all
rewards are won, the bot then plays the last level, *Expert*, again and again. The packs are among
your gifts: `ptcgp-auto collect` opens them.

| Command                          | What it does                                             |
| -------------------------------- | -------------------------------------------------------- |
| `ptcgp-auto random 1`            | Plays on *BlueStacks App Player 1*, if there are several |
| `ptcgp-auto random 1 --deck 3`   | Plays with your deck 03                                  |
| `ptcgp-auto random 1 --wins 20`  | Stops after 20 wins, with or without rewards left        |
| `ptcgp-auto random 1 --losses 5` | Stops after 5 losses in a row, instead of playing on     |
| `ptcgp-auto random 1 --close`    | Closes that instance, too, once it stops                 |

## Collecting the rewards of missions and the gifts

```text
ptcgp-auto collect
```

It completes all missions that are ready and takes their rewards, those of the themed collections
too. Then it claims all gifts, opens the packs among them, registers the cards that are new to you,
and sends a *Valeu!* to the friends who shared one. It ends by itself once nothing is left. If a match
or a battle was interrupted, it gives that up, so finish yours first.

| Command                        | What it does                                                |
| ------------------------------ | ----------------------------------------------------------- |
| `ptcgp-auto collect 1`         | Collects on *BlueStacks App Player 1*, if there are several |
| `ptcgp-auto collect 1 --close` | Closes that instance, too, once nothing is left             |

## While it plays

To play on several instances at once, run the command in a terminal for each.

The window may stay behind others, or minimised, but leave the game in it to the bot. Ctrl+C stops
the bot, not the match or the battle: one that is going on is yours to finish.

You can open the game on your phone meanwhile. The bot finishes its match or battle, and then closes
BlueStacks and stops, so that it doesn't take the account back from you. For a login that is soon
over, such as an update of Pokémon Zone, add `--resume-after 3` to any command: the bot then waits 3
minutes, takes the account back and goes on. If another login shows within 10 minutes of that, it
stops after all.

The bot claims rewards and gifts only with `ptcgp-auto collect`, and opens no packs but those among the
gifts.

## What it tells you

```text
12:31:05  BlueStacks App Player 1, event, waits 70 s, stops at 5 wins
12:32:10  #1 won   opponent quit during turn zero
12:34:21  #2 lost  waited 70 s, surrendered
12:35:22  #3 lost  opponent was really playing, surrendered
12:36:40  game closed, restarting
```

- *Turn zero* is when both players put their first Pokémon down, before the first turn.
- An opponent *was really playing* when they ended their first turn early, or had a Pokémon on the
  bench. They won't give up, so the bot doesn't wait for them.
- *lost without surrendering* means that the match ended some other way: you surrendered it yourself,
  for example.
- *unknown* means that the game closed, or another device logged in, before it showed the result. The
  match counts for `--matches`, not for `--wins`.
- *restarting* follows what went wrong: the game crashed, hung, or showed something the bot doesn't
  know. The bot goes on by itself, and waits longer before each new try, up to 10 minutes. If the
  game can't be started, the next line says why.
- *restarting BlueStacks* means that the game keeps crashing. The bot then closes BlueStacks and opens
  it again, too, which brings its window to the front.
- *another device logged in* means that the account was opened somewhere else, such as on your phone.
  The rest of the line says whether the bot goes on or closes BlueStacks. If the game was already
  open when you started the bot, the login may be older than that. So until the bot has logged in,
  played or collected something itself, it takes the account back at once.
- *nothing is left to collect, except what the list of missions still marks* means that the list has
  a *!* where the bot found nothing to take, or that the game kept opening missions on a page the bot
  doesn't know, which an event could bring. Have a look there yourself.

## What it keeps

In the folder `%LOCALAPPDATA%\ptcgp-auto`:

- `matches.jsonl` has a line for each match and each solo battle: how it ended, and when. It shows,
  for example, whether a shorter `--wait` would do.
- `problems` has the last 50 pictures from right before a restart. They show the players' names,
  so blank those before you send one to anybody.
