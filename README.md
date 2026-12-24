<h1 align="center">musbox</h1>

<p align="center">
  <img src="docs/img/logo-square.svg" width="96" alt="Square logo">&nbsp;&nbsp;&nbsp;
  <img src="docs/img/logo-square-light.svg" width="96" alt="Square light logo">&nbsp;&nbsp;&nbsp;
  <img src="docs/img/logo-solar.svg" width="96" alt="Solar logo">
</p>

<h3 align="center">My labwc session for Mabox linux system: waybar, mbwl-menu, conky.</h3>

<h4 align="center">Beta: config files and hotkeys can change between releases.</h4>

Only tested on Mabox so far. The goal is to work on all Arch-based distros.
Created and developed with claude-code pro.

<p align="center">
  <a href="docs/img/screenshot.jpg"><img src="docs/img/screenshot.jpg" width="100%" alt="Desktop with the bar, the settings menu, conky panels and the audio visualizer"></a>
  <a href="docs/img/screenshot-2.jpg"><img src="docs/img/screenshot-2.jpg" width="49%" alt="Yellow theme with the bar button settings open"></a>
  <a href="docs/img/screenshot-3.jpg"><img src="docs/img/screenshot-3.jpg" width="49%" alt="Cyan theme with the default apps menu open"></a>
  <a href="docs/img/screenshot-4.jpg"><img src="docs/img/screenshot-4.jpg" width="49%" alt="Purple theme with the login screen style menu open"></a>
  <a href="docs/img/screenshot-5.jpg"><img src="docs/img/screenshot-5.jpg" width="49%" alt="Purple theme with the color profiles menu open and a different icon theme"></a>
</p>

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
