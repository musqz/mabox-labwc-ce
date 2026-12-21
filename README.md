<h1 align="center">mabox-labwc-ce</h1>

<h3 align="center">Labwc session for Mabox Linux Community Edition: waybar, mbwl-menu, conky.</h3>

<h4 align="center">Beta: config files and hotkeys can change between releases. Test list: <a href="docs/testing.md">docs/testing.md</a>.</h4>

For now only tested and build on Mabox system. The goal is to make it compatible with all arch based distro's.
Created and developed with claude-code pro.

## Install

```sh
git clone https://github.com/musqz/mabox-labwc-ce
cd mabox-labwc-ce
./install.sh

# or

cd packaging
makepkg -si

```

- `./install.sh` Installs the missing packages and `mabox-labwc-ce`.
- Pick *Mabox Labwc CE* at the login screen.
- Config lives in `~/.config/mabox-labwc-ce/`. Other sessions are not touched.
- `./install.sh --uninstall` removes the packages the script installed.

## Config

- The config is copied to `~/.config/mabox-labwc-ce/` on the first start only; an update does not change it.
- `mbwl-reset-wl` lists the differences with the package defaults; `mbwl-reset-wl <item>` resets one.
- Personal autostart lines go in `~/.config/mabox-labwc-ce/autostart.local`.
- Capture folders: `~/.config/mabox/mb-capture.conf` with `shot_dir=`, `rec_dir=`, `iv_dir=`, `gif_dir=`.
