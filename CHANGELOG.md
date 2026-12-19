# Changelog

## Unreleased
- Add `mbwl-wallpaper menu`: random, pick by folder, favorites from `~/.config/mabox/wp_fav.csv`, folders and an autotheming switch.
- Split wallpaper folders into pages of 40 images; set `page_size` in `wallpaper.conf` to change it.
- Keep the wallpaper and the colors when `~/.config/mabox-labwc-ce/autotheme` says `off`.
- Add `mbwl-menu --max-height`, open `^pipe()` submenus on demand and stop centered menus from jumping.
- Add a wallpaper thumbnail button to the bar (`mbwl-bar wallpaper`): left click, right click and scroll run an action set in `wallpaper.conf`.
- Show the wallpaper button by default, keep the image ratio and draw a frame; set its color with `bar_border` in `wallpaper.conf`.
- Open the wallpaper menu from the bar button at the pointer.
- Add "Remove all" to the wallpaper favorites, ask for confirmation and show thumbnails in the remove list.
- Give the workspace and running-app buttons the bar height.
- Store bar and wallpaper settings in `~/.config/mabox-labwc-ce/mbwl.conf` (`[bar]`, `[wallpaper]`); `bar.conf` and `wallpaper.conf` are still read.
- Add bar settings `icon_theme`, `layer`, `task_text`, `task_width`, `clock_format`, `border_width`, `widget_spacing` and `autohide` (`mbwl-bar set KEY=VALUE`).
- Round the bar corners and give the end buttons the bar color.
- Cap the bar opacity at 0.99 when `radius` is above 0, so the rounded corners stay transparent.
- Fall back to the default for `nan`, `inf` and negative bar numbers in `mbwl.conf`.
- Add a wallpaper source: click a folder under Folders to make `random` and the bar button use only that folder (`mbwl-wallpaper dir use [DIR]`, `source` under `[wallpaper]`).
- Close a menu flyout when the pointer moves over plain rows below it.

## 0.2.0beta1 - 2026-12-19
- Run without `mabox-ce-common`, `mabox-labwc-files` and `mabox-scripts-labwc`; tools are called by name and are named `mbwl-*`.
- Add `mbwl-menu`, a Wayland menu that reads jgmenu csv: submenus, search, app categories from `.desktop` files, `^pipe()` and `^term()`, `mbwl-menurc` for sizes and colors.
- Add the settings panel (`W-s`, `mbwl-settings`): bar, colors, menus, autostart, keyboard and system, with toggles for running apps, workspaces, monitor graphs, equalizer and do not disturb.
- Add an sfwbar bar in the style of the Mabox tint2 panel: menu button, workspaces, running apps, tray and clock. Running apps and workspaces are on by default.
- Add `mbwl-bar` for quick bar settings: position, width, height, icon and text size, rounding and opacity.
- Add `mbwl-hwmon` for CPU, memory, swap, network and disk graphs in the bar, switchable one by one.
- Add `mbwl-colors`: derive the desktop colors from a wallpaper or a palette (labwc theme, bar, menu, foot, mako, swaylock) and reload.
- Add `mbwl-wallpaper`, a wallpaper picker with thumbnails, and `mbwl-term` and `mbwl-lock` that follow the colors.
- Add `mbwl-shot` for screenshots (`Print`, `S-Print`, `C-S-a`) and a Screenshot submenu in the main menu.
- Add `mbwl-displays save` to store the screen layout as a kanshi profile; kanshi starts only when a config exists.
- Open the main menu with a right click on the desktop; the left click no longer opens the labwc menu.
- Add `LICENSE` (GPL-3.0-or-later), `tests/lint.sh` and a CI workflow.
- Open submenus as flyouts next to the parent menu: hover or `Right` opens, `Left` or `Escape` closes.
- Fix the selected menu row text being hard to read under some GTK themes; the accent text color is picked by contrast.
- Remove `mabox-snapshot` and `mabox-persistence-usb` from the package list.
- Mark the release as beta (`0.2.0beta1`).
- Open the menu at the mouse pointer with `mbwl-menu --at-pointer`; the right click on the desktop uses it.
- Add side panels: `mbwl-menu --side left|right`, `C-W-Left` (settings) and `C-W-Right` (places and tools).
- Add a wallpaper thumbnail, the profile name and a color strip at the top of the settings panel.
- Add launcher buttons (`launchers.csv`) and a power button to the bar; `mbwl-bar launchers|power on|off` and `mbwl-bar reload`.
- Add `mbwl-exit` for the exit dialog.
- Middle click on the desktop lists the open windows (untested).
- Make bar items fill the full bar height.
- Start the conkies 3 s after login so the first one no longer stays a small box in the middle of the screen; existing configs need `mbwl-reset-wl autostart`.
- Start the bar and conkies after kanshi has placed the outputs; `mbwl-bar set output=NAME` picks the bar monitor.
- Open and close menu flyouts on pointer hover; a click on an open submenu closes it.
