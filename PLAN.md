# Werkplan — musbox

## Doel
Mabox Openbox (jgmenu + tint2) nabouwen op labwc/Wayland. Hoofdcriterium: een desktop-screenshot van Mabox Openbox en een van musbox zien er bijna hetzelfde uit en werken bijna hetzelfde.

- tint2-vervanger: bar met dezelfde indeling, kleuren en gedrag (waybar, zie Beslissingen). tint2 zelf draait niet native op Wayland.
- Menu: eigen Wayland-native menu (layer-shell, geen X11, geen jgmenu-binary). Leest bestaande jgmenu-CSV en een `jgmenurc`-achtige config, ook voor zijpanelen en exit-dialoog.
- Zelfde keybinds (`lists/keys.csv`), thema, iconen en tools als Mabox Openbox.
- Ideeën en tools uit de zustersessie  overnemen waar ze passen, zonder die shell.
- Alles zelf leveren: geen `mabox-labwc-files`, `mabox-scripts-labwc` of `mabox-ce-common`.

## Kernprincipes
1. Geen nieuwe DSL. Menu-invoer blijft jgmenu-CSV, config lijkt op `jgmenurc`.
2. Eigen config-map: `labwc -C ~/.config/musbox`. Een gewone labwc-config blijft onaangeroerd.
3. Alleen standaardprotocollen (wayland/wlr), `labwc -r` en scripts. Geen eigen IPC.
4. X11-only tools vervangen door Wayland-equivalenten; geen X11-aannames in de sessie.

## Repo-structuur (bestaand)
```
configs/   rc.xml, menu.xml, autostart, environment, shutdown, themerc-override, jgmenu/*.csv, .desktop, pipewire, eq-presets
lib/       musbox (sessiestart), scripts/* (tools)
lists/     keys.csv, session-apps.csv, pacman.txt
packaging/ PKGBUILD, .install
docs/      mdBook (intro, install, keys, tools)
tests/     keys.sh, session.sh
install.sh
```
Nieuw: `lib/mbwl-settings` (instellingenpaneel), `lists/settings.csv`, `configs/musbox/waybar/`, `LICENSE`.

---

## Inventaris tegenover de bronsessie (zusterrepo, zie `~/Github`)
Markering: **houden** / **aanpassen** / **schrappen** / **niet overnemen**.

| Onderdeel | Status | Opmerking |
|---|---|---|
| `lib/mabox-labwc-ce` | aanpassen | kopieert nu uit `/etc/skel/.config/mabox-labwc`; zet `MABOX_CE_SESSION`, PATH naar `/usr/lib/mabox-ce` |
| `lib/scripts/*` (18 tools) | houden, nalopen | `mbwl-cava`, `mbwl-session`, `mbwl-sysreport` noemen `mabox-ce`; `mbwl-reset-wl` is al lokaal |
| `configs/mabox-labwc-ce/rc.xml` | aanpassen | ~25 `mabox-ce <tool>`-calls; `brightness-primary`, `mbwl-fitts`, `mpv-play-stream`, `capture-stop` bestaan hier niet |
| `configs/.../autostart` | aanpassen | start `waybar`; config door `mbwl-bar` geschreven |
| `configs/.../jgmenu/control.csv` | aanpassen | `mabox-ce mbwl-eq` → `mbwl-eq` |
| `lists/pacman.txt` | aanpassen | haal `mabox-labwc-files`, `mabox-scripts-labwc` weg; `mabox-snapshot` en `mabox-persistence-usb` verwijderd (snapshot-tool komt later, eigen tool) |
| `lists/session-apps.csv` | aanpassen | regel met `mb-files` hangt aan `mabox-ce-common` |
| `packaging/PKGBUILD` | aanpassen | depends zonder de drie Mabox-pakketten; `waybar` als bar |
| `install.sh` | aanpassen | bouwt `mabox-ce-common` uit `../mabox-ce-common`; dat deel eruit |
| `README.md`, `docs/intro.md`, `docs/tools.md` | aanpassen | "Needs Mabox labwc packages" en "run as `mabox-ce <tool>`" vervallen |
| Shell-binary, plugins, shell-config, qt6ct-kleuren, `mb-migrate`, `mb-umbriel-*` | niet overnemen | shell-specifiek |
| Bron-only tools (`mb-wallpaper-*`, `mb-recolor`, `mb-postits`, `mb-places-menu`, …) | later | alleen overnemen als ze zonder shell werken |
| `lib/mb-promote`, `systemd/`, CI-workflows | later | CI (`ci.yml`) wel overnemen in fase 6 |

---

