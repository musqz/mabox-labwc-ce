<h1 align="center">mabox-labwc-ce</h1>

<h3 align="center">Labwc session for Mabox Linux Community Edition: waybar, mbwl-menu, conky.</h3>

<h4 align="center">Beta: config files and hotkeys can change between releases. Test list: <a href="docs/testing.md">docs/testing.md</a>.</h4>

## Install

Needs Arch, Manjaro or Mabox with pacman.

```sh
git clone https://github.com/musqz/mabox-labwc-ce
cd mabox-labwc-ce
./install.sh
```

- Installs the missing packages and `mabox-labwc-ce`.
- Pick *Mabox Labwc CE* at the login screen.
- Config lives in `~/.config/mabox-labwc-ce/`. Other sessions are not touched.
- `./install.sh --uninstall` removes the packages the script installed.

## What it adds

- Bar: waybar, laid out like the Mabox tint2 panel. Widgets: conky from `~/.config/conky`.
- Bar: the running-apps list (taskbar) and the workspace switcher are on by default. `mbwl-bar taskbar off`, `mbwl-bar pager off`. The bar also has launcher buttons (terminal, browser, file manager; edit `~/.config/mabox-labwc-ce/launchers.csv`, then `mbwl-bar reload`) and a power button: `mbwl-bar launchers off`, `mbwl-bar power off`.
- Screens: arrange them with Settings > System > Displays, then Save screen layout. kanshi restores the layout when monitors change (`mbwl-displays save`).
- Settings panel (`W-s`): bar, colors, menus, autostart, keyboard and system, with quick toggles on top.
- Bar quick settings: `mbwl-bar set thickness=40 font_scale=1.2 scale=1.2 width=90 edge=bottom radius=8 opacity=0.9`, `mbwl-bar floating off` (no gap to the screen edge), `mbwl-bar reset`.
- Cava settings (`W-A-v`, Settings > Cava): layer, size, bars or waves, a shader window, desktop colors, a cava theme or an own gradient (color dialog or a click on the screen), bar width and spacing, framerate, noise. `mbwl-cavacfg status|set|follow|theme|color`. The visualizer in the menu headers uses the same colors.
- Monitor: cpu, memory, swap, net and disk graphs in the bar. `mbwl-hwmon status|on|off|toggle|set cpu mem net`.
- Menus: `mbwl-menu` (jgmenu csv, native Wayland) for the launcher (`W-space`), hotkey list (`W-k`), settings panel (`W-s`), places (`W-p`) and exit (`W-x`).
- Clipboard history: `W-S-v` or `mbwl-clip` lists what `cliphist` stored; picking an entry copies it again. Images show a thumbnail and an *Open image* line that starts the default viewer (`xdg-open`).
- Workspaces: label style in Settings → Bar → More (or `mbwl-bar set pager_label=icon|name|dot`). Add or remove: `mbwl-workspaces add|remove`. Name and icon: `mbwl-workspaces rename 2 Web`, `mbwl-workspaces icon 2 ⊕`; Settings → Bar → More → Workspace icons offers seven plain-text symbols that follow the bar colors.
- Clock: hover shows the date, click opens `mbwl-cal` (second click closes it) or another app: `mbwl-bar set clock_command=rencal`. Right click on the clock opens its settings at the pointer. Format, font and size: Settings → Bar → Clock (or right click), or `mbwl-bar set 'clock_format=%a %H:%M' clock_font=Digital-7 clock_size=22`. Calendar popup: `font_size` (8-40) and `week_numbers` (true|false) under `[cal]` in `mbwl.conf`; colors follow the session.
- System tray: `mbwl-bar tray on|off`, `mbwl-bar set tray_icon_size=28` (the icon size is separate from the app icons); also in Settings → Bar. `nm-applet` starts with the session when installed. With `cliphist` installed the session stores the clipboard history, passwords included; uninstall `cliphist` to stop it.
- Menu look: `mbwl-menucfg set font_size=14 icon_size=0 menu_border=0 frame_color=accent`, `mbwl-menucfg profile NAME` (a color profile; `profile follow` returns to the desktop colors); also in Settings → Menu settings (fonts, title font, icon theme, search field, applications submenu, side panel size, favorites, resets). Stored under `[menu]` in `mbwl.conf`, `mbwl-menucfg reset` clears it.
- Volume keys: `mbwl-volume up|down|mute` set the default output with `wpctl` and show the level in a `wob` bar in the desktop colors. `wob` starts with the session when installed; without it the level shows as a notification.
- Volume bar position: Settings → System → Volume bar position, or `mbwl-volume position top|center|bottom|top-left|top-right|bottom-left|bottom-right`.
- Volume button in the bar: scroll changes the volume, middle click mutes, click opens the music menu (`mbwl-music`, also on `W-m`), right click opens `pavucontrol`; the equalizer is under Tools in the music menu. Switch it with `mbwl-bar volume on|off`.
- Hotkeys: Mabox labwc binds plus window snapping, workspaces, capture and jump keys. List: `lists/keys.csv`.
- Tools in `lib/scripts/`, `mbwl-tile`, `screenrec-toggle`, `mbwl-shots-interval`, `mbwl-gifmaker`, `mbwl-convert`, `mbwl-session`, `mbwl-sysreport` and more.
- Wallpaper: `mbwl-wallpaper` shows thumbnails; picking one sets it and recolors the desktop.
- `mbwl-wallpaper menu`: random, pick, favorites (`~/.config/mabox/wp_fav.csv`), folders, autotheming on/off.
  A folder with more than 40 images is split into pages; set `page_size = N` under `[wallpaper]` in `~/.config/mabox-labwc-ce/mbwl.conf` to change it.
  `mbwl-bar` rewrites `mbwl.conf` and drops comments.
  Folders: click a folder to make it the source of `random` (marked `*`), or *All folders* to use every folder. Same as `mbwl-wallpaper dir use [DIR]`.
