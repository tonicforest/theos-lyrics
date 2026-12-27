#!/usr/bin/env python3
import signal

import gi
gi.require_version("Gtk", "3.0")

from gi.repository import Gtk

from player import PlayerWatcher
from panel_icon import PanelIcon
from animated_overlay import AnimatedLyricsOverlay
from fullscreen import FullscreenPlayer
from lyrics import LyricsClient


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    client = LyricsClient()
    overlay = AnimatedLyricsOverlay()
    overlay.hide()

    fullscreen = FullscreenPlayer()
    watcher = PlayerWatcher(client, overlay)
    fullscreen.control_callback = watcher.control

    icon = PanelIcon(overlay, fullscreen)

    def deliver_artwork(path):
        icon.set_artwork(path)
        overlay.set_artwork(path)

    watcher.set_artwork_callback(deliver_artwork)
    watcher.set_overlay_track_callback(overlay.set_track)
    watcher.set_overlay_lyrics_callback(overlay.set_lyrics)
    watcher.set_overlay_position_callback(overlay.set_position)

    watcher.set_fullscreen_callbacks(
        track=fullscreen.set_track,
        lyrics=fullscreen.set_lyrics,
        position=fullscreen.set_position,
        artwork=fullscreen.set_artwork,
    )

    watcher.start()
    icon.start()
    Gtk.main()


if __name__ == "__main__":
    main()