## Fase 0 — Mabox-pakketafhankelijkheden eruit
**Taken**
- [x] `lib/mabox-labwc-ce`: eigen config uit `/usr/share/mabox-labwc-ce/config` kopiëren (`cp -rn`), geen `/etc/skel`. PATH zonder `/usr/lib/mabox-ce`.
- [ ] Bar-config meeleveren (zelf schrijven) onder `configs/mabox-labwc-ce/` en vanuit `autostart` starten.
- [x] Alle `mabox-ce <tool>` in `rc.xml`, `control.csv`, `session-apps.csv`, scripts en docs vervangen door de toolnaam; PATH zorgt voor `/usr/lib/mabox-labwc-ce`.
- [x] Keybinds naar tools die ontbreken: tool toevoegen of bind weghalen (`brightness-primary`, `mbwl-fitts`, `mpv-play-stream`, `capture-stop`, `mb-files`).
- [x] `PKGBUILD`, `lists/pacman.txt`, `install.sh`: Mabox-pakketten eruit.
- [x] `LICENSE` toevoegen: GPL-3.0-or-later.

**Klaar als:** `pacman -Qi mabox-labwc-ce` toont geen Mabox-depends; `grep -r "mabox-ce\|/etc/skel" lib configs lists packaging install.sh` is leeg.

## Fase 1 — Sessie testen
**Taken**
- [ ] Geneste labwc: `labwc -C ~/.config/mabox-labwc-ce` binnen de bestaande sessie.
- [ ] Controleer: bar, menu (`W-space`), exit (`W-x`), keys (`W-k`), tile, capture, sessie-tools.
- [ ] Ontbrekende tools of keybinds uit fase 0 afsluiten.

**Klaar als:** `tests/keys.sh`, `tests/session.sh` en `shellcheck lib/mabox-labwc-ce lib/scripts/*` slagen; de geneste sessie start zonder foutmeldingen in de log.

## Fase 2 — Eigen menu (Python + GTK3 + gtk-layer-shell)
**Taken**
- [x] `lib/mbwl-menu/`: jgmenu-CSV-parser (`^sep()`, `^tag()`, `^checkout()`, `^back()`, `^pipe()`, `^term()`, triple-quote-velden); `.`-includes lezen, `@`-regels negeren met waarschuwing.
- [x] GTK3-venster via layer-shell, vaste positie via marges, toetsenbord, zoeken, sluiten bij focusverlies, toggle bij tweede aanroep. Submenu's openen als flyout-kolommen naast het ouder-menu (zie fase 7).
- [x] Config `mbwl-menurc` met jgmenurc-sleutels (breedte, itemhoogte, icoonmaat, font, kleuren, marges, radius), omgezet naar GTK-CSS.
- [x] XDG-appcategorieën uit `.desktop`-bestanden (`xdgapps.py`, gevuld in tag `lx-apps`).
- [ ] Unit tests met echte Mabox-CSV (`tests/`).

**Klaar als:** het Mabox-menu toont in de geneste labwc met iconen, maten en kleuren instelbaar, en is volledig met het toetsenbord te bedienen.

## Fase 2b — Automatische kleuren
Het bureaublad kleurt mee met de wallpaper of een kleurprofiel (zoals Mabox en de zustersessie).

**Taken**
- [x] `lib/scripts/mbwl-colors`: `wall IMAGE` leidt bg, bg_alt, fg, accent en border af uit de wallpaper (ImageMagick); `pal NAME` gebruikt `lists/palettes/*.pal`; `restore` start de opgeslagen wallpaper.
- [x] Output: `~/.config/mabox-labwc-ce/colors.conf`, `waybar/style.css` en een blok in `themerc-override` (randen, titelbalk, labwc-menu, osd), daarna `labwc -r`.
- [x] `mbwl-menu` leest `colors.conf` bovenop `mbwl-menurc`.
- [x] Bar (waybar) volgt de kleuren via `waybar/style.css`, geschreven uit `bar.css` (de tokens `@mb_*` worden vervangen door hex).
- [x] Hardware-monitor in de bar: `mbwl-hwmon` (cpu, mem, swap, net, io als grafiekjes; aan/uit en keuze per grafiek; dezelfde `phwmon_*`-sleutels als Mabox in `hwmon.conf`).
- [x] Taakbalk (draaiende apps) en werkbladen staan standaard aan en zijn uit te zetten met `mbwl-bar` (Mabox-gebruikers verwachten ze).
- [x] Snelle bar-instellingen zoals de tint2-paneelinstellingen: `mbwl-bar set` (positie, breedte, uitlijning, marge, hoogte, icoon- en fontschaal, afronding, doorzichtigheid) en `reset`. `mabox.config` wordt uit `mabox.config.in` gegenereerd.
- [x] Monitor-keuze en bar-instellingen staan in het instellingenpaneel.
- [x] foot (`mbwl-term` + `foot.ini`), mako (`mako.conf`), swaylock (`mbwl-lock` + `swaylock.conf`) volgen `colors.conf`; mako en swaylock zijn niet getest (niet geïnstalleerd).
- [ ] GTK/Qt-apps: niet globaal herkleuren, dat raakt de andere Mabox-sessies.
- [ ] Kleurkeuze in het instellingenpaneel (fase 6): wallpaper kiezen, profiel kiezen, accent wisselen.

**Klaar als:** `mbwl-colors wall <img>` herkleurt titelbalk, menu en bar zichtbaar zonder uitloggen.

