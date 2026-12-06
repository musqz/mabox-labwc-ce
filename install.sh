#!/usr/bin/env bash
# Install the packages mabox-labwc-ce needs, then build and install mabox-labwc-ce itself.
# Already installed packages are skipped; mabox-labwc-ce is rebuilt on every run, and mabox-ce-common too when ../mabox-ce-common exists.
# --uninstall removes the packages this script installed.
# --save-config backs up ~/.config/mabox-labwc-ce.
# --reset-config backs it up, then replaces it with the defaults of this repo.
set -euo pipefail

dir=$(dirname "$(readlink -f "$0")")
state="${XDG_DATA_HOME:-$HOME/.local/share}/mabox-labwc-ce/installed"
conf="$HOME/.config/mabox-labwc-ce"
SUDO=${SUDO-sudo}

backup_config() {
    [[ -d $conf ]] || return 0
    local b
    b="$conf.${1:-bak}-$(date +%Y%m%d-%H%M%S)"
    cp -a "$conf" "$b" || { rm -rf "$b"; echo "Backup of $conf failed; nothing changed." >&2; exit 1; }
    echo "Backup: $b"
}

case ${1:-} in
    "") ;;
    --save-config)
        [[ -d $conf ]] || { echo "Nothing to save." >&2; exit 1; }
        backup_config save
        exit 0 ;;
    --reset-config)
        backup_config
        rm -rf "$conf"
        mkdir -p "$conf"
        cp -r "$dir/configs/mabox-labwc-ce/." "$conf/"
        chmod 755 "$conf/autostart"
        labwc --reconfigure >/dev/null 2>&1 || true
        echo "Config reset from $dir/configs. Log out and back in to apply it all."
        exit 0 ;;
    --uninstall)
        [[ -s $state ]] || { echo "Nothing recorded in $state"; exit 0; }
        mapfile -t pkgs < <(while read -r p; do pacman -Qq "$p" 2>/dev/null; done < "$state")
        (( ${#pkgs[@]} )) && $SUDO pacman -Rns "${pkgs[@]}"
        rm -f "$state"
        echo "Removed: ${pkgs[*]:-nothing}"
        exit 0 ;;
    *) echo "usage: ${0##*/} [--uninstall|--reset-config|--save-config]" >&2; exit 2 ;;
esac

mkdir -p "$(dirname "$state")"
mapfile -t repo < <(grep -v '^\s*\(#\|$\)' "$dir/lists/pacman.txt")
need=()
for p in "${repo[@]}"; do pacman -Qq "$p" >/dev/null 2>&1 || need+=("$p"); done
if (( ${#need[@]} )); then
    echo "Installing: ${need[*]}"
    $SUDO pacman -S --needed "${need[@]}"
    printf '%s\n' "${need[@]}" >> "$state"
fi

tmps=()
trap 'rm -rf "${tmps[@]}"' EXIT
# build_pkg NAME SRCDIR: build SRCDIR/packaging/PKGBUILD from a tarball of SRCDIR and install it.
build_pkg() {
    local name=$1 src=$2 ver t
    ver=$(sed -n 's/^pkgver=//p' "$src/packaging/PKGBUILD")
    [[ $ver =~ ^[0-9A-Za-z._+-]+$ ]] || { echo "cannot read pkgver from $src/packaging/PKGBUILD" >&2; exit 1; }
    t=$(mktemp -d); tmps+=("$t")
    echo "Building $name $ver"
    tar -C "$src" --exclude-vcs --exclude=./packaging/src --exclude=./packaging/pkg --exclude='*.pkg.tar.*' \
        --exclude='*.tar.gz' --exclude=CLAUDE.md --exclude=claude.md --exclude=./_site \
        --transform "s,^\.,$name-$ver," -czf "$t/$name-$ver.tar.gz" .
    cp "$src/packaging/PKGBUILD" "$t/"
    cp "$src"/packaging/*.install "$t/" 2>/dev/null || true
    (cd "$t" && makepkg -fsi --skipchecksums)
}

common=$dir/../mabox-ce-common
if [[ -d $common ]]; then
    build_pkg mabox-ce-common "$common"
elif ! pacman -Qq mabox-ce-common >/dev/null 2>&1; then
    echo "mabox-ce-common is missing: git clone https://github.com/musqz/mabox-ce-common \"$common\"" >&2
    exit 1
fi
new=; pacman -Qq mabox-labwc-ce >/dev/null 2>&1 || new=1
build_pkg mabox-labwc-ce "$dir"
[[ -z $new ]] || echo mabox-labwc-ce >> "$state"
pkgver=$(pacman -Q mabox-labwc-ce | cut -d' ' -f2)
pkgver=${pkgver%-*}

command -v mabox-labwc-ce >/dev/null || { echo "mabox-labwc-ce is not in PATH" >&2; exit 1; }
echo
echo "Installed mabox-labwc-ce $pkgver."
[[ -f /usr/share/wayland-sessions/mabox-labwc-ce.desktop ]] && echo "[todo] pick \"Mabox Labwc CE\" at the login screen"
command -v kanshi >/dev/null && [[ ! -f $HOME/.config/kanshi/config ]] && echo "[todo] kanshi needs ~/.config/kanshi/config (optional)"
echo "[todo] log out and back in"
