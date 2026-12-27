import os
import urllib.parse
import threading

import dbus
import dbus.mainloop.glib
from gi.repository import GLib

PREFIX = "org.mpris.MediaPlayer2."


class PlayerWatcher:
    def __init__(self, client, overlay):
        self.client = client
        self.overlay = overlay
        self.bus = None
        self.active_name = None
        self.track_id = None
        self.last_lyrics_key = None
        self.art_cb = lambda path: None
        self.overlay_track_cb = lambda track: None
        self.overlay_lyrics_cb = lambda lines: None
        self.overlay_position_cb = lambda pos: None
        self.fullscreen_track_cb = lambda track: None
        self.fullscreen_lyrics_cb = lambda lines: None
        self.fullscreen_position_cb = lambda pos: None
        self.fullscreen_art_cb = lambda path: None

    def set_artwork_callback(self, callback):
        self.art_cb = callback

    def set_overlay_track_callback(self, callback):
        self.overlay_track_cb = callback

    def set_overlay_lyrics_callback(self, callback):
        self.overlay_lyrics_cb = callback

    def set_overlay_position_callback(self, callback):
        self.overlay_position_cb = callback

    def set_fullscreen_callbacks(self, track=None, lyrics=None, position=None, artwork=None):
        self.fullscreen_track_cb = track or self.fullscreen_track_cb
        self.fullscreen_lyrics_cb = lyrics or self.fullscreen_lyrics_cb
        self.fullscreen_position_cb = position or self.fullscreen_position_cb
        self.fullscreen_art_cb = artwork or self.fullscreen_art_cb

    def start(self):
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        self.bus = dbus.SessionBus()
        GLib.timeout_add(700, self.poll)

    def _active(self):
        names = [
            str(name) for name in self.bus.list_names()
            if str(name).startswith(PREFIX)
        ]
        fallback = None
        for name in names:
            try:
                obj = self.bus.get_object(name, "/org/mpris/MediaPlayer2")
                props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
                state = str(props.Get("org.mpris.MediaPlayer2.Player", "PlaybackStatus"))
                if state == "Playing":
                    return name
                fallback = name
            except Exception:
                pass
        return fallback

    def poll(self):
        try:
            name = self._active()
            if not name:
                self.active_name = None
                return True

            self.active_name = name
            obj = self.bus.get_object(name, "/org/mpris/MediaPlayer2")
            props = dbus.Interface(obj, "org.freedesktop.DBus.Properties")
            meta = props.Get("org.mpris.MediaPlayer2.Player", "Metadata")
            state = str(props.Get("org.mpris.MediaPlayer2.Player", "PlaybackStatus"))
            position = int(props.Get("org.mpris.MediaPlayer2.Player", "Position")) / 1e6

            title = str(meta.get("xesam:title", "Unknown track"))
            artist = ", ".join(map(str, meta.get("xesam:artist", []))) or "Unknown artist"
            if " - " in title and artist == "Unknown artist":
                artist, title = title.split(" - ", 1)

            album = str(meta.get("xesam:album", ""))
            art_url = str(meta.get("mpris:artUrl", ""))
            duration = int(meta.get("mpris:length", 0)) / 1e6
            key = (title, artist, album)

            if key != self.track_id:
                self.track_id = key
                track = {
                    "title": title,
                    "artist": artist,
                    "album": album,
                    "art_url": art_url,
                    "duration": duration,
                }
                self.overlay_track_cb(track)
                self.fullscreen_track_cb(track)

                art_file = self._art_path(art_url)
                if art_file:
                    self.art_cb(art_file)
                    self.fullscreen_art_cb(art_file)
                else:
                    threading.Thread(
                        target=self._fetch_art_worker,
                        args=(title, artist, key),
                        daemon=True,
                    ).start()

                if key != self.last_lyrics_key:
                    self.last_lyrics_key = key
                    lines = self.client.fetch(title, artist, album)
                    GLib.idle_add(self._deliver_lyrics, lines)

            value = position if state == "Playing" else -1
            self.overlay_position_cb(value)
            self.fullscreen_position_cb(value)
        except Exception as error:
            # Keep the watcher alive if a player temporarily disappears.
            print("Theòs: player polling error:", error)
        return True

    def _deliver_lyrics(self, lines):
        self.overlay_lyrics_cb(lines)
        self.fullscreen_lyrics_cb(lines)
        return False

    def _fetch_art_worker(self, title, artist, key):
        path = self._fetch_online_art(title, artist)
        if path and key == self.track_id:
            GLib.idle_add(self._deliver_artwork, path)

    def _deliver_artwork(self, path):
        self.art_cb(path)
        self.fullscreen_art_cb(path)
        return False

    def control(self, action):
        if not self.bus or not self.active_name:
            return
        try:
            obj = self.bus.get_object(self.active_name, "/org/mpris/MediaPlayer2")
            player = dbus.Interface(obj, "org.mpris.MediaPlayer2.Player")
            method = getattr(player, action, None)
            if method:
                method()
        except Exception as error:
            print(f"Theòs: could not send {action}:", error)

    def _fetch_online_art(self, title, artist):
        try:
            import requests
            clean_title = title.split(" (")[0].split(" - ")[0]
            query = f"{clean_title} {artist}"
            url = (
                "https://itunes.apple.com/search?term="
                f"{urllib.parse.quote(query)}&limit=1&entity=song"
            )
            response = requests.get(url, timeout=4)
            response.raise_for_status()
            results = response.json().get("results", [])
            if results:
                image_url = results[0].get("artworkUrl100", "").replace("100x100", "512x512")
                if image_url:
                    return self._art_path(image_url)
        except Exception:
            pass
        return None

    def _art_path(self, url):
        if not url:
            return None
        if url.startswith("data:"):
            try:
                import base64
                header, data = url.split(",", 1)
                ext = ".png" if "image/png" in header else ".webp" if "image/webp" in header else ".jpg"
                cache = os.path.expanduser("~/.cache/theos-lyrics")
                os.makedirs(cache, exist_ok=True)
                path = os.path.join(cache, "cover" + ext)
                with open(path, "wb") as handle:
                    handle.write(base64.b64decode(data))
                return path
            except Exception:
                return None

        parsed = urllib.parse.urlparse(url)
        if parsed.scheme == "file":
            path = urllib.parse.unquote(parsed.path)
            return path if os.path.isfile(path) else None
        if parsed.scheme in ("http", "https"):
            try:
                import requests
                cache = os.path.expanduser("~/.cache/theos-lyrics")
                os.makedirs(cache, exist_ok=True)
                ext = os.path.splitext(parsed.path)[1] or ".jpg"
                path = os.path.join(cache, "cover" + ext)
                response = requests.get(url, timeout=4)
                response.raise_for_status()
                with open(path, "wb") as handle:
                    handle.write(response.content)
                return path
            except Exception:
                return None
        return None
