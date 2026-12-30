import os
import time
import math
import unicodedata
import colorsys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("PangoCairo", "1.0")

from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango, PangoCairo


class FullscreenPlayer:

    def __init__(self, control_callback=None):
        self.control_callback = control_callback or (lambda action: None)

        self.title = "Nothing playing"
        self.artist = ""
        self.album = ""
        self.artwork_path = None
        self.artwork = None

        self.duration = 0.0
        self.position = 0.0
        self.anchor_position = 0.0
        self.anchor_time = time.monotonic()
        self.playing = False
        self.tick_active = False

        self.lyrics = []
        self.current_index = -1

        self.transition_from = -1
        self.transition_to = -1
        self.transition_started = 0.0
        self.transition_duration = 0.28
        self.transitioning = False
        self.lyric_intro_started = 0.0
        self.lyric_intro_duration = 0.58
        self.previous_track_lyrics = []
        self.track_exit_started = 0.0
        self.track_exit_duration = 0.32

        self.accent = (0.55, 0.72, 0.58)
        self.accent_hex = "#8cb892"

        self.window = Gtk.Window(title="Theòs")
        self.window.set_decorated(False)
        self.window.set_default_size(1366, 768)
        self.window.set_position(Gtk.WindowPosition.CENTER)
        self.window.connect("delete-event", self._on_delete)
        self.window.connect("key-press-event", self._on_key)

        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            self.css,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.overlay = Gtk.Overlay()
        self.window.add(self.overlay)

        self.canvas = Gtk.DrawingArea()
        self.canvas.set_hexpand(True)
        self.canvas.set_vexpand(True)
        self.canvas.connect("draw", self._draw)
        self.overlay.add(self.canvas)

        self._build_top_controls()
        self._build_playback_bar()
        self._apply_css()

    # --------------------------------------------------
    # Interface
    # --------------------------------------------------

    def _build_top_controls(self):
        top = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10
        )
        top.set_margin_start(20)
        top.set_margin_end(20)
        top.set_margin_top(18)
        top.set_halign(Gtk.Align.FILL)
        top.set_valign(Gtk.Align.START)

        back = self._button("go-previous-symbolic", "Back")
        back.connect("clicked", lambda *_: self.hide())
        top.pack_start(back, False, False, 0)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        top.pack_start(spacer, True, True, 0)

        fullscreen = self._button(
            "view-fullscreen-symbolic",
            "Toggle fullscreen"
        )
        fullscreen.connect("clicked", self._toggle_fullscreen)
        top.pack_end(fullscreen, False, False, 0)

        options = self._button(
            "open-menu-symbolic",
            "Options"
        )
        options.connect("clicked", self._show_options)
        top.pack_end(options, False, False, 0)

        self.overlay.add_overlay(top)
        self.overlay.set_overlay_pass_through(top, False)

    def _build_playback_bar(self):
        self.bar = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=15
        )
        self.bar.set_size_request(760, 72)
        self.bar.set_halign(Gtk.Align.CENTER)
        self.bar.set_valign(Gtk.Align.END)
        self.bar.set_margin_bottom(20)
        self.bar.set_margin_start(18)
        self.bar.set_margin_end(18)
        self.bar.get_style_context().add_class("playback-bar")

        self.mini_cover = Gtk.Image()
        self.mini_cover.set_from_icon_name(
            "audio-x-generic",
            Gtk.IconSize.DIALOG
        )
        self.bar.pack_start(self.mini_cover, False, False, 0)

        info = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=3
        )
        info.set_size_request(120, -1)
        self.bar.pack_start(info, False, False, 0)

        self.bottom_title = Gtk.Label(label=self.title)
        self.bottom_title.set_halign(Gtk.Align.START)
        self.bottom_title.set_ellipsize(Pango.EllipsizeMode.END)
        self.bottom_title.get_style_context().add_class("track-title")
        info.pack_start(self.bottom_title, False, False, 0)

        self.bottom_artist = Gtk.Label(label=self.artist)
        self.bottom_artist.set_halign(Gtk.Align.START)
        self.bottom_artist.set_ellipsize(Pango.EllipsizeMode.END)
        self.bottom_artist.get_style_context().add_class("track-artist")
        info.pack_start(self.bottom_artist, False, False, 0)

        # These are intentionally visual-only until the backend
        # supports favourites, shuffle, repeat, seeking and volume.
        self.heart_button = self._button(
            "emblem-favorite-symbolic",
            "Favourite (not connected)"
        )
        self.heart_button.set_sensitive(False)
        self.bar.pack_start(self.heart_button, False, False, 0)

        controls = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=9
        )
        self.bar.pack_start(controls, False, False, 0)

        self.shuffle_button = self._button(
            "media-playlist-shuffle-symbolic",
            "Shuffle (not connected)"
        )
        self.shuffle_button.set_sensitive(False)
        controls.pack_start(self.shuffle_button, False, False, 0)

        previous = self._button(
            "media-skip-backward-symbolic",
            "Previous"
        )
        previous.connect(
            "clicked",
            lambda *_: self.control_callback("Previous")
        )
        controls.pack_start(previous, False, False, 0)

        self.play_button = self._button(
            "media-playback-start-symbolic",
            "Play"
        )
        self.play_button.get_style_context().add_class("play-main")
        self.play_button.connect(
            "clicked",
            lambda *_: self.control_callback("PlayPause")
        )
        controls.pack_start(self.play_button, False, False, 0)

        following = self._button(
            "media-skip-forward-symbolic",
            "Next"
        )
        following.connect(
            "clicked",
            lambda *_: self.control_callback("Next")
        )
        controls.pack_start(following, False, False, 0)

        self.repeat_button = self._button(
            "media-playlist-repeat-symbolic",
            "Repeat (not connected)"
        )
        self.repeat_button.set_sensitive(False)
        controls.pack_start(self.repeat_button, False, False, 0)

        progress_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=4
        )
        progress_box.set_hexpand(True)
        self.bar.pack_start(progress_box, True, True, 0)

        times = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=5
        )
        self.elapsed_label = Gtk.Label(label="0:00")
        self.remaining_label = Gtk.Label(label="--:--")
        self.elapsed_label.get_style_context().add_class("time")
        self.remaining_label.get_style_context().add_class("time")
        times.pack_start(self.elapsed_label, False, False, 0)
        times.pack_end(self.remaining_label, False, False, 0)
        progress_box.pack_start(times, False, False, 0)

        self.progress = Gtk.ProgressBar()
        self.progress.set_fraction(0)
        self.progress.get_style_context().add_class("progress")
        progress_box.pack_start(self.progress, False, False, 0)

        self.volume_button = self._button(
            "audio-volume-high-symbolic",
            "Volume (not connected)"
        )
        self.volume_button.set_sensitive(False)
        self.bar.pack_end(self.volume_button, False, False, 0)

        self.overlay.add_overlay(self.bar)
        self.overlay.set_overlay_pass_through(self.bar, False)

    def _button(self, icon, tooltip):
        button = Gtk.Button()
        button.set_relief(Gtk.ReliefStyle.NONE)
        button.set_tooltip_text(tooltip)
        button.add(
            Gtk.Image.new_from_icon_name(
                icon,
                Gtk.IconSize.BUTTON
            )
        )
        button.get_style_context().add_class("control-button")
        return button

    def _apply_css(self):
        accent = self.accent_hex
        ar, ag, ab = self.accent
        accent_mid = f"rgba({round(ar * 255)}, {round(ag * 255)}, {round(ab * 255)}, 0.62)"
        accent_end = f"rgba({round(ar * 255)}, {round(ag * 255)}, {round(ab * 255)}, 0.82)"
        css = f"""
        .control-button {{
            background: transparent;
            border: 1px solid transparent;
            border-radius: 20px;
            padding: 7px;
            color: #eeeeee;
        }}

        .control-button:hover {{
            background: rgba(255,255,255,0.13);
            border-color: rgba(255,255,255,0.12);
        }}

        .control-button:disabled {{
            opacity: 0.35;
        }}

        .playback-bar {{
            background: rgba(22,22,25,0.94);
            border: 1px solid rgba(255,255,255,0.15);
            border-radius: 17px;
            padding: 9px 13px;
        }}

        .play-main {{
            background: #f5f5f5;
            border-radius: 24px;
            padding: 8px;
        }}

        .play-main image {{
            color: #111111;
        }}

        .play-main:hover {{
            background: #dcdcdc;
        }}

        .track-title {{
            color: #ffffff;
            font-size: 9pt;
            font-weight: bold;
        }}

        .track-artist, .time {{
            color: rgba(255,255,255,0.57);
            font-size: 8pt;
        }}

        .progress trough {{
            min-height: 4px;
            background: rgba(255,255,255,0.22);
            border-radius: 5px;
        }}

        .progress progress {{
            min-height: 4px;
            background-color: rgba(12,12,14,0.72);
            background-image: linear-gradient(
                to right,
                rgba(7,7,9,0.88),
                rgba(25,25,28,0.78) 28%,
                {accent_mid} 72%,
                {accent_end}
            );
            border: 1px solid rgba(255,255,255,0.10);
            border-radius: 5px;
        }}
        """
        self.css.load_from_data(css.encode("utf-8"))

    # --------------------------------------------------
    # Track and artwork callbacks
    # --------------------------------------------------

    def set_track(self, track):
        track = track or {}

        self.title = str(track.get("title") or "Unknown track")
        self.artist = str(track.get("artist") or "Unknown artist")
        self.album = str(track.get("album") or "")
        self.duration = max(
            0.0,
            float(track.get("duration") or 0.0)
        )

        self.position = 0.0
        self.anchor_position = 0.0
        self.anchor_time = time.monotonic()
        # Keep the outgoing lyric stack briefly so a track change does not
        # make the previous song disappear in a single frame.
        self.previous_track_lyrics = list(self.lyrics)
        self.track_exit_started = time.monotonic()
        self.current_index = -1
        self.transition_from = -1
        self.transition_to = -1
        self.transitioning = False

        self.bottom_title.set_text(self.title)
        self.bottom_artist.set_text(self.artist)

        self.canvas.queue_draw()
        self._update_progress()
        if self.previous_track_lyrics:
            self._start_tick()

    @staticmethod
    def _extract_accent(pixbuf):
        """Pick a restrained accent from saturated mid-tone cover pixels."""
        pixels = pixbuf.get_pixels()
        channels = pixbuf.get_n_channels()
        stride = pixbuf.get_rowstride()
        image_width = pixbuf.get_width()
        image_height = pixbuf.get_height()

        best_rgb = (0.55, 0.72, 0.58)
        best_score = -1.0
        step_x = max(1, image_width // 48)
        step_y = max(1, image_height // 48)

        for y in range(step_y // 2, image_height, step_y):
            row = y * stride
            for x in range(step_x // 2, image_width, step_x):
                offset = row + x * channels
                r, g, b = (pixels[offset + i] / 255.0 for i in range(3))
                h, saturation, value = colorsys.rgb_to_hsv(r, g, b)
                luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b

                if value < 0.22 or value > 0.94 or saturation < 0.24:
                    continue

                score = saturation * (1.0 - abs(luminance - 0.56))
                if score > best_score:
                    best_score = score
                    # Keep the artwork's hue, but make the accent softer
                    # and bright enough to remain legible on the dark UI.
                    best_rgb = colorsys.hsv_to_rgb(
                        h,
                        min(0.48, max(0.28, saturation * 0.62)),
                        0.86
                    )

        return tuple(best_rgb)

    def _set_accent(self, rgb):
        self.accent = tuple(max(0.0, min(1.0, c)) for c in rgb)
        self.accent_hex = "#%02x%02x%02x" % tuple(
            round(channel * 255) for channel in self.accent
        )
        self._apply_css()
        self.canvas.queue_draw()

    def set_artwork(self, path):
        if not path or not os.path.isfile(path):
            return

        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
            self.artwork = pixbuf
            self.artwork_path = path
            self._set_accent(self._extract_accent(pixbuf))

            mini = pixbuf.scale_simple(
                42,
                42,
                GdkPixbuf.InterpType.BILINEAR
            )
            self.mini_cover.set_from_pixbuf(mini)

            self.canvas.queue_draw()

        except Exception as error:
            print("Theòs: fullscreen artwork error:", error)

    # --------------------------------------------------
    # Lyrics data
    #
    # Accepted formats:
    # (timestamp, roman_text)
    # (timestamp, devanagari_text, roman_transliteration)
    # --------------------------------------------------

    @staticmethod
    def _is_devanagari(text):
        return any(
            "\u0900" <= char <= "\u097f"
            for char in str(text)
        )

    def set_lyrics(self, lines):
        parsed = []

        for item in lines or []:
            try:
                timestamp = float(item[0])

                if len(item) >= 3:
                    main_text = str(item[1] or "")
                    roman_text = str(item[2] or "")
                else:
                    text = str(item[1] or "")
                    main_text = text
                    roman_text = ""

                parsed.append(
                    (timestamp, main_text, roman_text)
                )

            except (TypeError, ValueError, IndexError):
                continue

        self.lyrics = sorted(
            parsed,
            key=lambda item: item[0]
        )

        self.current_index = self._find_current_index(
            self.position
        )
        self.lyric_intro_started = time.monotonic()
        self.transition_from = self.current_index
        self.transition_to = self.current_index
        self.transitioning = False

        self.canvas.queue_draw()

    # --------------------------------------------------
    # Playback interpolation and lyric synchronization
    # --------------------------------------------------

    def _find_current_index(self, position):
        index = -1

        for i, item in enumerate(self.lyrics):
            if item[0] <= position:
                index = i
            else:
                break

        return index

    def set_position(self, position):
        position = float(position)

        if position < 0:
            self.playing = False
            self.position = max(0.0, self.position)
            self._update_progress()
            self.canvas.queue_draw()
            return

        self.playing = True
        self.anchor_position = position
        self.anchor_time = time.monotonic()
        self.position = position

        new_index = self._find_current_index(position)

        if new_index != self.current_index:
            self._change_active_line(new_index)

        self._update_progress()
        self._start_tick()

    def _start_tick(self):
        if not self.tick_active:
            self.tick_active = True
            GLib.timeout_add(40, self._tick)

    def _tick(self):
        now = time.monotonic()

        if self.playing:
            self.position = (
                self.anchor_position
                + now - self.anchor_time
            )

            new_index = self._find_current_index(self.position)

            if new_index != self.current_index:
                self._change_active_line(new_index)

            self._update_progress()

        if self.transitioning:
            if now - self.transition_started >= self.transition_duration:
                self.transitioning = False

        self.canvas.queue_draw()

        track_fading = bool(
            self.previous_track_lyrics
            and self.track_exit_started
            and now - self.track_exit_started < self.track_exit_duration
        )
        if self.playing or self.transitioning or track_fading:
            return True

        if self.previous_track_lyrics:
            self.previous_track_lyrics = []
            self.track_exit_started = 0.0

        self.tick_active = False
        return False

    def _change_active_line(self, new_index):
        old_index = self.current_index
        self.current_index = new_index

        if old_index < 0 or new_index < 0:
            self.transition_from = new_index
            self.transition_to = new_index
            self.transitioning = False
            return

        self.transition_from = old_index
        self.transition_to = new_index
        self.transition_started = time.monotonic()
        self.transitioning = True
        self._start_tick()

    def _animation_progress(self):
        if not self.transitioning:
            return 1.0

        elapsed = time.monotonic() - self.transition_started
        progress = min(
            1.0,
            elapsed / self.transition_duration
        )

        # Smoothstep easing avoids the slightly abrupt start/stop of a
        # simple linear slide while keeping the transition responsive.
        return progress * progress * (3.0 - 2.0 * progress)

    @staticmethod
    def _row_opacity(row):
        """Give nearby lines a smooth, readable depth hierarchy."""
        distance = abs(row)

        if distance == 0:
            return 1.0
        if distance == 1:
            return 0.80
        if distance == 2:
            return 0.57
        if distance == 3:
            return 0.34

        return 0.0

    def _word_progress(self, index):
        if index < 0 or index >= len(self.lyrics):
            return 0.0

        start = self.lyrics[index][0]

        if index + 1 < len(self.lyrics):
            end = self.lyrics[index + 1][0]
        else:
            end = start + 4.0

        duration = max(0.5, end - start)
        elapsed = max(0.0, self.position - start)

        return max(0.0, min(1.0, elapsed / duration))

    # --------------------------------------------------
    # Cairo / Pango drawing helpers
    # --------------------------------------------------

    @staticmethod
    def _make_layout(cr, text, size, bold=False, italic=False,
                     family="Noto Sans"):
        layout = PangoCairo.create_layout(cr)

        font = Pango.FontDescription()
        font.set_family(family)
        font.set_absolute_size(size * Pango.SCALE)

        if bold:
            font.set_weight(Pango.Weight.BOLD)

        if italic:
            font.set_style(Pango.Style.ITALIC)

        layout.set_font_description(font)
        layout.set_single_paragraph_mode(True)
        layout.set_text(str(text), -1)

        return layout

    def _draw_centered_text(
        self,
        cr,
        text,
        center_x,
        y,
        size,
        color,
        bold=False,
        italic=False,
        family="Noto Sans",
        max_width=None
    ):
        layout = self._make_layout(
            cr,
            text,
            size,
            bold=bold,
            italic=italic,
            family=family
        )

        if max_width:
            layout.set_width(int(max_width * Pango.SCALE))
            layout.set_alignment(Pango.Alignment.CENTER)
            layout.set_ellipsize(Pango.EllipsizeMode.END)

        width, height = layout.get_pixel_size()

        cr.move_to(center_x - width / 2, y)
        cr.set_source_rgba(*color)
        PangoCairo.show_layout(cr, layout)

        return width, height

    def _draw_karaoke_text(
        self,
        cr,
        text,
        center_x,
        y,
        size,
        progress,
        color_muted,
        color_active,
        family="Noto Sans",
        max_width=None
    ):
        layout = self._make_layout(
            cr,
            text,
            size,
            bold=True,
            family=family
        )

        if max_width:
            layout.set_width(int(max_width * Pango.SCALE))
            layout.set_alignment(Pango.Alignment.CENTER)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)

        width, height = layout.get_pixel_size()
        layout_width = max_width if max_width else width
        x = center_x - layout_width / 2

        cr.move_to(x, y)
        cr.set_source_rgba(*color_muted)
        PangoCairo.show_layout(cr, layout)

        reveal_width = layout_width * max(
            0.0,
            min(1.0, progress)
        )

        cr.save()
        cr.rectangle(
            x,
            y - 3,
            reveal_width,
            height + 8
        )
        cr.clip()

        cr.move_to(x, y)
        cr.set_source_rgba(*color_active)
        PangoCairo.show_layout(cr, layout)
        cr.restore()

    # --------------------------------------------------
    # Artwork background and gradient
    # --------------------------------------------------

    def _draw_artwork(self, cr, width, height):
        # Extend the cover beneath the lyric column. The fade is painted
        # over the image itself, so there is no exposed hard image edge.
        artwork_width = width * 0.84
        fade_start = width * 0.30
        fade_end = width * 0.86

        cr.set_source_rgb(0, 0, 0)
        cr.paint()

        if self.artwork:
            image_width = self.artwork.get_width()
            image_height = self.artwork.get_height()

            scale = max(
                artwork_width / image_width,
                height / image_height
            )

            scaled_width = image_width * scale
            scaled_height = image_height * scale

            x = (artwork_width - scaled_width) / 2
            y = (height - scaled_height) / 2

            cr.save()
            cr.rectangle(0, 0, artwork_width, height)
            cr.clip()

            cr.translate(x, y)
            cr.scale(scale, scale)
            Gdk.cairo_set_source_pixbuf(
                cr,
                self.artwork,
                0,
                0
            )
            cr.paint()
            cr.restore()

        else:
            cr.set_source_rgb(0.10, 0.10, 0.10)
            cr.rectangle(0, 0, artwork_width, height)
            cr.fill()

        # Long, smooth fade: retain the cover on the left, progressively
        # darken it behind the lyrics, and reach solid black past the text.
        cairo = __import__("cairo")
        gradient = cairo.LinearGradient(
            fade_start,
            0,
            fade_end,
            0
        )

        gradient.add_color_stop_rgba(0.00, 0.0, 0.0, 0.0, 0.00)
        gradient.add_color_stop_rgba(0.20, 0.0, 0.0, 0.0, 0.08)
        gradient.add_color_stop_rgba(0.42, 0.0, 0.0, 0.0, 0.28)
        gradient.add_color_stop_rgba(0.64, 0.0, 0.0, 0.0, 0.62)
        gradient.add_color_stop_rgba(0.84, 0.0, 0.0, 0.0, 0.90)
        gradient.add_color_stop_rgba(1.00, 0.0, 0.0, 0.0, 1.00)

        cr.set_source(gradient)
        cr.rectangle(
            fade_start,
            0,
            fade_end - fade_start,
            height
        )
        cr.fill()

    # --------------------------------------------------
    # Seven-line lyrics renderer
    # --------------------------------------------------

    def _draw_lyrics(self, cr, width, height):
        if not self.lyrics:
            self._draw_centered_text(
                cr,
                "Waiting for synchronized lyrics...",
                width * 0.75,
                height * 0.48,
                20,
                (0.65, 0.65, 0.65, 0.65),
                max_width=width * 0.42
            )
            return

        if self.current_index < 0:
            if self.previous_track_lyrics and self.track_exit_started:
                elapsed = time.monotonic() - self.track_exit_started
                fade = max(0.0, 1.0 - elapsed / self.track_exit_duration)
                old_lines = self.previous_track_lyrics
                old_index = min(
                    range(len(old_lines)),
                    key=lambda i: abs(old_lines[i][0] - self.position)
                ) if old_lines else -1
                if old_index >= 0:
                    center_x = width * 0.75
                    center_y = height * 0.49
                    spacing = min(91, height * 0.119)
                    max_text_width = width * 0.43
                    for row in range(-3, 4):
                        index = old_index + row
                        if 0 <= index < len(old_lines):
                            y = center_y + row * spacing + (1.0 - fade) * 8.0
                            self._draw_centered_text(
                                cr, old_lines[index][1], center_x, y,
                                28 if row == 0 else 23,
                                (0.70, 0.70, 0.70, fade),
                                bold=True, max_width=max_text_width
                            )
                return

            self._draw_centered_text(
                cr,
                "♪",
                width * 0.75,
                height * 0.48,
                32,
                (0.75, 0.75, 0.75, 0.65)
            )
            return

        progress = self._animation_progress()
        old_index = self.transition_from
        new_index = self.transition_to

        if not self.transitioning:
            old_index = new_index = self.current_index

        visible = set()
        for index in range(old_index - 3, old_index + 4):
            visible.add(index)
        for index in range(new_index - 3, new_index + 4):
            visible.add(index)

        center_x = width * 0.75
        center_y = height * 0.49
        spacing = min(91, height * 0.119)
        max_text_width = width * 0.43

        # Keep transitions lightweight: render each lyric row once per frame.
        # The compact player uses a short crossfade, so fullscreen follows suit.
        def draw_line(main_text, roman_text, lyric_index, y, active_style, alpha):
            if alpha <= 0.005:
                return

            if self._is_devanagari(main_text):
                main_size = 34 if active_style else 29
                family = "Noto Sans Devanagari"
            else:
                main_size = 28 if active_style else 23
                family = "Noto Sans"

            if active_style:
                self._draw_karaoke_text(
                    cr, main_text, center_x, y, main_size,
                    self._word_progress(lyric_index),
                    (0.58, 0.58, 0.58, alpha),
                    (1.0, 1.0, 1.0, alpha),
                    family=family,
                    max_width=max_text_width
                )
            else:
                self._draw_centered_text(
                    cr, main_text, center_x, y, main_size,
                    (0.70, 0.70, 0.70, alpha),
                    bold=True,
                    family=family,
                    max_width=max_text_width
                )

            if roman_text:
                offset = 43 if self._is_devanagari(main_text) else 37
                self._draw_centered_text(
                    cr, roman_text, center_x, y + offset, 14,
                    (0.67, 0.67, 0.67, alpha * 0.90),
                    italic=True,
                    max_width=max_text_width
                )

        for index in sorted(visible):
            if index < 0 or index >= len(self.lyrics):
                continue

            old_row = index - old_index
            new_row = index - new_index
            old_opacity = self._row_opacity(old_row)
            new_opacity = self._row_opacity(new_row)
            row_opacity = old_opacity * (1.0 - progress) + new_opacity * progress

            if row_opacity < 0.015:
                continue

            old_y = center_y + old_row * spacing
            new_y = center_y + new_row * spacing
            y = old_y * (1.0 - progress) + new_y * progress

            # A single render per row avoids drawing both active and inactive
            # text into Cairo groups on every animation frame.
            active_strength = (
                (1.0 - progress if index == old_index else 0.0)
                + (progress if index == new_index else 0.0)
            ) if self.transitioning else (
                1.0 if index == self.current_index else 0.0
            )

            active = active_strength >= 0.5
            y -= 3.0 * active_strength

            main_text = self.lyrics[index][1]
            roman_text = self.lyrics[index][2]
            draw_line(
                main_text, roman_text, index, y, active,
                row_opacity
            )

    # --------------------------------------------------
    # Main draw
    # --------------------------------------------------

    def _draw(self, widget, cr):
        allocation = widget.get_allocation()
        width = allocation.width
        height = allocation.height

        self._draw_artwork(cr, width, height)
        self._draw_lyrics(cr, width, height)

        return False

    # --------------------------------------------------
    # Progress and controls
    # --------------------------------------------------

    @staticmethod
    def _format_time(seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60}:{seconds % 60:02d}"

    def _update_progress(self):
        if self.duration > 0:
            fraction = self.position / self.duration
            self.progress.set_fraction(
                max(0.0, min(1.0, fraction))
            )
            self.remaining_label.set_text(
                "-" + self._format_time(
                    self.duration - self.position
                )
            )
        else:
            self.progress.set_fraction(0)
            self.remaining_label.set_text("--:--")

        self.elapsed_label.set_text(
            self._format_time(self.position)
        )

        icon = (
            "media-playback-pause-symbolic"
            if self.playing
            else "media-playback-start-symbolic"
        )

        self.play_button.set_image(
            Gtk.Image.new_from_icon_name(
                icon,
                Gtk.IconSize.BUTTON
            )
        )

        self.play_button.set_tooltip_text(
            "Pause" if self.playing else "Play"
        )

    def _toggle_fullscreen(self, *_):
        if self.window.is_fullscreen():
            self.window.unfullscreen()
        else:
            self.window.fullscreen()

    def _show_options(self, button):
        menu = Gtk.Menu()

        hide = Gtk.MenuItem(label="Close fullscreen player")
        hide.connect("activate", lambda *_: self.hide())
        menu.append(hide)

        menu.show_all()
        menu.popup_at_widget(
            button,
            Gdk.Gravity.SOUTH_EAST,
            Gdk.Gravity.NORTH_EAST,
            None
        )

    # --------------------------------------------------
    # Window lifecycle
    # --------------------------------------------------

    def show(self):
        self.window.show_all()
        self.window.fullscreen()
        self.window.present()
        self.canvas.queue_draw()

    def hide(self):
        self.window.hide()

    def toggle(self):
        if self.window.get_visible():
            self.hide()
        else:
            self.show()

    def _on_key(self, _window, event):
        if event.keyval == Gdk.KEY_Escape:
            self.hide()
            return True

        if event.keyval == Gdk.KEY_F11:
            self._toggle_fullscreen()
            return True

        return False

    def _on_delete(self, *_):
        self.hide()
        return True
