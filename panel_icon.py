from gi.repository import Gtk, GdkPixbuf
import os


class PanelIcon:
    def __init__(self, overlay, fullscreen=None):
        self.overlay = overlay
        self.fullscreen = fullscreen
        self.icon = Gtk.StatusIcon()
        self.icon.set_title("Theòs Lyrics")
        self.icon.set_tooltip_text("Theòs · music companion")
        self.icon.set_from_icon_name("audio-x-generic")
        self.icon.connect("activate", lambda *_: self.overlay.toggle())
        self.icon.connect("popup-menu", self._popup)

    def start(self):
        self.icon.set_visible(True)

    def _popup(self, _icon, button, activate_time):
        menu = Gtk.Menu()

        compact = Gtk.MenuItem(label="Toggle compact lyrics")
        compact.connect("activate", lambda *_: self.overlay.toggle())
        menu.append(compact)

        fullscreen = Gtk.MenuItem(label="Open fullscreen player")
        fullscreen.set_sensitive(self.fullscreen is not None)
        fullscreen.connect(
            "activate",
            lambda *_: self.fullscreen.show() if self.fullscreen else None,
        )
        menu.append(fullscreen)

        menu.append(Gtk.SeparatorMenuItem())
        quit_item = Gtk.MenuItem(label="Quit Theòs")
        quit_item.connect("activate", lambda *_: Gtk.main_quit())
        menu.append(quit_item)

        menu.show_all()
        menu.popup(None, None, Gtk.StatusIcon.position_menu, self.icon, button, activate_time)

    def set_artwork(self, path):
        if path and os.path.isfile(path):
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 24, 24, True)
                self.icon.set_from_pixbuf(pixbuf)
                return
            except Exception:
                pass
        self.icon.set_from_icon_name("multimedia-player")