## Fase 3 — Exit-dialoog en zijpanelen
**Taken**
- [x] Exit-CSV: lock, logout, suspend, reboot, poweroff; `W-x` opent hem gecentreerd.
- [ ] Minstens één zijpaneel via dezelfde CSV-engine (anchor links/rechts, volle hoogte).

**Klaar als:** exit en zijpaneel werken met dezelfde config en thema.

## Fase 4 — Lock, wallpaper, screenshots
**Taken**
- [x] `mb-wall` → `mbwl-wallpaper` (swaybg), `labshot` → `mbwl-shot` (grim, slurp, wl-copy), Mabox-lock → `mbwl-lock` (swaylock). `Print`, `S-Print` en `C-S-a` zijn gebonden; het hoofdmenu heeft een Screenshot-submenu.
- [ ] Screenshot van één venster: labwc heeft geen IPC voor vensterpositie, dus niet in v1.

**Klaar als:** geen van de drie hangt nog aan een Mabox-pakket.

## Fase 5 — Packaging
**Taken**
- [x] `PKGBUILD` (zonder jgmenu, met wl-clipboard) en `.SRCINFO` bijgewerkt; `makepkg --nodeps` bouwt het pakket. `namcap` is hier niet geïnstalleerd.
- [x] CI: `.github/workflows/ci.yml` (lint, unittests, keys/session-tests, pakket bouwen) en `tests/lint.sh`.
- [ ] Testinstallatie in een VM.

- [x] Schermen: kanshi start alleen met een config; `mbwl-displays save` schrijft het huidige scherm-profiel (uit `wlr-randr`).

**Klaar als:** `makepkg -si` levert een sessie die via de display manager start.

## Fase 6 — Instellingenpaneel
Inspiratie: `/usr/bin/mcc` (yad-script uit `mabox-tools`) en het config-paneel van de andere Mabox-sessie. Geen yad.

**Voorwerk:** bekijk het config-paneel in `~/Github/noctabox` voor de indeling; de shell zelf wordt niet gebruikt.

**Taken**
- [x] `lists/settings.csv`: zelfde formaat als de menu-CSV; `{bar:KEY}` en `{hwmon:KEY}` tonen de stand als ◉ of ○.
- [x] Categorieën: Bar, Colors, Menu and side panels, Autostart, Keyboard, System. Wallpaperkiezer met thumbnails: `mbwl-wallpaper` (kiest + `mbwl-colors wall`, thumbnails in `~/.cache/mabox-labwc-ce/thumbs`, mappen via `wallpaper-dirs`); het menu toont per item een eigen afbeeldingsgrootte (`size=N` in het metadata-veld).
- [x] Snelle toggles bovenaan: taakbalk, werkbladen, monitor. Equalizer, Do not disturb (mako-modus); nachtmodus volgt.
- [ ] `lib/mbwl-settings` bouwt het paneel op de menu-engine; `W-s` opent het.
- [x] Items starten tools of openen een configbestand in geany.

**Klaar als:** alle categorieën openen, toggles tonen hun status, `mcc`-functies voor de sessie zijn gedekt.

## Fase 7 — Menu's als Mabox
Doel: `mbwl-menu` gedraagt zich als jgmenu in Mabox.

**Taken**
- [x] Bar: launcher-knoppen (`launchers.csv`) en aan/uit-knop (`mbwl-exit`), beide aan/uit te zetten met `mbwl-bar launchers|power`.
- [x] Flyout-submenu's: elke kolom is een eigen lijst in hetzelfde layer-shell-venster; hover of `Right` opent, `Left` of `Escape` sluit; input-regio beperkt tot de kolommen.
- [x] Hover met de muis in een echte sessie getest.
- [x] Menu bij de muis (`--at-pointer`; rechtsklik op het bureaublad): een transparant oppervlak leest de muispositie; onder de helft van het scherm groeit het menu omhoog, rechts openen flyouts naar links.
- [x] Zijpanelen: `mbwl-menu --side left|right` (volle hoogte langs de rand, flyouts naar het midden). `C-W-Left` opent het instellingenmenu (op de gekozen plek), `C-W-Right` de plaatsen en tools (`jgmenu/right.csv`).
- [ ] Rechtsklik op het bureaublad opent `mbwl-menu`; middelste klik toont de vensterlijst (nog in een echte sessie testen) (zoals Openbox), het labwc-rootmenu blijft er alleen voor over.

**Klaar als:** een screenshot van het hoofdmenu met een open submenu lijkt op Mabox Openbox.

---

## Fase 8 — Wallpaper-beheer (jgwallpaperchanger)
Doel: de Mabox-wallpaperkeuze zonder `jgwallpaperchanger` en tint2. Menu via `mbwl-menu` (dynamisch CSV, `mbwl-wallpaper --csv` bestaat al), indeling 1-op-1 als jgwallpaperchanger. Zelfde configbestanden als Mabox waar dat kan (`~/.config/mabox/wp_fav.csv`), zodat bestaande favorieten werken.

