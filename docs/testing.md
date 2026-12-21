# VM test list

## Prepare
- Use a Manjaro VM with 3D acceleration (virtio-gpu); labwc needs a GPU renderer.
- Take a snapshot.
- Update the VM: `sudo pacman -Syu`.
- Missing package in the Manjaro repos: install it from the AUR with `yay -S <name>`.
- Shared VM with the Noctalia session: `yay -S libjxl-0.12` (Noctalia needs `libjxl.so.0.12`; Manjaro is older than Arch).

## Install
```sh
git clone https://github.com/musqz/mabox-labwc-ce
cd mabox-labwc-ce
./install.sh
```
- `command -v mabox-labwc-ce mbwl-menu` prints both paths.
- Log out. Pick *Mabox Labwc CE* at the login screen.

## Check
Tick each line; note the error text when one fails.

Start
- [ ] The session starts and `~/.config/mabox-labwc-ce/` exists.
- [ ] The bar shows: menu button, workspaces, running apps, monitor graphs, tray, clock.
- [ ] `W-Return` opens kitty in the session colors.

Menus
- [ ] `W-space` opens the main menu; Applications lists categories; typing searches.
- [ ] Right click on the desktop opens the main menu.
- [ ] `W-x` opens the exit menu; Lock screen and Logout work.
- [ ] `W-k` lists the hotkeys.

Settings (`W-s`)
- [ ] Toggles flip: running apps, workspaces, monitor graphs, equalizer, do not disturb.
- [ ] Bar: top/bottom, height, width, text size, opacity, rounding, reset.
- [ ] Colors: a profile recolors the titlebar, bar, menu and a new terminal window.
- [ ] Pick wallpaper: thumbnails show; picking one sets it and recolors.
- [ ] Save screen layout writes `~/.config/kanshi/config`.

Tools
- [ ] `Print` saves a screenshot to `~/Pictures/screenshots`; `C-S-a` copies an area.
- [ ] `notify-send test` shows a swaync notification with a close button on hover; do not disturb hides it; W-s > Notifications changes time, position and width.
- [ ] `mbwl-updates check` counts repo, AUR and Flatpak updates and sends one notification per new count; W-s > Updates lists them and starts the upgrade in a terminal; `Never show` turns the notification off.
- [ ] W-s > Bar > Look > Buttons switches the capture, updates and power buttons between glyphs in the bar colors and theme icons; a palette change recolors the glyphs.
- [ ] Every menu except the start menu and its apps shows glyphs in the menu colors; the start menu keeps the icon theme (W-s > Menu settings > Icon theme).
- [ ] W-s > Menu settings > Shape and size > Line between groups changes the line of a plain separator; Separator title moves the title left, centered or right in its bar.
- [ ] W-s > Menu settings > Where menus open: the settings panel and the exit menu open top middle against the bar by default; Middle of the screen and At the mouse move them. The start menu (right click on the desktop) opens at the mouse by default. Other menus (music, hotkeys, wallpaper) open in the middle by default.
- [ ] `W-l` locks with the session colors; the password unlocks.
- [ ] Idle for 5 minutes locks the screen.
- [ ] `mbwl-sysreport overview` runs.

## Report
- `mbwl-sysreport overview` output.
- The `labwc` log of the session.
- Screenshot of the bar and the settings panel.

## Remove
```sh
./install.sh --uninstall
```
- Restore the snapshot for the next run.
