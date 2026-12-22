# Design

What ptcgp-auto does, and why. A change that alters behaviour changes this page too.

## Goal

Many players run the same loop for the rewards of Pokémon TCG Pocket's online matches: start a
match, wait, and surrender. When two of them meet, the one who waits longer wins. ptcgp-auto waits
about 70 seconds into its first turn, and surrenders when the opponent doesn't, so that no match
takes long.

It comes in stages, each started once the one before works:

1. Online matches: event matches first, ranked matches when a season opens.
1. Solo step-up battles, with the game's own auto-battle, until all are won.
1. Solo random battles, with the game's own auto-battle, until all rewards are won.

This page describes the first.

## What it does

```text
> ptcgp-auto event 1 --wins 5
12:31:05  BlueStacks App Player 1, event, waits 70 s, stops at 5 wins
12:32:10  #1 won   opponent quit during turn zero
12:34:21  #2 lost  waited 70 s, surrendered
12:35:22  #3 lost  opponent was really playing, surrendered
12:36:40  game closed, restarting
```

It starts from anywhere: the title screen, any menu, with the game closed, or with BlueStacks
closed. It looks at the screen about once a second and reacts to what is there:

| It sees                                                                        | It does                                                                                                   |
| ------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------- |
| *Batalhar!* on the event's screen                                              | Starts a match                                                                                            |
| Turn zero                                                                      | Tries each card of the hand until a Basic Pokémon lands, then taps *Batalhar*                             |
| Our first turn (*Encerrar turno*)                                              | Surrenders at once if the opponent is really playing; otherwise waits, then surrenders. It plays nothing. |
| The result's pages                                                             | Taps through them, and always sends *Valeu!*, after a loss too                                            |
| *Quer continuar?*, after a crash                                               | Taps *Sim*. The wait goes on.                                                                             |
| *Tentar novamente*, or *OK* on the authentication error                        | Taps it, waiting longer after each failure, up to 10 minutes                                              |
| *Conexão instável*                                                             | Waits: the game reconnects by itself                                                                      |
| The title screen or a menu                                                     | Goes back to the event                                                                                    |
| Nothing it knows for 60 seconds, no progress for 6 minutes, or the game closed | Saves a screenshot and restarts the game, waiting longer each time, up to 10 minutes. It never gives up.  |
| BlueStacks closed                                                              | Opens the instance                                                                                        |

## When it surrenders

The wait starts with our first real turn. Turn zero, when both players put their first Pokémon down,
doesn't count: an opponent who uses all of it is probably waiting too, so they are more likely to
give up.

An opponent who is really playing won't give up, so waiting for them only takes time. They are when
one of these holds:

- They ended their own first turn before its 90 seconds ran out. The bot may see it begin a moment
  late, so only less than 85 seconds count, and only if it saw the turn begin.
- They have a Pokémon on their bench in our turn, in two looks in a row. With a wait that outlasts
  our first turn this can show later too, and the bot surrenders then.

Every opponent gets the same wait: 70 seconds, unless `--wait` says otherwise. A match has no time
limit of its own.

## When it restarts the game

Restarting gets past almost anything, but it takes a minute, so other things get their time first:

- A game that was just started gets 3 minutes to show something the bot knows, not 60 seconds.
- The 6 minutes without progress come on top of the wait. Progress is each step of a match: its
  start, turn zero, the battle, our first turn, the result, and leaving it.
- The first restart comes at once. The next one comes a minute later at the earliest, then 2, 4 and
  so on. A match that begins shows that all is well again, and the waits start over.
- When a start, a restart or a tap fails, the bot tells why and goes on. Without that, a lasting
  cause would keep it restarting without the user ever learning what to put right.

## When it stops

With Ctrl+C, after `--matches N`, or after `--wins N`, both counted from its start. A match whose
result it never saw counts as a match, not as a win. One that was over before it saw any of it
counts by its result, as long as it saw the game look for the opponent. With `--close`, it also
closes the BlueStacks instance once the number is reached.

## How it reads the screen

It takes a screenshot through BlueStacks' debug bridge (adb) and compares a few small areas with
pictures of the buttons and titles it knows, each within 12 pixels of its usual place. A sign that
is there scores 0.80 or more out of 1; on 4,296 recorded screens, nothing else scored above 0.70.
It taps the middle of the picture it found, never a place it only assumes. The two exceptions are a
question, known by its text and answered on a button of its own, and the title screen, known by its
logo.

An opponent's Pokémon on the bench shows by its health bar, which is green while it is whole. That
needs no picture, so it works for any card.

## How it uses BlueStacks

The Windows registry says where BlueStacks is, and its `bluestacks.conf` which instances there are,
their names, screen sizes and ports. An instance is chosen by its name, by the last word of it (such
as the number BlueStacks gives) or by any other part that isn't a number, as long as only one fits.
The bot stops with a message when BlueStacks isn't installed, the debug bridge is off, or the screen
isn't 900x1600.

BlueStacks writes down only a while after it opened an instance where its Android answers. Until
then, and while the instance is closed, another phone can answer at the old port: another emulator's,
or an instance with another account. So the bot compares the identifier Android gives itself with the
one in the settings, and touches no phone that isn't the right one.

It uses BlueStacks' own adb with a server of its own, on port 5038, so that it never stops the server
of another adb. That server keeps running when the bot ends.

BlueStacks has no command to close an instance. The bot closes the window and confirms, as a person
would, without taking the keyboard or the mouse. (Opening one brings it to the front, as always.) Two
shorter ways do harm: shutting Android down makes BlueStacks report a crash, and
`BstkVMMgr controlvm` saves temporary settings that keep the instance from starting again.

## What it leaves alone

It plays no card after the first Basic Pokémon, claims no reward, opens no pack and sends no friend
request.

## What it writes

In `%LOCALAPPDATA%\ptcgp-auto`:

- `matches.jsonl`, a line of JSON per match: its result, who went first, how long the opponent took
  in turn zero, and when they gave up.
- `problems`, a folder with the last screenshot before each of the last 50 restarts. They show player
  names, so they never go into the repository.

## Languages

Only the game in Portuguese for now, on a 900x1600 screen. Whatever depends on the language, the
buttons' pictures and places, is in one folder per language, so that [adding a language](languages.md)
changes nothing else.