**Taken**
- [x] `mbwl-wallpaper menu`: root met Random, Kiezen (thumbnails), Favorieten, Mappen, Slideshow, Autotheming aan/uit.
- [x] Favorieten: toevoegen, verwijderen, random uit favorieten.
- [x] Mappen beheren (`wallpaper-dirs` bewerken vanuit het menu).
- [x] Bar-knop (tint2-thumbnail): bar-knop met thumbnail van de huidige wallpaper. Links = instelbare actie (random/favoriet/kiezer/menu/slideshow), rechts = menu, scroll = instelbaar. Aan/uit met `mbwl-bar wallpaper`. `mbwl-wallpaper` maakt het icoon (`wpicon*.png`) bij elke wissel opnieuw.
- [ ] Instellingenpaneel: items verwijzen naar dit menu.
- Buiten scope v1: kleurtuning-submenu's.

**Klaar als:** wisselen, favorieten, slideshow en bar-knop werken zonder jgwallpaperchanger of tint2.

## Fase 9 — Autotheming controleren en afmaken
Flow nu: `mbwl-colors wall IMG` schrijft `colors.conf`, `waybar/style.css`, `themerc-override`, foot, mako en swaylock; het menu leest `colors.conf`.

**Taken**
- [ ] Uitleg in `docs/`: wallpaper → `mbwl-colors` → bestanden → `labwc -r`; wat volgt wel en niet.
- [ ] Testset van 10 uiteenlopende wallpapers (licht, donker, grijs, felle kleur) door `mbwl-colors wall`; contrast fg/bg boven een drempel; screenshot per run in een geneste labwc.
- [ ] Cava en muziekpaneel volgen `colors.conf` (fase 10 en 11).
- [ ] GTK/Qt alleen opt-in, nooit standaard.

**Klaar als:** de testset geeft leesbare kleuren en de schakelaar werkt.

## Fase 10 — Cava-manager
Doel: cava beheren zonder de config met de hand te bewerken. Opties gelijk aan het cava-instellingenpaneel in `~/Github/mabox-noctalia-ce` (bij de start van de fase uitlezen).

**Taken**
- [x] Cava-paneel in Instellingen (`W-A-v`): aan/uit, laag, hoogte, breedte %. Positie en grootte versleept en schaalt de gebruiker zelf.
- [x] Kleuren: thema uit `~/.config/cava/themes`, of "volg desktopkleuren" (theme `mbwl` uit `colors.conf`, mono/duo/full, omkeren); `mbwl-colors` ververst het thema; de header-visualizer gebruikt dezelfde kleuren.
- [x] Stijl: bar breedte en tussenruimte, framerate, noise reduction, reverse. Bars/waves, richting, shader-venster (`cava -p`, eigen SDL-venster, niet transparant). Eigen gradient (2-8 kleuren) met kleurdialoog en kleur van het scherm (`mb-colorpick`).
- [x] Laag in de statefile `cava-layer`, hoogte/breedte/follow in `[cava]` van `mbwl.conf`; item in `settings.csv`.

**Klaar als:** thema, positie en stijl wijzigen zonder cava-config te bewerken.

## Fase 11 — Muziek (mb-music-simple → mbwl-music)
Basis: `mb-music-simple` (shuffle, mpv-IPC-socket, mpris, `yt_music_list.csv`, radio uit pyradio `stations.csv`). Leren van het Noctalia-muziekpaneel (`mabox-noctalia-ce/docs/music.md`): categorieën, zoeken, playlists, favorieten, recent, sleep-timer.

**Taken**
- [x] `mbwl-music` via `mbwl-menu`: now-playing, play/pause/next/prev/stop, shuffle alles of categorie, categorieën uit `yt_music_list.csv`, radio uit `stations.csv`.
- [x] Zoeken in het menu: `Find stations` zoekt nieuwe zenders op naam of tag via de radio-browser.info API (met serverfallback); resultaat afspelen, naar Favourites, playlist of radiogroep in `stations.csv` (of een nieuwe groep met de zoektekst als naam). YouTube-zoeken is vervallen.
- [x] Track toevoegen (C-S-2) en URL afspelen (C-S-1) zonder yad (`mbwl-music add|play-url`; `mpv-play-stream` verwijderd).
- [x] Playlists (.m3u), favorieten, recent.
- [x] Playlists beheren (nieuw, track verwijderen of verplaatsen, playlist wissen), `±stap` springen met een gekozen stap, play-on aan/uit, tracklengtes (yt-dlp, kan door YouTube geblokkeerd worden), streamcontrole per radiogroep met `Remove N dead`.
- [x] Sleep-timer (optioneel).
- [x] Bar-knop met now-playing (mpris via `playerctl`); mediatoetsen binden.
- [x] Kleuren via `colors.conf`; `wmctrl -R cavatransparent` vervangen door een labwc-variant.

**Klaar als:** zoeken, afspelen, shuffle en playlists werken met alleen mbwl-tools.

