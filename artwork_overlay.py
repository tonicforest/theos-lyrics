import colorsys
import math
import time

import cairo
import gi

gi.require_version("GdkPixbuf", "2.0")

from gi.repository import GdkPixbuf, GLib

from overlay import LyricsOverlay


class ArtworkLyricsOverlay(LyricsOverlay):

    DEFAULT_PALETTE = (
        (0.16, 0.28, 0.55),
        (0.29, 0.17, 0.43),
    )

    def __init__(self):
        self.palette = self.DEFAULT_PALETTE
        self.palette_start = self.palette
        self.palette_target = self.palette
        self.palette_started = 0.0
        self.palette_duration = 0.55
        self.palette_tick_active = False

        super().__init__()

    # --------------------------------------------------
    # Artwork and palette
    # --------------------------------------------------

    def set_track(self, track):
        super().set_track(track)
        self._set_palette(self.DEFAULT_PALETTE)

    def set_artwork(self, path):
        if not path:
            return

        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                path, 48, 48, True
            )

            pixels = pixbuf.get_pixels()
            channels = pixbuf.get_n_channels()
            rowstride = pixbuf.get_rowstride()

            buckets = {}

            for y in range(0, 48, 2):
                for x in range(0, 48, 2):
                    offset = y * rowstride + x * channels

                    r = pixels[offset] / 255.0
                    g = pixels[offset + 1] / 255.0
                    b = pixels[offset + 2] / 255.0

                    hue, saturation, value = (
                        colorsys.rgb_to_hsv(r, g, b)
                    )

                    # Ignore nearly monochrome and extreme pixels.
                    if saturation < 0.22 or value < 0.12 or value > 0.96:
                        continue

                    bucket = int(hue * 24) % 24

                    if bucket not in buckets:
                        buckets[bucket] = []

                    buckets[bucket].append((saturation, value))

            if not buckets:
                return

            ranked = sorted(
                buckets.items(),
                key=lambda item: len(item[1]),
                reverse=True
            )

            primary_bin = ranked[0][0]
            secondary_bin = None

            for bucket, samples in ranked[1:]:
                distance = abs(bucket - primary_bin)
                distance = min(distance, 24 - distance)

                if distance >= 3:
                    secondary_bin = bucket
                    break

            primary = self._make_palette_color(
                primary_bin,
                buckets[primary_bin]
            )

            if secondary_bin is not None:
                secondary = self._make_palette_color(
                    secondary_bin,
                    buckets[secondary_bin]
                )
            else:
                secondary = self._make_palette_color(
                    (primary_bin + 4) % 24,
                    buckets[primary_bin]
                )

            self._set_palette((primary, secondary))

        except Exception as error:
            print("Theòs: could not extract artwork colours:", error)

    @staticmethod
    def _make_palette_color(hue_bin, samples):
        saturation = sum(s for s, _ in samples) / len(samples)
        value = sum(v for _, v in samples) / len(samples)

        hue = (hue_bin + 0.5) / 24.0

        saturation = max(0.48, min(0.82, saturation))
        value = max(0.25, min(0.46, value * 0.58))

        return colorsys.hsv_to_rgb(
            hue, saturation, value
        )

    def _set_palette(self, target):
        self.palette_start = self.palette
        self.palette_target = target
        self.palette_started = time.monotonic()

        if not self.palette_tick_active:
            self.palette_tick_active = True
            GLib.timeout_add(33, self._animate_palette)

    def _animate_palette(self):
        elapsed = time.monotonic() - self.palette_started

        progress = min(
            1.0,
            elapsed / self.palette_duration
        )

        # Smooth ease-in/ease-out.
        progress = progress * progress * (3 - 2 * progress)

        self.palette = tuple(
            tuple(
                start[channel] * (1 - progress)
                + target[channel] * progress
                for channel in range(3)
            )
            for start, target in zip(
                self.palette_start,
                self.palette_target
            )
        )

        self.canvas.queue_draw()

        if elapsed < self.palette_duration:
            return True

        self.palette = self.palette_target
        self.palette_tick_active = False
        self.canvas.queue_draw()
        return False

    # --------------------------------------------------
    # Artwork-driven background
    # --------------------------------------------------

    def _draw_radial_glow(
        self, cr, x, y, radius, color, strength
    ):
        glow = cairo.RadialGradient(
            x, y, 0,
            x, y, radius
        )

        glow.add_color_stop_rgba(
            0.0, *color, strength
        )
        glow.add_color_stop_rgba(
            0.38, *color, strength * 0.42
        )
        glow.add_color_stop_rgba(
            1.0, *color, 0.0
        )

        cr.set_source(glow)
        cr.paint()

    def _draw_background(self, cr, width, height):
        primary, secondary = self.palette

        self._rounded_rectangle(
            cr, 0, 0, width, height, 22
        )
        cr.clip()

        # Deep neutral base keeps the lyrics readable.
        cr.set_source_rgba(
            0.025, 0.030, 0.050, 0.985
        )
        cr.paint()

        # Main colour from the album artwork.
        self._draw_radial_glow(
            cr,
            width * 0.18,
            -height * 0.30,
            width * 0.62,
            primary,
            0.42
        )

        # Secondary artwork colour.
        self._draw_radial_glow(
            cr,
            width * 0.92,
            height * 0.42,
            width * 0.48,
            secondary,
            0.30
        )

        # A restrained central glow.
        center = tuple(
            (a + b) / 2
            for a, b in zip(primary, secondary)
        )

        self._draw_radial_glow(
            cr,
            width * 0.50,
            height * 0.55,
            width * 0.34,
            center,
            0.20
        )

        # Darken the lower edge.
        shade = cairo.LinearGradient(
            0, height * 0.48,
            0, height
        )
        shade.add_color_stop_rgba(
            0.0, 0.005, 0.008, 0.018, 0.0
        )
        shade.add_color_stop_rgba(
            1.0, 0.005, 0.008, 0.018, 0.48
        )

        cr.set_source(shade)
        cr.paint()

        # Artwork-coloured edge lighting.
        self._rounded_rectangle(
            cr, 0.5, 0.5,
            width - 1, height - 1, 22
        )

        edge = cairo.LinearGradient(
            0, 0, width, height
        )
        edge.add_color_stop_rgba(
            0.0, *primary, 0.48
        )
        edge.add_color_stop_rgba(
            0.42, 0.34, 0.43, 0.63, 0.12
        )
        edge.add_color_stop_rgba(
            1.0, *secondary, 0.38
        )

        cr.set_source(edge)
        cr.set_line_width(1)
        cr.stroke()

        # Subtle upper inner highlight.
        cr.set_source_rgba(
            0.82, 0.88, 1.0, 0.055
        )
        cr.set_line_width(1)
        cr.move_to(24, 1.5)
        cr.line_to(width - 24, 1.5)
        cr.stroke()
