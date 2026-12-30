"""Optional GNOME/AppIndicator tray process; parent sends status lines on stdin."""
import os
import sys
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AyatanaAppIndicator3', '0.1')
from gi.repository import AyatanaAppIndicator3 as AppIndicator, GLib, Gtk

indicator = AppIndicator.Indicator.new('tinyasr-dictation', 'audio-input-microphone', AppIndicator.IndicatorCategory.APPLICATION_STATUS)
indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
menu = Gtk.Menu()
status_item = Gtk.MenuItem(label='TinyASR: starting')
status_item.set_sensitive(False)
menu.append(status_item)
menu.show_all()
indicator.set_menu(menu)


def on_input(source, condition):
    if condition & (GLib.IO_HUP | GLib.IO_ERR):
        Gtk.main_quit()
        return False
    line = sys.stdin.readline()
    if not line:
        Gtk.main_quit()
        return False
    status = line.strip()
    status_item.set_label('TinyASR: ' + status)
    indicator.set_icon_full('media-record' if status == 'listening' else 'audio-input-microphone', 'TinyASR: ' + status)
    return True


GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, on_input)
Gtk.main()
