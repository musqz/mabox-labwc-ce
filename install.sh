#!/usr/bin/env bash
# Install the packages musbox needs, then build and install musbox itself.
# Already installed packages are skipped; musbox is rebuilt on every run.
# --uninstall removes the packages this script installed.
# --save-config backs up ~/.config/musbox.
# --reset-config backs it up, then replaces it with the defaults of this repo.
set -euo pipefail

dir=$(dirname "$(readlink -f "$0")")
state="${XDG_DATA_HOME:-$HOME/.local/share}/musbox/installed"
conf="$HOME/.config/musbox"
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
        cp -r "$dir/configs/musbox/." "$conf/"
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
need=() missing=()
for p in "${repo[@]}"; do
    pacman -Qq "$p" >/dev/null 2>&1 && continue
    # one unknown name would abort the whole pacman -S
    if pacman -Si "$p" >/dev/null 2>&1; then need+=("$p"); else missing+=("$p"); fi
done
(( ${#missing[@]} == 0 )) || echo "Not in your repos: ${missing[*]}"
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

# Packages outside the Arch repos, built from git or the AUR if pacman did not install them: NAME URL PKGBUILD-DIR.
# fittsmon-wl-gui depends on fittsmon, so keep that order.
while read -r name url sub <&3; do
    pacman -T "$name" >/dev/null 2>&1 && continue  # also true for a -bin or -git variant
    t=$(mktemp -d); tmps+=("$t")
    echo "Building $name"
    if git clone -q --depth 1 "$url" "$t/src" && (cd "$t/src/$sub" && makepkg -rsi); then
        echo "$name" >> "$state"
    else
        missing+=("$name")
    fi
done 3<<'EOF'
wlrctl https://aur.archlinux.org/wlrctl.git .
gmrun https://aur.archlinux.org/gmrun.git .
skippy-wl https://github.com/musqz/skippy-wl.git packaging
fittsmon https://github.com/musqz/fittsmon.git packaging
fittsmon-wl-gui https://github.com/musqz/fittsmon-wl-gui.git packaging
tabdock https://github.com/musqz/tabdock.git packaging
jumpapp-ng https://aur.archlinux.org/jumpapp-ng.git .
EOF
# drop the names a build has provided since
(( ${#missing[@]} == 0 )) || mapfile -t missing < <(pacman -T "${missing[@]}" | sort -u)

new=; pacman -Qq musbox >/dev/null 2>&1 || new=1
build_pkg musbox "$dir"
[[ -z $new ]] || echo musbox >> "$state"
pkgver=$(pacman -Q musbox | cut -d' ' -f2)
pkgver=${pkgver%-*}

command -v musbox >/dev/null || { echo "musbox is not in PATH" >&2; exit 1; }
echo
echo "Installed musbox $pkgver."
(( ${#missing[@]} == 0 )) || echo "[todo] not installed: ${missing[*]}"
[[ -f /usr/share/wayland-sessions/musbox.desktop ]] && echo "[todo] pick \"Musbox\" at the login screen"
command -v kanshi >/dev/null && [[ ! -f $HOME/.config/kanshi/config ]] && echo "[todo] kanshi needs ~/.config/kanshi/config (optional)"
echo "[todo] log out and back in"