## Fase 12 — Eén configbestand (`mbwl.conf`)
Doel: de instellingen die de gebruiker zelf bewerkt in één bestand met secties, met een gedeelde leesfunctie.

**Ontwerp**
- `~/.config/musbox/mbwl.conf` in INI-stijl, secties `[bar]`, `[wallpaper]`, `[hwmon]`. Python leest het met `configparser`; shell met een kleine helper.
- Eén module met `get(section, key, default)`; elke tool houdt zijn eigen controle van de waarden (bijvoorbeeld `bar_border`).
- Standaardwaarden staan in de code. Het bestand bevat alleen wat de gebruiker wijzigde.
- Door tools geschreven state blijft apart onder `~/.local/share/musbox/`: `colors.conf`, `autotheme`, `wallpaper-dirs`, favorieten.
- Blijven zoals ze zijn: `mbwl-menurc` (jgmenurc-formaat), `launchers.csv`, `wp_fav.csv`.
- Migratie: eerst `mbwl.conf` lezen, dan terugvallen op `bar.conf`, `wallpaper.conf` en `hwmon.conf`; `mbwl-reset-wl` zet de oude bestanden over.

**Nieuwe `[bar]`-sleutels** (eerst op sfwbar getest; zie fase 15 voor wat bij waybar vervalt)
- [x] `icon_theme` (vervallen bij waybar), `layer` (top, bottom, background, overlay), `task_text` (`labels`), `task_width` (`title_width`), `clock_format` (`time_format`), `border_width` (CSS), `widget_spacing` (CSS).
- [ ] `autohide` in ms: `sensor` en `sensor_delay`. Met autohide aan de balk op `exclusive_zone = "0"` zetten: met `"auto"` schuiven maximale vensters mee bij elke show of hide, met `"0"` blijven ze staan en overlapt de balk.
- Niet haalbaar op labwc: `taskbar_mode = workspace` (`filter = "workspace"` doet niets; vensters van alle werkbladen blijven zichtbaar), `hide_inactive` (geen filter), `shadow` (CSS valt buiten het venster).

**Taken**
- [x] Leesmodule (`lib/scripts/mbwl_conf.py`) en tests; terugval per sectie op `bar.conf` en `wallpaper.conf` (mbwl.conf wint per sleutel). Een onleesbaar bestand gaat naar `mbwl.conf.bak`.
- [x] `mbwl-bar`, `mbwl-colors` en `mbwl-wallpaper` op de module gezet.
- [ ] `mbwl-hwmon`: blijft op `hwmon.conf` (Mabox `phwmon_*`-sleutels); nog te beslissen.
- [ ] Instellingenpaneel (`settings.csv`) schrijft naar `mbwl.conf`.
- [x] Nieuwe `[bar]`-sleutels (`icon_theme`, `layer`, `task_text`, `task_width`, `clock_format`, `border_width`, `widget_spacing`, `autohide`), elk getest met een screenshot in een geneste labwc. Bij `autohide` schrijft `mbwl-bar` `margin` 0 en `exclusive_zone` 0: de muis stopt aan de schermrand, dus met een marge ligt de sensor buiten bereik.
- [x] Sleutels in het instellingenpaneel (Bar → Workspaces, Wallpaper button, System tray): knoppen met een stip bij de huidige waarde (`{bar:key=value}`), iconenthema's uit `/usr/share/icons`.
- [ ] Release-notes: noem `mbwl-reset-wl`.

**Klaar als:** alle gebruikersinstellingen in `mbwl.conf` staan, oude configs blijven werken en de bar-sleutels uit de lijst werken.

## Fase 13 — Menu-instellingen
Doel: het menu aanpassen zonder een bestand te bewerken, zoals het jgmenu-instellingenmenu in Mabox.

**Ontwerp**
- `[menu]` in `mbwl.conf`, alleen gewijzigde waarden. `mbwl-menu` leest eerst `mbwl-menurc`, daarna `[menu]`; `--width` op de command line wint.
- `lib/scripts/mbwl-menucfg status|set KEY=VALUE|reset` met dezelfde validatie als `mbwl-bar`.
- Sleutels: `font_size`, `font`, `icon_size` (0 = geen iconen), `menu_border` (0 = geen frame), `menu_radius`, `item_radius`, `menu_width`, `item_height`.

**Taken**
- [x] `mbwl-menucfg` en `[menu]` in `mbwl-menu`; `icon_size = 0` laat de iconenruimte weg, thumbnails met eigen `size=` blijven.
- [x] Paneel: Menu and side panels → *Font, icons, frame and size* met stip bij de huidige waarde (`{menu:key=value}`).
- [x] Getest met een screenshot van `mbwl-menu` met en zonder de instellingen.
- [x] Kleurkeuze van het frame: themakleur, accentkleur of tekstkleur (`frame_color`).
- [x] Lettertype (items en titels apart) kiezen uit een lijst, titelgrootte, icoonthema, zoekveld aan/uit, eigen kleurprofiel (`mbwl-menucfg profile NAME|follow`) of het bureaubladthema volgen.
- [x] Apps in een submenu of los in het hoofdmenu (`apps_in_submenu`); breedte van de zijpanelen (`panel_width`, wint van `--width`).
- [x] Favorieten in `jgmenu/favorites.csv` (bewerken in het paneel); reset van hoofdmenu, rechterpaneel en exit-menu via `mbwl-reset-wl`.
- [x] Paneelhoogte (`panel_height`: full, top of bottom, zo hoog als de lijst); getest met een screenshot in een geneste labwc.

