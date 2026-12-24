"""Menu icon names as glyphs of Symbols Nerd Font (Material Design). Menus other than the start menu show only these, unless menu_icons is solar (theme icons)."""

# ttf-nerd-fonts-symbols-mono has the first family, ttf-nerd-fonts-symbols the second
FONTS = ("Symbols Nerd Font Mono", "Symbols Nerd Font")

# not in the font: icons/NAME-symbolic.svg
DRAWN = {"video-display-desktop", "mbwl-mus"}

# stand-ins for names an icon theme may lack, best first
THEME_FALLBACK = {"pacman": ("system-software-update",), "ghost": ("system-software-update",),
                  "go-top-left": ("go-top",), "go-top-right": ("go-top",),
                  "go-bottom-left": ("go-down", "go-bottom"), "go-bottom-right": ("go-down", "go-bottom"),
                  "go-bottom": ("go-down",), "media-memory": ("dialog-memory",), "object-select": ("emblem-default",),
                  "notifications-disabled": ("notification-disabled", "preferences-system-notifications"),
                  "office-chart-bar": ("office-chart-line", "x-office-spreadsheet"),
                  "format-text-bold": ("preferences-desktop-font",), "window": ("preferences-system-windows",),
                  "audio-radio": ("radio", "audio-x-generic"), "office-calendar": ("x-office-calendar",),
                  "preferences-desktop-icons": ("preferences-desktop-theme",)}