- Bar button with the wallpaper thumbnail: `mbwl-bar wallpaper on`. Left click, right click and scroll run `random`, `favorite`, `picker`, `menu` or `none`; set `bar_left`, `bar_right`, `bar_up`, `bar_down` under `[wallpaper]` in `mbwl.conf` (defaults: random, menu, none, none). The frame color is `bar_border` (default `white`); run `mbwl-wallpaper icon` after changing it.
- Updates: `mbwl-updates` counts pacman, AUR, Flatpak, Snap, npm and pipx updates, notifies, and starts the upgrade and the mirror update in a terminal (W-s > Updates, bar button).
- Colorize (Settings → Colors → Colorize): color profiles shared by the tools. Make one from a palette, the current colors or color by color, then pick per tool (menu, bar, cava, conky, PyRadio) a profile or the desktop colors. `mbwl-profile list|save|from-pal|from-wall|pick|use|colors`. PyRadio: pick the theme `mbcolors` once.
- Wallpaper color style: Settings → Colors → Colors from the wallpaper (Calm, Vibrant, Muted, Monochrome, Contrast) or `mbwl-colors style vibrant`; the style applies to every wallpaper after it.
- Colors: `mbwl-colors wall <image>` or `mbwl-colors pal <name>` recolors labwc, bar, menu, terminal (`mbwl-term`), notifications (swaync) and lock screen (`mbwl-lock`).
- Screenshots: `mbwl-shot copy|save area|screen|output` (grim, slurp). Lock: `mbwl-lock` (swaylock). Wallpaper: `mbwl-wallpaper`.

## Config

- The config is copied to `~/.config/mabox-labwc-ce/` on the first start only; an update does not change it.
- `mbwl-reset-wl` lists the differences with the package defaults; `mbwl-reset-wl <item>` resets one.
- Personal autostart lines go in `~/.config/mabox-labwc-ce/autostart.local`.
- Capture folders: `~/.config/mabox/mb-capture.conf` with `shot_dir=`, `rec_dir=`, `iv_dir=`, `gif_dir=`.

## Tests

```sh
tests/keys.sh      # keys.csv and rc.xml list the same keys
tests/session.sh   # mbwl-session with stubbed wlrctl and wtype
```
