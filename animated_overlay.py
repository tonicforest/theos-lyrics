import time

from styled_overlay import StyledLyricsOverlay


class AnimatedLyricsOverlay(StyledLyricsOverlay):

    def _animation_progress(self):
        if not self.transitioning:
            return 1.0

        elapsed = time.monotonic() - self.transition_started
        progress = min(1.0, elapsed / self.transition_duration)

        # Smooth ease-in-out.
        return progress * progress * (3.0 - 2.0 * progress)

    def _draw(self, widget, cr):
        width = self.window_width
        height = self.window_height

        cr.save()
        cr.set_operator(0)
        cr.paint()
        cr.restore()

        self._draw_background(cr, width, height)

        metadata = self.title

        if self.artist:
            metadata += "   ·   " + self.artist

        self._draw_text(
            cr, metadata, 24, 12,
            (0.73, 0.78, 0.89, 0.82)
        )

        cr.set_source_rgba(0.48, 0.65, 0.88, 0.55)
        cr.rectangle(width / 2 - 14, 53, 28, 1.5)
        cr.fill()

        if not self.lyrics:
            self._draw_text(
                cr,
                "Waiting for synchronized lyrics...",
                120, 17,
                (0.75, 0.79, 0.87, 0.65)
            )
            return False

        if self.current_index < 0:
            self._draw_text(
                cr, "♪", 125, 24,
                (0.57, 0.69, 0.88, 0.80)
            )
            return False

        transitioning = self.transitioning
        progress = self._animation_progress()

        old_index = self.transition_from
        new_index = self.transition_to

        if not transitioning:
            old_index = new_index = self.current_index

        visible = set()

        for i in range(old_index - 2, old_index + 3):
            visible.add(i)

        for i in range(new_index - 2, new_index + 3):
            visible.add(i)

        center_y = 145
        spacing = 39

        for i in sorted(visible):
            if i < 0 or i >= len(self.lyrics):
                continue

            old_row = i - old_index
            new_row = i - new_index

            old_opacity = self._row_opacity(old_row)
            new_opacity = self._row_opacity(new_row)

            opacity = (
                old_opacity * (1 - progress)
                + new_opacity * progress
            )

            if opacity <= 0.01:
                continue

            old_y = center_y + old_row * spacing
            new_y = center_y + new_row * spacing

            y = old_y * (1 - progress) + new_y * progress

            # A restrained drift: incoming line rises into place,
            # outgoing line continues slightly upwards.
            if transitioning:
                if i == new_index:
                    y += 6 * (1 - progress)
                elif i == old_index:
                    y -= 6 * progress

            lyric = str(self.lyrics[i][1] or "").strip()

            if not lyric:
                lyric = "♪"

            cr.save()
            cr.push_group()

            if i == self.current_index:
                word_progress = self._word_progress(i)

                self._draw_karaoke_line(
                    cr,
                    lyric,
                    y,
                    word_progress,
                    opacity
                )
            else:
                self._draw_text(
                    cr,
                    lyric,
                    y,
                    15,
                    (0.66, 0.72, 0.83, 1.0)
                )

            cr.pop_group_to_source()
            cr.paint_with_alpha(opacity)
            cr.restore()

        cr.set_source_rgba(0.43, 0.59, 0.81, 0.38)
        cr.rectangle(width / 2 - 7, 245, 14, 1)
        cr.fill()

        return False
