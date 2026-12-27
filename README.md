# Theòs Lyrics

A desktop lyrics overlay and fullscreen music player that syncs with whatever you're listening to.

## Screenshots

### Fullscreen
<p align="center">
  <img src="assets/fullscreen-lyrics.png" width="100%">
</p>

### Compact overlay
<p align="center">
  <img src="assets/overlay-1.png" width="49%">
  <img src="assets/overlay-2.png" width="49%">
</p>

## Features

- Automatically detects the currently playing track.
- Fetches synchronized lyrics from LRCLIB.
- Floating lyrics overlay.
- Fullscreen player with artwork and synchronized lyrics.
- Animated lyric transitions and highlighting.
- Album artwork and track information.
- Playback controls.
- System tray integration.

## Platforms

| | Linux | Windows |
|---|---|---|
| Interface | GTK3 | Tkinter |
| Media integration | MPRIS / D-Bus | Windows GSMTC |
| Status | Available | Available |

**Linux:** Currently requires an X11 session.

## Installation

### Arch Linux

```bash
sudo pacman -S --needed python python-gobject python-dbus python-xlib python-requests gtk3
```

### Ubuntu / Debian

```bash
sudo apt install python3 python3-gi python3-dbus python3-requests python3-xlib gir1.2-gtk-3.0
```

### Run on Linux

```bash
git clone https://github.com/tonicforest/theos-lyrics.git
cd theos-lyrics
python3 main.py
```

### Windows

Requires Python 3.12.

```powershell
git clone https://github.com/tonicforest/theos-lyrics.git
cd theos-lyrics
.\install_windows.bat
.\start_windows.bat
```

## Dependencies

**Linux**
- Python
- GTK3 and PyGObject
- Cairo and Pango
- D-Bus
- Python Xlib
- Requests

**Windows**
- Python
- Tkinter
- Pillow
- PyWinRT
- Pystray

## Project structure

```text
theos-lyrics/
├── main.py
├── player.py
├── lyrics.py
├── overlay.py
├── fullscreen.py
├── outside_click.py
├── panel_icon.py
├── main_windows.py
├── platforms/
│   └── windows/
├── assets/
│   ├── fullscreen-lyrics.png
│   ├── overlay-1.png
│   └── overlay-2.png
├── requirements.txt
├── install.sh
├── start-theos.sh
├── install_windows.bat
├── start_windows.bat
└── LICENSE
```

## Notes

- Lyrics are fetched from [LRCLIB](https://lrclib.net/).
- Highlighting is based on lyric timestamps, not individual word timings.
- Linux outside-click detection currently uses X11.
- Lyrics and online artwork require an internet connection.

## License

[MIT License](LICENSE)