- [x] Kolommen groeien mee als een titel of item niet past (`grow`, tot 640 px); breedtes 160 en 380 erbij.
- [x] Icoonthema-lijst beperkt tot de Mabox-sets (Numix, Papirus, BeautyLine, BeautySolar, Sardi) die zijn geïnstalleerd.
- [x] Eigen icoonthema's toevoegen en verwijderen op naam (`icon_custom`); blijven bewaard bij "Reset".
- [ ] Settings → Icons: één icoonthema voor GTK, menu's en balk; menu-iconen (Nerd-glyphs of themaiconen), balk-iconen en icoonmaten; eigen thema kiezen via de mapkiezer.
- [x] Ontbrekende Mabox-icoonsets staan als "Install ..." in de lijst (`sudo pacman -S` in a terminal).

**Klaar als:** lettergrootte, iconen, frame, afronding, rijhoogte en breedte vanuit het paneel te wisselen zijn en het volgende menu de keuze gebruikt.

## Fase 14 — Systray
Doel: de tray in de bar instelbaar en getest. De balk heeft `tray { rows = 1 }` en CSS voor `button#tray_item`; er is nog niets getest of instelbaar.

**Taken**
- [x] Controleren of `tray` iconen toont: Enpass, Vorta en PIA verschijnen in de balk op de live sessie (labwc).
- [x] `[bar]`-sleutels `tray` (aan/uit), `tray_rows` (1-3), `tray_icon_size` (12-48, los van `scale` van de apps); knoppen in Bar en Bar → System tray.
- [x] `nm-applet --indicator` in de standaard-autostart (alleen als het is geïnstalleerd; optdepends `network-manager-applet`).
- [x] Klembord: `wl-paste --watch cliphist store` (tekst en afbeeldingen) in de standaard-autostart, alleen als `cliphist` is geïnstalleerd; optdepends `cliphist`.
- [x] Klembordgeschiedenis kiezen in een menu: `mbwl-clip` (`W-S-v` en het instellingenpaneel), `pick ID` en `wipe`.
- [ ] Niet haalbaar op labwc: noteren in fase 12.

**Klaar als:** een tray-app een icoon in de bar toont en de sleutels werken.

## Fase 15 — Bar naar waybar
Doel: één balk op waybar met dezelfde `mbwl-bar`- en `mbwl-colors`-instellingen. `mbwl-bar` schrijft `waybar/config.jsonc` (één bar per scherm, breedte in pixels uit `wlr-randr`), `mbwl-colors` schrijft `waybar/style.css` uit `bar.css`, herladen met `SIGUSR2`.

**Taken**
- [x] `mbwl-bar`: modules menu, launchers, wallpaper-knop, werkruimtes (`ext/workspaces`), taakbalk (`wlr/taskbar`), tray, klok, power.
- [x] `mbwl-hwmon`: cpu en geheugen als tekstgrafiek (`▁▂▃▄▅▆▇█`) via de native modules; swap, net en disk via `mbwl-hwmon sample KIND`.
- [x] Getest op de live sessie: iconen gecentreerd, Vorta Quit en het PIA-menu werken.
- [x] Vervallen: `autohide`, `icon_theme`, `tray_rows`, `halign` (waybar kent ze niet); het rechtsklikmenu van de taakbalk (`winops`) is een middenklik-sluiten.
- [ ] Livetest van de hele sessie na uitloggen en inloggen (autostart start `waybar`).

**Klaar als:** de balk na inloggen alle modules toont en de tray-menu's werken.

## Fase 16 — Conky-menu's (klik op een conky)
Doel: links- en rechtsklik op een conky doen wat ze in Mabox Openbox doen, zonder `conkyctl`, `jgmenu`, `wmctrl` of Mabox-pakketten. Eén tool `mbwl-conky` (Python, alleen standaardbibliotheek), menu's via `mbwl-menu`, kleurkiezer `yad --color`.

**Hoe:** labwc geeft een klik op een conky door als `Client`/`Frame`/`All`, niet als `Desktop` (getest in een geneste labwc). `rc.xml` krijgt in `Client` een `Execute mbwl-conky click left|right|up|down` naast `Focus` en `Raise`. `mbwl-conky` pakt het venster onder de pointer (`xdotool getmouselocation`), leest `WM_COMMAND` met `xprop` en stopt meteen als het geen conky is.

