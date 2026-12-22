<h1 align="center">musbox</h1>

<p align="center">
  <img src="docs/img/logo-square.svg" width="96" alt="Square logo">&nbsp;&nbsp;&nbsp;
  <img src="docs/img/logo-square-light.svg" width="96" alt="Square light logo">&nbsp;&nbsp;&nbsp;
  <img src="docs/img/logo-solar.svg" width="96" alt="Solar logo">
</p>

<h3 align="center">My labwc session for Arch-based systems, inspired by Mabox: waybar, mbwl-menu, conky.</h3>

<h4 align="center">Beta: config files and hotkeys can change between releases. Test list: <a href="docs/testing.md">docs/testing.md</a>.</h4>

Only tested on Mabox so far. The goal is to work on all Arch-based distros.
Created and developed with claude-code pro.

<table>
  <tr>
    <td width="50%"><a href="docs/img/screenshot.jpg"><img src="docs/img/screenshot.jpg" width="100%" alt="Desktop with the bar, the exit menu, the logo conky and the audio visualizer"></a></td>
    <td width="50%"><a href="docs/img/screenshot-music.jpg"><img src="docs/img/screenshot-music.jpg" width="100%" alt="The music menu with the visualizer, conky panels and a green wallpaper"></a></td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/img/screenshot-blue.jpg"><img src="docs/img/screenshot-blue.jpg" width="100%" alt="Blue wallpaper colors with the settings menu"></a></td>
    <td width="50%"><a href="docs/img/screenshot-green.jpg"><img src="docs/img/screenshot-green.jpg" width="100%" alt="Green wallpaper colors with the updates menu"></a></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><a href="docs/img/screenshot-wallpaper.jpg"><img src="docs/img/screenshot-wallpaper.jpg" width="50%" alt="The wallpaper menu with folders and thumbnails"></a></td>
  </tr>
</table>

## Install

```sh
git clone https://github.com/musqz/musbox
cd musbox
./install.sh

# or

cd packaging
makepkg -si

```

- `./install.sh` Installs the missing packages and `musbox`; builds `skippy-wl`, `tabdock`, `jumpapp-ng`, `fittsmon` and `fittsmon-wl-gui` from git, and `wlrctl` and `gmrun` from the AUR if your repos lack them.
- Pick *Musbox* at the login screen.
- Config lives in `~/.config/musbox/`. Other sessions are not touched.
- `./install.sh --uninstall` removes the packages the script installed.

## Config

- The config is copied to `~/.config/musbox/` on the first start only; an update does not change it.
- `mbwl-reset-wl` lists the differences with the package defaults; `mbwl-reset-wl <item>` resets one.
- Personal autostart lines go in `~/.config/musbox/autostart.local`.
- Capture folders: `~/.config/musbox/capture.conf` with `shot_dir=`, `rec_dir=`, `iv_dir=`, `gif_dir=`.
