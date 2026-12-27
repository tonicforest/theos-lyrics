import cairo

from gi.repository import Pango, PangoCairo

from artwork_overlay import ArtworkLyricsOverlay


class StyledLyricsOverlay(ArtworkLyricsOverlay):

    def _draw_karaoke_line(self, cr, text, y, progress, opacity):
        layout = PangoCairo.create_layout(cr)

        font = Pango.FontDescription()
        font.set_family("Inter")
        font.set_absolute_size(22 * Pango.SCALE)
        font.set_weight(Pango.Weight.SEMIBOLD)

        layout.set_font_description(font)
        layout.set_single_paragraph_mode(True)
        layout.set_text(text, -1)

        text_width, text_height = layout.get_pixel_size()
        x = (self.window_width - text_width) / 2

        progress = max(0.0, min(1.0, progress))

        # Subtle shadow for separation from the background.
        cr.move_to(x, y + 1)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.16)
        PangoCairo.show_layout(cr, layout)

        # Unrevealed portion.
        cr.move_to(x, y)
        cr.set_source_rgba(0.54, 0.62, 0.75, 1.0)
        PangoCairo.show_layout(cr, layout)

        if progress <= 0:
            return

        # Soft ivory karaoke reveal.
        cr.save()
        cr.rectangle(
            x,
            y - 3,
            text_width * progress,
            text_height + 8
        )
        cr.clip()

        cr.move_to(x, y)
        cr.set_source_rgba(0.98, 0.97, 0.93, 1.0)
        PangoCairo.show_layout(cr, layout)

        cr.restore()

    def _draw_text(
        self, cr, text, y, size, color, bold=False
    ):
        # Slightly soften the surrounding lyric lines.
        if size == 15:
            color = (0.59, 0.66, 0.78, 0.92)

        layout = PangoCairo.create_layout(cr)

        font = Pango.FontDescription()
        font.set_family("Inter")
        font.set_absolute_size(size * Pango.SCALE)
        font.set_weight(
            Pango.Weight.BOLD if bold else Pango.Weight.NORMAL
        )

        layout.set_font_description(font)
        layout.set_width(
            int((self.window_width - 80) * Pango.SCALE)
        )
        layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        layout.set_single_paragraph_mode(True)
        layout.set_text(str(text), -1)

        cr.set_source_rgba(*color)
        cr.move_to(40, y)
        PangoCairo.show_layout(cr, layout)