**Taken**
- [x] 16a `mbwl-conky click`: herkennen, linksklik (menuscripts: executable, `NAAM.csv`, een regel = uitvoeren) en scrollen (quoter, menuscripts met `up`/`down`), `rc.xml`-binding, testen in een geneste labwc.
- [x] 16b rechtsklikmenu, basis: conky stoppen, opnieuw laden, config bewerken, positie (9 uitlijningen, `gap_x`/`gap_y`), doorzichtig, rand (breedte, streepjes), schaduw/omtrek, lettertype en -grootte. Wijzigt het `*.conkyrc` en start alleen die conky opnieuw (wacht tot de oude weg is, anders blijft het venster leeg).
- [x] 16c kleuren: submenu Colors met desktopkleuren (`colors.conf`), paletten (`lists/palettes`), kleuren uit de wallpaper, eigen schema's (opslaan en verwijderen in `~/.local/share/mabox-labwc-ce/conky-schemes`) en losse kleuren (tekst, color0-3, achtergrond, schaduw, omtrek) met `yad --color`. Een schema zet alleen de kleuren die de conky al heeft.
- [x] 16d per soort conky, herkend aan wat de conky toont: klok (tijd- en datumformaat, seconden en datum aan/uit via `menuscripts/.seconds` en `.date`, lettertypen, groottes), logo (afbeelding, grootte), netwerk (apparaat uit `ip link`). Quoter heeft genoeg aan het algemene Font-menu en Reload.

**Klaar als:** per conky links- en rechtsklik de Mabox-menu's tonen en elke keuze de conky aanpast en hem zichtbaar en leesbaar achterlaat.

## Fase 17 — Colorize (gedeelde kleurprofielen)
Doel: één lijst kleurprofielen waaruit elke tool kiest, in plaats van aparte opslag per tool.

**Hoe:** een profiel is `~/.config/musbox/profiles/NAAM.profile` met de zes rollen van `colors.conf` (bg, bg_alt, fg, accent, accent_fg, border). `[colorize]` in `mbwl.conf` zegt per tool (`menu`, `bar`, `cava`, `conky`, `pyradio`) welk profiel geldt, of `follow` (= `colors.conf`). `mbwl_profile.colors_for(tool)` is de enige plek die profielen leest. CLI: `mbwl-profile`. Paneel: Settings → Colors → Colorize.

**Taken**
- [x] 17a `mbwl_profile` + `mbwl-profile` + tests.
- [x] 17b menu, cava, bar, conky en PyRadio (`mbcolors.pyradio-theme`) lezen hun profiel.
- [x] 17c paneel: profielen met kleurstroken, nieuw (wallpaper, palet, huidige kleuren, kleur voor kleur), bewerken per rol, hernoemen, verwijderen, per tool kiezen.
- [x] 17e stijl voor wallpaperkleuren (calm, vibrant, muted, monochrome), gekozen onder Colors, zoals de scheme-keuze van Noctalia.
- [x] 17d getest in een geneste labwc: PyRadio-thema klopt, conky kreeg drie accenttinten.

**Klaar als:** een profiel maken, aan één tool koppelen en daar de kleuren zien, terwijl de andere tools de desktopkleuren houden.

## Fase 18 — Loginscherm (mbwl-greeter)
Doel: een eigen greetd-greeter in de stijl van onze menu's (vlak kader voor gebruiker en wachtwoord, dunne lijnen), met instellingen in het paneel. De noctalia-greeter laat zijn uiterlijk niet aanpassen.

**Hoe:** `mbwl-greeter-ui` (Python + GTK3) draait in een kale labwc (`mbwl-greeter-session`, `configs/greeter`) als gebruiker `greeter` en praat met greetd via `$GREETD_SOCK` (`mbwl_greetd.py`). Instellingen staan onder `[greeter]` in `mbwl.conf`; `mbwl-greeter apply` kopieert ze met de kleuren en de wallpaper naar `/var/lib/mbwl-greeter/` (pkexec). Paneel: Settings → Login screen.

**Taken**
- [x] 18a greetd-IPC + tests met een socketpair.
- [x] 18b greeter-UI met preview (`mbwl-greeter preview`), ESC reset, F3 sessie, F12 power.
- [x] 18c `mbwl-greeter` (status, set, pick, apply, switch, restore) en de kaart in het paneel.
- [x] 18d getest in een geneste labwc met een nep-greetd (start en verbindt).
- [ ] 18e getest op de echte login (door de gebruiker: `mbwl-greeter switch`, reboot).
- [x] 18f stijlen `frame`, `tui`, `line`, `side`, `bar` en eigen profielen (`greeter-profiles/`), thumbnails per stijl en profiel (`mbwl-greeter-ui --shot`, cache in `~/.cache`), kaart Profiles/Style/Colors in het paneel.
- [ ] 18g F4 achtergrond wisselen op het loginscherm.

**Klaar als:** inloggen met de eigen greeter werkt, instellingen en wallpaper uit het paneel komen op het loginscherm, en `mbwl-greeter restore` zet de oude greeter terug.

## Fase 19 — Bar-presets
Doel: bar-instellingen opslaan, wisselen en hernoemen onder een naam, met een voorbeeldplaatje.

