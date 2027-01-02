# Design

What ptcgp-auto does, and why. A change that alters behaviour changes this page too.

## Goal

Many players run the same loop for the rewards of Pokémon TCG Pocket's online matches: start a
match, wait, and surrender. When two of them meet, the one who waits longer wins. ptcgp-auto passes
if it plays first, waits about 70 seconds once the opponent's first turn is over, and surrenders
when the opponent doesn't, so that no match takes long.

It comes in stages, each started once the one before works:

1. Online matches: event matches first, ranked matches when a season opens.
1. Solo step-up battles, with the game's own auto-battle, until all are won.
1. Solo random battles, with the game's own auto-battle, until all rewards are won, or for as many
   wins as asked for while an event pays for each.
1. The rewards of missions, and the gifts, until none is left.

This page describes all of them but the ranked matches.

## What it does in online matches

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

| It sees                                                                        | It does                                                                                                          |
| ------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------- |
| *Batalhar!* on the event's screen                                              | Starts a match                                                                                                   |
| Turn zero                                                                      | Tries each card of the hand until a Basic Pokémon lands, then taps *Batalhar*                                    |
| The match's first turn, if it is ours (*Encerrar turno*)                       | Surrenders at once if the opponent has a bench already; otherwise passes: taps *Encerrar turno* until it is gone |
| *Encerrar seu turno?*, which the game asks when there are moves left           | Taps *OK* if it is passing. It leaves *Não exibir novamente* alone                                               |
| Our turn after the opponent's first (*Encerrar turno*)                         | Surrenders at once if the opponent is really playing; otherwise waits, then surrenders. It plays nothing.        |
| The result's pages                                                             | Taps through them, and always sends *Valeu!*, after a loss too                                                   |
| *Quer continuar?*, after a crash                                               | Taps *Sim*. The wait goes on.                                                                                    |
| *Deseja retomá-la?*, from a solo battle that was interrupted                   | Taps *Não*, which loses that battle: the bot is here for matches                                                 |
| *Uma batalha que não terminou corretamente será encerrada agora*               | Taps *OK*. The match was cut off when [another device logged in](#when-another-device-logs-in)                   |
| *Tentar novamente*, or *OK* on the authentication error                        | Taps it, waiting longer after each failure, up to 10 minutes                                                     |
| *Um login foi realizado em um outro dispositivo*                               | Ends, or [takes the account back later](#when-another-device-logs-in)                                            |
| *Conexão instável*                                                             | Waits: the game reconnects by itself                                                                             |
| The title screen or a menu                                                     | Goes back to the event                                                                                           |
| Nothing it knows for 60 seconds, no progress for 6 minutes, or the game closed | Saves a screenshot and restarts the game, waiting longer each time, up to 10 minutes. It never gives up.         |
| BlueStacks closed                                                              | Opens the instance                                                                                               |

## When it surrenders

The wait starts with our turn after the opponent's first. When we play first, the bot passes at once,
and does everything else as if the opponent had begun: they get a whole turn to give up in, and how
they use it shows whether they are really playing. An opponent who has a bench by then gets no turn:
that shows it already. Only turn zero says who plays first. In a match that the bot joins later it
passes no turn, and waits from the first one of ours that it sees.

Turn zero, when both players put their first Pokémon down, doesn't count: an opponent who uses all of
it is probably waiting too, so they are more likely to give up.

An opponent who is really playing won't give up, so waiting for them only takes time. They are when
one of these holds:

- They ended their own first turn before its 90 seconds ran out. The bot may see it begin a moment
  late, so only less than 85 seconds count, and only if it saw the turn begin. After a pass, it
  counts from the last look at our turn, and not at all if the match was out of sight within 5 seconds
  of it, as after a lost connection: the pass may have got lost, and our turn may be the same one
  still. Later that says nothing: a coin toss of theirs hides the board too.
- They have a Pokémon on their bench in our turn, in two looks in a row. The bot looks for one before
  it passes, too, and a single look that shows one puts the pass off until the next. With a wait that
  outlasts our turn, a bench can also show in a later one, and the bot surrenders then.

Every opponent gets the same wait: 70 seconds, unless `--wait` says otherwise. A match has no time
limit of its own.

## What it does in solo step-up battles

```text
> ptcgp-auto step-up 1 --close
12:31:05  BlueStacks App Player 1, step-up battles, until all are won
12:35:10  #1 won   in 4 min
12:39:32  #2 lost  in 4 min
12:43:15  #3 won   in 3 min
12:43:31  all battles are won
```

The game has a list of these battles for each expansion, and a battle opens once the one before it
is won. The bot plays the next open one with the game's own auto-battle, and ends when the whole
list is won, or with `--wins N` once it has won N battles. A battle is done once it is won: its
tasks, which pay shop tickets, are left alone.

| It sees                             | It does                                                                       |
| ----------------------------------- | ----------------------------------------------------------------------------- |
| The battle menu, or its *Solo* page | Goes on to the list                                                           |
| The list                            | Scrolls down to the open battle and taps it. Without one, stops or *plays on* |
| A battle's page it didn't open      | Closes it: that battle may be won already                                     |
| A battle's page                     | Chooses the deck, switches *Auto* on, and taps *Batalhar!* once it is on      |
| A battle with *Auto* off            | Switches it on                                                                |
| The result's pages                  | Taps through them                                                             |

Whatever goes wrong is handled as in online matches. After a crash in a battle, the bot goes on with
it, and switches *Auto* on again.

An open battle shows its rewards in full colour. A locked one shows them pale, and a won one not at
all. If the end of the list shows no won battle either, the list hasn't loaded, or the user had
scrolled past the open one: the bot opens it again, from the top.

After a win the game shows the list again, and after a loss the page of the same battle, by itself.

**The deck.** The game tags some of the player's decks as *Recomendado* against each opponent. The
bot keeps the deck the page offers if it has the tag, and otherwise takes the first one that does.
After a loss it takes the next one with the tag, and after the last the first again. When none has
it, the bot keeps the deck it is offered. It chooses among the player's own decks, not the rental
ones. If a rental deck is offered, the game shows those for rent first, so the bot always taps
*Meus Baralhos* before it looks, twice, in case one tap gets lost.

With `--deck N` it plays the player's own deck with that number instead, tag or not, after a loss
too: it reads the number on the battle's page, and if it is another, looks for the deck among the
player's own and takes it. A rental deck has no number, so it is always replaced. If the bot doesn't
find the deck, going through them twice from the top, it stops and says so.

**Losses.** The list can't be played past a lost battle, so the bot tries again until it wins. With
`--losses N` it stops after N losses in a row.

**Playing on.** With `--wins N` the bot plays the last battle again once the whole list is won, until
it has won N in all, as in [the random battles](#what-it-does-in-solo-random-battles). That only pays
if an event says so: the one at the turn of 2027 gave nothing for a battle that was won before.

## What it does in solo random battles

```text
> ptcgp-auto random 1 --deck 3 --close
12:31:05  BlueStacks App Player 1, random battles, deck 3, until all rewards are won
12:34:40  #1 won   in 3 min
12:38:32  #2 lost  in 3 min
12:42:15  #3 won   in 3 min
12:42:31  all rewards are won
```

The game has four levels of these battles, all open from the start, each against a deck it draws. A
level pays for its first win, and then for points: those scored in all its battles together, lost
ones too. The bot plays the first level of the list that isn't finished, and ends when all are.

It is the bot of the step-up battles with another list. A battle's page, the battle, its result and
whatever goes wrong are the same, and it does the same there. What differs:

**The list.** A level is finished when it has both the tick, which it gets for its first win, and a
counter of rewards that is full, such as *2/2*. The tick alone isn't enough, since rewards for
points may be left, and nor is the counter, since lost battles can fill it. The bot goes through the
whole list twice before it says that all rewards are won, because one look can miss a level. While
neither a tick nor an unfinished level shows, the list hasn't loaded, and it waits.

**After a battle**, won or lost, the game shows the list for some 3 seconds and then opens the page
of the same level by itself. The bot waits for that page, up to 15 seconds, closes it, and looks at
the list again, because that level may be finished now.

**The deck.** The game recommends none, as it doesn't tell the opponent. `--deck N` works as in the
step-up battles. Without it the bot keeps the deck the page offers, which is the last one played or
chosen, after a loss too: against another opponent each time, one loss says little.

**Losses.** With `--losses N` it stops after N losses in a row, whatever their levels. Without it, it
goes on, as points of lost battles count too.

**Playing on.** An event can pay for these battles long after the game's own rewards are won: at the
turn of 2027, each win at *Expert* gave a promo pack for sure, and one at a lower level only by
chance. So with `--wins N` the bot doesn't stop when nothing is left to win, but plays the last level
of the list, *Expert*, again and again until it has won N battles in all. It still wins first what the
game itself pays for. As that level has nothing left to win, the bot doesn't look at the list after
each battle, but starts the next one on the page that the game opens by itself. It only goes by the
list again after a restart or when that page stays away, as another level's page may open then. The
packs are among the gifts, where [`collect`](#what-it-does-with-missions-and-gifts) opens them.

## What it does with missions and gifts

```text
> ptcgp-auto collect 1 --close
12:31:05  BlueStacks App Player 1, missions and gifts, until none is left
12:31:46  took the rewards of missions
12:32:18  took the gifts
12:32:31  registered new cards
12:32:46  sent thanks
12:33:31  nothing is left to collect
```

The bot completes all missions that are ready, takes their rewards, and then claims all gifts. What
it receives can complete other missions, so whenever it has received something, it looks at both
again. So it does after a restart, as somebody may have played meanwhile. It ends once neither has
shown anything new.

| It sees                                             | It does                                                                                                   |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| The home screen                                     | Opens the missions, and the gifts once no mission is left. After both, it stops                           |
| *Completar Tudo*, in a group of missions            | Taps it as long as it is lit: once to complete the missions, and again to take their rewards              |
| *Completar Tudo*, pale                              | Goes back to the list of missions                                                                         |
| The list of missions                                | Opens what has a *!*. Without one, it goes home                                                           |
| *Coleções Temáticas*, with a red dot on *Veja mais* | Opens the list of all expansions, there the series with a red dot, and scrolls down to the one with a *!* |
| *Resgatar Tudo*, lit                                | Taps it, which claims all gifts                                                                           |
| A box, such as *Itens obtidos*                      | Taps *OK*                                                                                                 |
| *Siga a linha para abrir*, on a pack                | Swipes along the line, which opens the pack                                                               |
| A card from that pack, with ▷▷ beside it            | Taps the card, until all were shown                                                                       |
| A card it received                                  | Taps on                                                                                                   |
| *Deslize a carta para cima*, or *as cartas*         | Swipes up, which registers all new cards of one expansion. The next expansion's may follow                |
| *Valeu!*                                            | Taps it. The game asks once for all friends who sent a card                                               |
| *Não há itens para resgatar.*                       | Goes home after 5 seconds: that question may still come                                                   |

Whatever goes wrong is handled as in online matches.

**Packs.** A mission can give a pack, which then is among the gifts. *Resgatar Tudo* opens it at once,
and the game goes on only after somebody has followed the line and seen every card. So the bot does
that, for these packs only. Packs of the same kind open together, ten at once for example, with one
line for all. The swipe goes on past the end of the line for a tenth of a second: if the finger is
gone sooner, the game can miss that it got there, and the packs close again. The bot taps the card
itself, because a tap beside it hides everything else, the ▷▷ too.

**New cards.** The game shows those of one expansion at a time, and a single swipe registers them
all. What it asks for depends on how many there are, *a carta* or *as cartas*, so the bot goes by the
picture of the card dex beside the words.

**The marks.** When the missions are opened from the home screen, the game shows the first group that
has something to collect, and otherwise the list. So the bot goes by the *!* only in a list that came
up that way. The list goes on below, but nothing marked can be there then.

A *!* can also mean mere news, with nothing to take. It is gone once somebody has looked and the
missions are opened again. But the themed collections have one *!* for all expansions, which can
each have news, and a tap can get lost. So the bot opens what has the same mark up to 5 times
without finding anything. If it is still there after that, the bot goes on and says in the end that
nothing is left to collect *except what the list of missions still marks*.

A mark hops every 3 seconds, and isn't found for a moment then. So the bot goes by its last two looks.
On a computer that takes about 3 seconds for each, both can miss it, and a reward may be left until
the next time. At about 1.5 seconds, that only makes a search among the expansions longer.

**Temporary missions.** An event adds a group of missions for some days, and can add a section for it
on top of the list. So the bot goes by nothing that an event changes. It knows the list by the bar
behind its first heading, whatever that says, a group by its button, and a box by its ribbon, as the
title can be another one: *Missão completada!*, when a mission itself gives something.

If the game still opens a page of missions that the bot doesn't know, the bot leaves it after 10
seconds, and opens the missions again. After 5 times it goes on with the gifts, and says in the end
that something is left. Until somebody has seen to those missions, the game keeps opening them first,
so the bot can't reach what is due further down the list.

**Slow computers.** After each tap the bot ignores its next look, which can still show the page from
before. The next page often has another button in the same place, such as the ✕ under the question
whether to send *Valeu!*, where a card had *Toque para continuar*.

## When a battle was interrupted

After a crash the game asks whether to go on with the battle. Both solo commands do, whichever solo
battle it was, and count it. An online match they go on with too, but without playing it.
`event` goes on with an online match, and gives up a solo battle. `collect` gives up either, as it
plays none.

If the game closed while it showed a pack or items it had just given, it says at the next start that
nothing was lost: *O jogo fechou enquanto você abria um pacote, mas as cartas foram recebidas com
sucesso*, for example. It can do so twice, for the cards and for the items, and does it again at every
start until somebody taps *OK*. So all commands do. What would have come after the pack is lost,
such as the question whether to send *Valeu!*

## When it restarts the game

Restarting gets past almost anything, but it takes a minute, so other things get their time first:

- A game that was just started gets 3 minutes to show something the bot knows, not 60 seconds.
- The 6 minutes without progress come on top of the wait. Progress is each step of a match: its
  start, turn zero, the battle, the turn it waits in and the result. With missions and gifts, it is
  each thing the bot takes, registers or sends thanks for, and each pack or mark it opens.
- A solo battle has no steps the bot can tell apart, and may last 50 turns, so it gets 30 minutes.
- The first restart comes at once. The next one comes a minute later at the earliest, then 2, 4 and
  so on. A match that gets further shows that all is well again, and the waits start over. So does
  anything that was collected.
- When the game closes and nothing of that has happened since the last restart, the bot closes
  BlueStacks, too, and opens it again. Crashes can come from BlueStacks itself: one night the game
  crashed at five of six battle loads, however often it was restarted, until BlueStacks was opened
  again. That takes longer, and the window comes up in front of all others, so the first restart
  leaves BlueStacks alone. So does a restart over a lost connection or a screen the bot doesn't know.
- When a start, a restart or a tap fails, the bot tells why and goes on. Without that, a lasting
  cause would keep it restarting without the user ever learning what to put right.

## When another device logs in

```text
> ptcgp-auto event 1 --resume-after 3
12:31:05  BlueStacks App Player 1, event, waits 70 s, until Ctrl+C, resumes 3 min after another login
12:32:10  #1 won   opponent quit during turn zero
12:34:24  #2 unknown  never saw the result
12:34:24  another device logged in, restarting in 3 min
12:41:12  #3 unknown  never saw the result
12:41:12  another device logged in, closing BlueStacks App Player 1
12:41:12  3 matches in 10 min: 1 won, 2 unknown
```

An account is open on one device at a time. When the player opens the game on another, or a website
such as Pokémon Zone logs in for them, the one on BlueStacks has to go: *Um login foi realizado em
um outro dispositivo. Encerrando o jogo.* It only says so once it next needs the server, as on its
home screen or after a battle, so a match or a battle is played to its end first. The message then
comes in place of the result, so the bot counts that one as *unknown*. Once the bot is back, it
plays a solo battle again if that is still open. A match counts as lost: the game says so when the
next one is sought, and the bot taps *OK*.

The player may want to play there, so the bot leaves the account alone: it says what happened, closes
BlueStacks, with or without `--close`, and ends with exit code 1, so that a command chained after it
doesn't take the account back.

With `--resume-after N` it waits N minutes instead, restarts the game, which takes the account back,
and goes on. That is for logins that are soon over, such as Pokémon Zone's. When the message comes
again within 10 minutes of that, somebody is playing there, and the bot ends after all.

If the game was already open when the bot started, the message can be about a login from before that.
Whoever starts the bot wants the account here, so until its own first login, match or battle, or the
first thing it collects, the bot restarts the game at once.

The bot can only go by the message. If the game crashes or hangs before it shows it, the restart takes
the account back, as any restart does.

## When it stops

Online matches: with Ctrl+C, after `--matches N`, or after `--wins N`, both counted from its start.
A match whose result it never saw counts as a match, not as a win. One that was over before it saw
any of it counts by its result, as long as it saw the game look for the opponent. With `--close`,
it also closes the BlueStacks instance once the number is reached.

Solo battles: with Ctrl+C, after `--losses N` in a row, and once all step-up battles or all rewards of
the random ones are won. With `--wins N` they stop after N wins, counted from the start, instead of
when nothing is left to win. `--close` works in all cases but the first. They also stop when there is
no deck with the number of `--deck`.

Missions and gifts: with Ctrl+C, or once nothing is left to collect. With `--close`, it also closes
the instance then.

All of them also stop [when another device logs in](#when-another-device-logs-in).

## How it reads the screen

It takes a screenshot through BlueStacks' debug bridge (adb) and compares a few small areas with
pictures of the buttons and titles it knows, each within 12 pixels of its usual place. A sign that
is there scores 0.80 or more out of 1; on 18,025 recorded screens, nothing else scored above 0.74. It
taps the middle of the picture it found, never a place it only assumes. The exceptions in online
matches are a question and a message, each known by its text and answered on a button of its own, and
the title screen, known by its logo.

The more moves the game lists under *Encerrar seu turno?*, the lower its *OK* is, so the bot looks for
it wherever one to four of them put it.

The step-up battles and the decks scroll, so their signs are looked for wherever they can be. The bot
scrolls by about half a screen at a time, slowly, because a quick swipe would skip some. It is at the
end when three scrolls in a row change nothing: one can get lost. It taps the battle beside the
reward it found and the deck below the tag, and opens the decks, and among them the player's own, by
tapping places it knows.

If all three get lost, the top of a list looks like its end. So before the bot plays the last battle
again and again, it checks that the last tick is lower than any at the top of a list, and otherwise
searches the list once more.

An event can lay a notice over the lower part of the random battles' list. Even at the end of the list
it hides the lower half of the last level's tick, flag and counter. It pulses, and what is behind it
comes and goes. So the bot only goes by what is above it. It leaves a level that is lower for another
look, and the notice out of the comparison that says whether the list has scrolled.

With missions and gifts, the bot taps some places that it knows only from their page: the button of
the missions on the home screen, the house in the bottom bar, the « and the ✕ below the missions and
the gifts, and, in the list of expansions, the tab of the next series. What has a *!* it taps a
little inside the corner that the mark is on. A box with items grows with them, from the middle of
the screen, so the height of its ribbon says where its *OK* is. When a mission gives a pack, a line
in the box says that it is among the gifts, and *OK* is just where an error has its own. So the bot
knows an error's by the edge of its dark box, too. A button that is out of use is pale, and the bot
tells it by its contrast.

A deck's number is white on any colour, so it is read by its digits' shapes alone, in two sizes: among
the decks and on a battle's page. Whether a level's counter is full needs no reading: the bot compares
the numbers on both sides of the stroke with each other.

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
would, without taking the keyboard or the mouse. (Opening one brings it to the front, as always.)
Sometimes BlueStacks asks with another box, which advertises games: that one it confirms too. Two
shorter ways do harm: shutting Android down makes BlueStacks report a crash, and
`BstkVMMgr controlvm` saves temporary settings that keep the instance from starting again.

## What it leaves alone

It plays no card itself after an online match's first Basic Pokémon, spends nothing and sends no friend
request. Only `collect` claims rewards and gifts, and it opens no pack but those among them.

## What it writes

In `%LOCALAPPDATA%\ptcgp-auto`:

- `matches.jsonl`, a line of JSON per match: its result, who went first, how long the opponent took
  in turn zero, and when they gave up. A solo battle's line has its result and how long it took. What
  `collect` takes isn't kept.
- `problems`, a folder with the last 50 screenshots from right before a restart. They show player
  names, so they never go into the repository.

## Languages

Only the game in Portuguese for now, on a 900x1600 screen. Whatever depends on the language, the
buttons' pictures and places, is in one folder per language, so that [adding a language](languages.md)
changes nothing else.
