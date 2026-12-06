<h1 align="center">mabox-labwc-ce</h1>

<h3 align="center">Labwc session for Mabox Linux Community Edition: sfwbar, jgmenu, conky.</h3>

<h4 align="center">Work in progress: features, keys and docs change.</h4>

## Install

Needs Mabox Linux with the Mabox labwc packages (`mabox-labwc-files`, `mabox-scripts-labwc`).

```sh
git clone https://github.com/musqz/mabox-labwc-ce
cd mabox-labwc-ce
./install.sh
```

- Installs the missing packages and builds `mabox-ce-common` (from `../mabox-ce-common`) and `mabox-labwc-ce`.
- Pick *Mabox Labwc CE* at the login screen.
- Config lives in `~/.config/mabox-labwc-ce/`. Other sessions are not touched.
- `./install.sh --uninstall` removes the packages the script installed.

## What it adds

- Bar: sfwbar with the Mabox config. Widgets: conky from `~/.config/conky`.
- Menus: jgmenu for the launcher (`W-space`), hotkey list (`W-k`), control menu (`W-s`), places (`W-p`) and exit (`W-x`).
- Hotkeys: Mabox labwc binds plus window snapping, workspaces, capture and jump keys. List: `lists/keys.csv`.
- Tools in `lib/scripts/`, run as `mabox-ce <tool>`: `mb-tile`, `screenrec-toggle`, `mb-shots-interval`, `mb-gifmaker`, `mb-convert`, `mb-session`, `mb-sysreport` and more.
- Lock, wallpaper, screenshots and updates use the Mabox tools: `swaylock`, `mb-wall`, `labshot`, `mabox-checkupdates`.

## Config

- `mabox-ce mb-reset-wl` lists the differences with the package defaults; `mabox-ce mb-reset-wl <item>` resets one.
- Personal autostart lines go in `~/.config/mabox-labwc-ce/autostart.local`.
- Capture folders: `~/.config/mabox/mb-capture.conf` with `shot_dir=`, `rec_dir=`, `iv_dir=`, `gif_dir=`.

## Tests

```sh
tests/keys.sh      # keys.csv and rc.xml list the same keys
tests/session.sh   # mb-session with stubbed wlrctl and wtype
```
