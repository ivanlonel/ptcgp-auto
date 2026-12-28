# Adding a language

The bot knows the game by small pictures of its buttons and titles. Each language has a folder of them in `src/ptcgp_auto/languages`, named after the language (`pt-BR`). The icons all languages share are in `common`.

1. Set the game to the language, on a BlueStacks instance of 900x1600 with the debug bridge on (*Settings → Advanced → Android Debug Bridge*).

1. Make a folder `screenshots`, which Git ignores: whole screenshots show player names and support IDs. Fill it with the screens whose names you see in `tests/ptcgp_auto/screens/pt-BR`. Not all are needed, but every button and title has to be on at least one. `HD-Adb.exe` is in BlueStacks' own folder; the instance's port is on the same settings page:

   ```text
   HD-Adb.exe -P 5038 connect 127.0.0.1:5555
   HD-Adb.exe -P 5038 -s 127.0.0.1:5555 shell screencap -p /sdcard/screen.png
   HD-Adb.exe -P 5038 -s 127.0.0.1:5555 pull /sdcard/screen.png screenshots/thanks.png
   ```

1. Cut the same pictures out as the `pt-BR` folder has, with the same file names, and write the place of each one's top left corner in `signs.toml`. Cut close around the text, and leave out what moves, changes or shines through beside it, unless the comment in `pt-BR/signs.toml` says that it belongs to the picture. A sign that scrolls, or moves, has the corners of the area it can be in, `at` and `until`, instead: keep those. The comments in `pt-BR/signs.toml` quote what each one shows.

1. Blank each screenshot but for the signs the bot now finds on it, and check that the ones the script names are the ones you see:

   ```text
   uv run python scripts/blank_screenshot.py screenshots/thanks.png tests/ptcgp_auto/screens/en/thanks.png en
   ```

1. Run the tests. They compare every language's screens with the same list of signs.