GLYPHS = {
    "view-list-details": "\U000F0279",  # md-format_list_bulleted
    "appointment-soon": "\U000F0150",  # md-clock_outline
    "zoom-original": "\U000F0349",  # md-magnify
    "go-top": "\U000F005D",  # md-arrow_up
    "edit-undo": "\U000F054C",  # md-undo
    "format-text-bold": "\U000F0264",  # md-format_bold
    "object-flip-horizontal": "\U000F10E7",  # md-flip_horizontal
    "preferences-desktop-theme": "\U000F03D8",  # md-palette
    "go-bottom": "\U000F0045",  # md-arrow_down
    "view-restore": "\U000F05B2",  # md-window_restore
    "text-x-generic": "\U000F09EE",  # md-file_document_outline
    "zoom-in": "\U000F034B",  # md-magnify_plus
    "view-grid": "\U000F0570",  # md-view_grid
    "audio-x-generic": "\U000F0387",  # md-music_note
    "applications-other": "\U000F003B",  # md-apps
    "object-select": "\U000F012C",  # md-check
    "zoom-out": "\U000F034A",  # md-magnify_minus
    "preferences-desktop-wallpaper": "\U000F0E09",  # md-wallpaper
    "view-fullscreen": "\U000F0293",  # md-fullscreen
    "object-flip-vertical": "\U000F10E8",  # md-flip_vertical
    "image-x-generic": "\U000F02E9",  # md-image
    "utilities-system-monitor": "\U000F012A",  # md-chart_line
    "multimedia-volume-control": "\U000F057E",  # md-volume_high
    "preferences-desktop-font": "\U000F06D6",  # md-format_font
    "preferences-system-notifications": "\U000F009A",  # md-bell
    "input-keyboard": "\U000F030C",  # md-keyboard
    "input-mouse": "\U000F037D",  # md-mouse
    "system-shutdown": "\U000F0425",  # md-power
    "preferences-system": "\U000F0493",  # md-cog
    "notifications-disabled": "\U000F009B",  # md-bell_off
    "system-software-update": "\U000F06B0",  # md-update
    "camera-photo": "\U000F0100",  # md-camera
    "preferences-desktop-screensaver": "\U000F0176",  # md-coffee
    "drive-harddisk": "\U000F02CA",  # md-harddisk
    "view-refresh": "\U000F0450",  # md-refresh
    "video-display": "\U000F0379",  # md-monitor
    "dialog-information": "\U000F02FC",  # md-information
    "text-x-script": "\U000F0BC2",  # md-script_text
    "utilities-terminal": "\U000F018D",  # md-console
    "system-lock-screen": "\U000F033E",  # md-lock
    "audio-card": "\U000F08AE",  # md-expansion_card
    "preferences-desktop": "\U000F062E",  # md-tune
    "system-run": "\U000F070E",  # md-run
    "computer": "\U000F0AAB",  # md-desktop_tower_monitor
    "preferences-other": "\U000F01D8",  # md-dots_horizontal
    "object-rotate-right": "\U000F0467",  # md-rotate_right
    "view-list-icons": "\U000F0573",  # md-view_module
    "face-smile": "\U000F01F5",  # md-emoticon_happy_outline
    "list-add": "\U000F0415",  # md-plus
    "list-remove": "\U000F0374",  # md-minus
    "zoom-fit-best": "\U000F18F4",  # md-fit_to_screen
    "cpu": "\U000F0EE0",  # md-cpu_64_bit
    "media-memory": "\U000F035B",  # md-memory
    "network-wired": "\U000F0200",  # md-ethernet
    "window": "\U000F05AF",  # md-window_maximize
    "preferences-desktop-color": "\U000F020A",  # md-eyedropper
    "preferences-desktop-icons": "\U000F0831",  # md-shape
    "edit-find": "\U000F0349",  # md-magnify
    "window-close": "\U000F0156",  # md-close
    "image-missing": "\U000F082B",  # md-image_off
    "edit-clear-all": "\U000F05E9",  # md-delete_sweep
    "edit-paste": "\U000F0192",  # md-content_paste
    "preferences-system-network": "\U000F0317",  # md-lan
    "bluetooth": "\U000F00AF",  # md-bluetooth
    "document-save": "\U000F0193",  # md-content_save
    "folder": "\U000F024B",  # md-folder
    "system-file-manager": "\U000F0770",  # md-folder_open
    "system-log-out": "\U000F0343",  # md-logout
    "system-suspend": "\U000F04B2",  # md-sleep
    "system-reboot": "\U000F0709",  # md-restart
    "media-record": "\U000F044A",  # md-record
    "applications-utilities": "\U000F1064",  # md-tools
    "user-home": "\U000F02DC",  # md-home
    "folder-documents": "\U000F0C82",  # md-folder_text
    "folder-download": "\U000F024D",  # md-folder_download
    "folder-pictures": "\U000F024F",  # md-folder_image
    "folder-videos": "\U000F19FA",  # md-folder_play
    "folder-music": "\U000F1359",  # md-folder_music
    "accessories-text-editor": "\U000F11E7",  # md-file_edit
    "audio-radio": "\U000F0439",  # md-radio
    "document-edit": "\U000F090C",  # md-square_edit_outline
    "office-chart-bar": "\U000F0128",  # md-chart_bar
    "document-open": "\U000F0770",  # md-folder_open
    "edit-delete": "\U000F01B4",  # md-delete
    "go-previous": "\U000F004D",  # md-arrow_left
    "go-next": "\U000F0054",  # md-arrow_right
    "media-playback-start": "\U000F040A",  # md-play
    "media-playback-stop": "\U000F04DB",  # md-stop
    "media-playlist-repeat": "\U000F0458",  # md-repeat_once
    "media-playlist-shuffle": "\U000F049D",  # md-shuffle
    "media-seek-backward": "\U000F045F",  # md-rewind
    "media-seek-forward": "\U000F0211",  # md-fast_forward
    "media-skip-backward": "\U000F04AE",  # md-skip_previous
    "media-skip-forward": "\U000F04AD",  # md-skip_next
    "system-search": "\U000F0349",  # md-magnify
    "system-software-install": "\U000F01DA",  # md-download
    "user-trash": "\U000F09E7",  # md-delete_outline
    "transform-crop": "\U000F019E",  # md-crop
    "draw-freehand": "\U000F0F49",  # md-draw
    "media-playback-pause": "\U000F03E4",  # md-pause
    "office-calendar": "\U000F00ED",  # md-calendar
    "emblem-favorite": "\U000F02D1",  # md-heart
    "color-picker": "\U000F020B",  # md-eyedropper_variant
    "help-about": "\U000F0625",  # md-help_circle_outline
    "pacman": "\U000F0BAF",  # md-pac_man
    "ghost": "\U000F02A0",  # md-ghost
    "package-x-generic": "\U000F03D6",  # md-package_variant
    "applications-internet": "\U000F01E7",  # md-earth
    "folder-open": "\U000F0770",  # md-folder_open
    "format-justify-left": "\U000F0262",  # md-format_align_left
    "format-justify-center": "\U000F0260",  # md-format_align_center
    "format-justify-right": "\U000F0263",  # md-format_align_right
    "go-top-left": "\U000F005B",  # md-arrow_top_left
    "go-top-right": "\U000F005C",  # md-arrow_top_right
    "go-bottom-left": "\U000F0042",  # md-arrow_bottom_left
    "go-bottom-right": "\U000F0043",  # md-arrow_bottom_right
    "application-pdf": "\U000F0226",  # md-file_pdf_box
    "x-office-document": "\U000F0219",  # md-file_document
}
