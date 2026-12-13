import sys
import threading
import time
import traceback

import wx

from core.paths import data_dir
from interface.context import AppContext
from interface.main_window import MainWindow


def install_hooks(ctx):
    log = data_dir() / "error.log"

    def record(text):
        try:
            with open(log, "a", encoding="utf-8") as handle:
                handle.write(time.strftime("%d.%m.%Y %H:%M:%S") + "\n" + text + "\n")
        except OSError:
            pass
        try:
            wx.CallAfter(ctx.speech.speak, "An unexpected error occurred. Details are in the error.log file.")
        except Exception:
            pass

    def hook(kind, value, tb):
        record("".join(traceback.format_exception(kind, value, tb)))

    def thread_hook(args):
        record("".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))

    sys.excepthook = hook
    threading.excepthook = thread_hook


def main():
    app = wx.App(False)
    app.SetAppName("Python Manager")
    ctx = AppContext()
    install_hooks(ctx)
    frame = MainWindow(ctx)
    frame.Show()
    app.MainLoop()


if __name__ == "__main__":
    main()