**Hoe:** `mbwl-bar preset list|panel|menu|new|save|load|rename|delete|preview`. Een preset is `~/.config/musbox/bar-presets/NAAM.conf` (de `[bar]`-sleutels zonder `output`) met optioneel `NAAM.launchers.csv` en `NAAM.png` (`grim` van de bar). Negen ingebouwde looks (Round capsules, Square icons, Transparent capsules, Flat blocks, de standaard met de stijl `blocks`, en Frame, Color blocks, Dock, Color text, Color islands naar HANCORE waybar-themes, alleen de look, met JetBrainsMono Nerd Font; sleutels `text`, `font`, `dividers`, `islands`, `border_color`, `block_colors`, die een preset zonder die sleutel terugzet; elke look zet breedte, floating en marge, niet de kant; sleutels `capsules` en `capsule_radius`) staan in `configs/bar-presets` (buiten de map die bij de eerste start naar `~/.config` wordt gekopieerd) en worden uit `/usr/share/musbox/bar-presets` gelezen; ze zijn niet te wijzigen of te wissen. Bar → Bar presets opent een eigen menu (`mbwl-bar preset panel`, 640 px breed, preview in drie stukken onder elkaar); Bar → Basics.

**Taken**
- [x] 19a `mbwl_barpreset.py`, `mbwl-bar preset`, ingebouwde presets, tests.
- [x] 19b eigen presetmenu met previews, Save current as, Refresh preview, Rename, Delete; Basics.
- [ ] 19c getest in een geneste labwc en door de gebruiker.

**Klaar als:** een preset opslaan, de bar veranderen en de preset laden de bar terugbrengt, en het paneel de actieve preset markeert.

## Volgorde fases 8–19
8 → 9 → 10 → 11 → 12 → 13 → 14 → 15 → 16 → 17 → 18 → 19. Elke fase een eigen branch en PR; `/code-review` voor de push. Voor elke fase eerst laten zien wat er gebouwd wordt en bevestiging vragen.

---

## Beslissingen (in te vullen)

- Er is één icoonthema: dat van GTK (gsettings en `settings.ini`); geen apart menuthema. Vervangnamen voor ontbrekende iconen staan in `glyphs.THEME_FALLBACK`.

| Onderwerp | Opties | Keuze |
|---|---|---|
| Slideshow | eigen timer in `mbwl-wallpaper` / systemd-timer / swww | eigen timer, gestart door `mbwl-colors restore`; willekeurig uit de gekozen map, minimaal 5 s |
| Licentie | GPL-2.0 / GPL-3.0 | GPL-3.0-or-later |
| Bar (tint2-vervanger) | sfwbar / waybar | waybar (sfwbar 1.0_beta17 stuurt verouderde menu-ids naar tray-apps: Vorta Quit werkt niet, iconen staan bovenaan) |
| Mabox-pakketten behouden | `mabox-labwc-files`, `mabox-scripts-labwc`, `mabox-ce-common` | Nee, alles zelf leveren |
| Notificaties | swaync, vierkant en in de kleuren van colors.conf; notify-send.sh voor knoppen | |
| Lockscreen | swaylock (nu) / gtklock | |
| Menu-taal | Python+GTK3 (advies) / Rust / Go | Python+GTK3 |
| Wallpaper, screenshots | `swaybg` + `grim`/`slurp` lokaal / Mabox-pakketten behouden | |
| Config-map | `~/.config/musbox` | vast |
| Naam | `musbox` (voorheen `mabox-labwc-ce`), tools houden `mbwl-`; doel: alle Arch-gebaseerde distro's | 2026-12-22 |
| Gebruikersbestanden | `places.csv`, `wp_fav.csv`, `wpthumb.png`, `music/`, `gifmaker.conf` in `~/.config/musbox/`, niet gedeeld met Mabox; labwc-thema `Musbox` wordt meegeleverd; conky's gaat musbox zelf leveren | 2026-12-22 |
| Conky's | `configs/conky/`: `musbox_sysinfo`, `musbox_info`, `musbox_logo`, `musbox_shortcuts`; alleen bij de eerste start gekopieerd; sneltoetsen in `musbox_shortcuts` later bijwerken | 2026-12-22 |
| Muziek | `mbwl-music` op mpv (IPC-socket in `$XDG_RUNTIME_DIR`, state in `~/.local/state/musbox/music/`); zoeken via `^search()` in `mbwl-menu`; `mb-music-simple` blijft ongemoeid | Fase 11 |

Menu en balk (2026-12-22):
- Titels in het menu zijn een dichte balk in een tint van de accentkleur; positie links, midden of rechts.
- Bar-menu: Buttons, Workspaces en Style staan onder Appearance; Position alleen onder Basics; Presets onderaan.
- Capsules, Blocks, Dividers en Islands sluiten elkaar uit in het menu; `mbwl-bar set` kan ze nog combineren.

## Buiten scope
- Eigen DSL voor menu's.
- Volledige jgmenu-widgetsupport (`@`-regels).
- Openbox/X11.
- Andere shells als bar of notificatielaag.
