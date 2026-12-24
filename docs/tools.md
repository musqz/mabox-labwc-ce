# Tools

Tools live in `/usr/lib/musbox`, which the session puts in `PATH`.

| Tool | Does |
|---|---|
| `q-term-toggle [left\|right]` | Drop-down terminal (`F12`, `C-grave`) |
| `mbwl-tile` | Tile the windows you pick; `mbwl-tile --last N` |
| `screenrec-toggle` | Start or stop a screen recording (`S-W-r`) |
| `mbwl-displays` | `save` writes the current screen layout as a kanshi profile |
| `mbwl-exit` | Exit dialog: lock, logout, suspend, reboot, shutdown (`W-x`, power button in the bar) |
| `mbwl-shot` | Screenshot: `copy` or `save`, `area`, `screen` or `output`, `--delay N` (`Print` = screen, `S-Print` and `C-S-a` = area; saved, copied, click the notification to open in pix) |
| `mbwl-shots-interval` | Interval screenshots; `capture-stop` stops them (`W-S-x`) |
| `mbwl-gifmaker` | Make a GIF from a recording |
| `mbwl-convert` | Convert media with ffmpeg |
| `mbwl-ripper` | One or more videos, or a folder of videos, to AVIF frames (Settings → Tools → Ripper). Frames per second, skip start and end, black and white frame filter (also title cards on black or white), near-duplicate filter. A running job continues with the window closed; open Ripper again for progress and Stop. Frames go to `~/Pictures/ripper/<project>/avif`; the notification can add the project to the wallpapers (needs `notify-send.sh`) |
| `mbwl-session` | Save and start named sets of apps per workspace |
| `mbwl-sysreport` | System report with personal data removed; `mbwl-sysinfo` shows the overview |
| `mbwl-notes` | Scratch notes (`W-n`) |
| `mbwl-music` | Music menu on mpv (`W-m`, volume button in the bar): now playing, categories from `~/.config/musbox/music/yt_music_list.csv`, radio from `~/.config/pyradio/stations.csv`, playlists, favourites, recent, a station finder (radio-browser.info, by name or tag), playlist management (new, remove, move, delete), jump back and forward, play-on, a stream check for radio groups, sleep timer; the bar can show the playing title (`mbwl-bar music on`, `mbwl-bar set music_width=10-150`) and the track time (`mbwl-bar music_time on`). `play-url` plays the clipboard URL (`C-S-1`), `add` saves the playing track to Favourites (`C-S-2`) |
| `mbwl-bar set text=plain\|accent\|multi` | Bar text in the theme text color, the accent color or a color per module; follows the wallpaper colors (Bar → Text color) |
| `mbwl-bar preset` | Named sets of bar settings: `list`, `panel`, `save NAME`, `load NAME`, `rename OLD [NEW]`, `delete NAME`, `new` (asks for a name), `preview [NAME]` (screenshot of the bar). Stored in `~/.config/musbox/bar-presets/`; nine built-in looks ship with the session (Round capsules, Square icons, Transparent capsules, Flat blocks, Frame, Color blocks, Dock, Color text, Color islands; each sets width, floating and margin, not the edge). The last five use JetBrainsMono Nerd Font. `set font=`, `set border_color=theme\|text`, `set block_colors=theme\|multi`, `dividers on\|off`, `islands on\|off`. `mbwl-bar capsules on\|off`, `set capsule_radius=0-40`. `panel` opens the preset menu with a preview per preset (Bar → Bar presets) |
| `mbwl-capture` | Screenshot and recording menus (root menu, camera button in the bar: left = screenshot menu, middle = area screenshot, right = recording menu; red while recording or taking interval shots, and then any click stops it). Format, frame rate, audio, timer, interval shots, GIF size and folders are saved in `~/.config/musbox/capture.conf`. The menus show the newest screenshot or recording still as header (`mbwl-menucfg set header_capture=off` hides it) and thumbnails in the recent lists. `mbwl-bar capture on\|off` |
| `mbwl-bar caffeine on\|off` | Coffee button in the bar: while on, the screens stay on and the idle lock does not start |
| `mbwl-logo set square\|light\|solar\|custom` | Logo of the bar start button, settings panel and exit menu (Settings → Logo). `mbwl-logo add [FILE.svg]` uses your own SVG, `remove` deletes it, `path` prints the file in use |
| `mbwl-wallpaper slideshow on\|off` | A random wallpaper every interval (wallpaper menu, or Settings → Colors). `slideshow interval SECONDS` sets it, at least 5. Draws from the folder chosen under Folders. With Autotheming on the desktop colors change with every wallpaper |
| `mbwl-header NAME [--bars]` | Picture above the start menu, over the search field (the settings panel has one too): wallpaper with the menu name and the theme colors. The music menu gets a visualizer instead of a wallpaper. `mbwl-menucfg set header=thumb\|off` covers the start menu and settings; `header_NAME=off` hides it for one other menu |
| `~/.config/conky/musbox_*.conkyrc` | Sysinfo, info, logo and shortcuts conky; copied once, existing files are kept. Sysinfo starts unless you already have a `conky-sessionfile` |
| `mbwl-conky toggle` | Stop the conkies, or start the ones in `~/.config/conky/conky-sessionfile` (`W-c`) |
| `mbwl-conky manager` | Menu with every conky in `~/.config/conky`: click one to start or stop it (it is added to or removed from `conky-sessionfile`), plus Start the session, Reload all, Stop all and Open the folder (`W-A-c`). Existing configs: `mbwl-reset-wl rc` |
| `mbwl-conky recolor` | Give the conkies that follow the wallpaper its colors again (runs after every wallpaper change). Set per conky in right click → Colors → Follow the wallpaper (dark or light background); the choice is kept in `[conky_colors]` of `mbwl.conf` |
| `mbwl-conky pin` | Put the conkies of the session file on one monitor (`output` in `[conky]` of `mbwl.conf`, default the bar output); runs at login and after a restart. Existing configs: `mbwl-reset-wl autostart` |
| `mbwl-conky click right` | Right click on a conky: settings menu with the left click menu editor, position (a click on the screen, right, left, above or below another conky, or a screen corner or edge), transparency, borders, shadow, outline, font, colors (follow the wallpaper, desktop colors, palettes, own schemes, single colors), edit, reload and stop. A clock, logo or network conky also gets a submenu: clock (time and date format, seconds, date, size, fonts), logo (image, size, colors: foreground and background in the default orange or a picked color, reverse; for all logos), network (device). Sysinfo has Logo → Follow the logo conky, which shows the same image as the logo conky (`[conky_logo]` of `mbwl.conf`). `rightclick=off` in `[conky]` of `mbwl.conf` turns it off |
| `mbwl-conky click left` | Left click on a conky (`Client` binding in `rc.xml`): its menu from `~/.config/conky/menuscripts` (executable `NAME`, else `NAME.csv`; one line runs it; NAME is the config name without `.conkyrc` and `_mb...`). `leftclick=off` in `[conky]` of `mbwl.conf` turns it off. Existing configs: `mbwl-reset-wl rc` |
| `mbwl-keys` | Hotkey list as a menu csv (`W-k`) |
| `mbwl-reset-wl` | Compare or reset the session config |
| `mbwl-powercfg` | Idle settings: `status`, `set KEY=VALUE`, `toggle screen\|lock\|hide`, `start` (swayidle and the pointer hider; runs at login) |
| `mbwl-screen-off`, `mbwl-screen-on` | Turn monitors off over DDC/CI |

Capture folders: `~/.config/musbox/capture.conf`.
