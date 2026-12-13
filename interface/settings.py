import wx

from core.settings import settings
from interface.base import (BasePage, add_labeled, add_path_row, choose_directory, confirm, make_button,
                            make_check, show_info)


class SettingsPage(BasePage):
    title = "Settings"

    def build(self):
        root = wx.BoxSizer(wx.VERTICAL)
        self.book = wx.Notebook(self, name="Setting groups")
        self.build_speech()
        self.build_history()
        self.build_exe()
        self.build_general()
        root.Add(self.book, 1, wx.EXPAND | wx.ALL, 4)
        row = wx.BoxSizer(wx.HORIZONTAL)
        make_button(self, "Save settings", self.save, row)
        make_button(self, "Reset to defaults", self.reset, row)
        root.Add(row, 0)
        self.SetSizer(root)
        self.first_focus = self.book

    def make_tab(self, title):
        panel = wx.Panel(self.book)
        sizer = wx.BoxSizer(wx.VERTICAL)
        panel.SetSizer(sizer)
        self.book.AddPage(panel, title)
        return panel, sizer

    def spin(self, panel, sizer, label, low, high):
        return add_labeled(panel, sizer, label, lambda p: wx.SpinCtrl(p, min=low, max=high, initial=low))

    def build_speech(self):
        panel, sizer = self.make_tab("Screen reader")
        self.speech_on = make_check(panel, "Enable speech announcements", sizer)
        self.speech_results = make_check(panel, "Announce task results", sizer)
        self.speech_errors = make_check(panel, "Announce errors", sizer)
        self.speech_progress = make_check(panel, "Announce task start and progress of long tasks", sizer)
        self.speech_interval = self.spin(panel, sizer, "Progress announcement interval, seconds", 5, 3600)
        make_button(panel, "Test speech", self.test_speech, sizer)

    def build_history(self):
        panel, sizer = self.make_tab("Task history")
        self.history_on = make_check(panel, "Save task history", sizer)
        self.history_output = make_check(panel, "Also save task output", sizer)
        self.history_max = self.spin(panel, sizer, "Maximum number of records to keep", 10, 5000)

    def build_exe(self):
        panel, sizer = self.make_tab("EXE defaults")
        self.exe_onefile = make_check(panel, "Create a single file by default", sizer)
        self.exe_windowed = make_check(panel, "Hide the console window by default", sizer)
        self.exe_upx = make_check(panel, "Use UPX by default", sizer)
        self.exe_clean = make_check(panel, "Clear the cache by default", sizer)
        self.exe_output = add_path_row(panel, sizer, "Default output folder", "Choose output folder", self.pick_output)

    def build_general(self):
        panel, sizer = self.make_tab("General")
        self.confirm_exit = make_check(panel, "Ask for confirmation on exit", sizer)
        self.unused_days = self.spin(panel, sizer, "Number of days without use before a virtual environment counts as unused", 1, 3650)
        self.env_root = add_path_row(panel, sizer, "Default folder for virtual environments", "Choose environment folder", self.pick_env_root)

    def first_show(self):
        self.load()

    def activated(self):
        self.load()

    def pick_output(self):
        path = choose_directory(self, "Choose the output folder", self.exe_output.GetValue())
        if path:
            self.exe_output.SetValue(path)

    def pick_env_root(self):
        path = choose_directory(self, "Choose the environment folder", self.env_root.GetValue())
        if path:
            self.env_root.SetValue(path)

    def load(self):
        get = settings.get
        self.speech_on.SetValue(get("speech.enabled", True))
        self.speech_results.SetValue(get("speech.announce_results", True))
        self.speech_errors.SetValue(get("speech.announce_errors", True))
        self.speech_progress.SetValue(get("speech.announce_progress", True))
        self.speech_interval.SetValue(int(get("speech.progress_interval", 30)))
        self.history_on.SetValue(get("history.enabled", True))
        self.history_output.SetValue(get("history.keep_output", True))
        self.history_max.SetValue(int(get("history.max_items", 200)))
        self.exe_onefile.SetValue(get("exe_defaults.onefile", True))
        self.exe_windowed.SetValue(get("exe_defaults.windowed", False))
        self.exe_upx.SetValue(get("exe_defaults.upx", False))
        self.exe_clean.SetValue(get("exe_defaults.clean", True))
        self.exe_output.SetValue(get("exe_defaults.output_dir", ""))
        self.confirm_exit.SetValue(get("ui.confirm_exit", True))
        self.unused_days.SetValue(int(get("cleanup.unused_days", 60)))
        self.env_root.SetValue(get("env_root", ""))

    def save(self):
        put = lambda key, value: settings.set(key, value, save=False)
        put("speech.enabled", self.speech_on.GetValue())
        put("speech.announce_results", self.speech_results.GetValue())
        put("speech.announce_errors", self.speech_errors.GetValue())
        put("speech.announce_progress", self.speech_progress.GetValue())
        put("speech.progress_interval", self.speech_interval.GetValue())
        put("history.enabled", self.history_on.GetValue())
        put("history.keep_output", self.history_output.GetValue())
        put("history.max_items", self.history_max.GetValue())
        put("exe_defaults.onefile", self.exe_onefile.GetValue())
        put("exe_defaults.windowed", self.exe_windowed.GetValue())
        put("exe_defaults.upx", self.exe_upx.GetValue())
        put("exe_defaults.clean", self.exe_clean.GetValue())
        put("exe_defaults.output_dir", self.exe_output.GetValue().strip())
        put("ui.confirm_exit", self.confirm_exit.GetValue())
        put("cleanup.unused_days", self.unused_days.GetValue())
        put("env_root", self.env_root.GetValue().strip())
        settings.save()
        self.say("Settings saved.", True)

    def reset(self):
        if confirm(self, "Reset all settings to defaults? Projects, profiles and saved commands will also be reset.", "Reset to defaults"):
            settings.reset()
            self.load()
            self.say("Settings were reset to defaults.", True)

    def test_speech(self):
        if not self.ctx.speech.available:
            self.say("accessible_output2 is unavailable.")
            show_info(self, "accessible_output2 could not be loaded. The program will continue to work without speech.")
            return
        self.ctx.speech.speak("Speech is working.", True, True)
