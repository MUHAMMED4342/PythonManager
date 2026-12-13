import wx

from core import environment_manager as envs
from core.project_manager import list_projects
from core.python_manager import probe
from interface.base import BasePage, add_labeled, make_button, readonly_text, run_bg


class HomePage(BasePage):
    title = "Home"

    def build(self):
        root = wx.BoxSizer(wx.VERTICAL)
        self.summary = add_labeled(self, root, "Overall status", readonly_text, 1)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Choose Python interpreter", self.choose, row)
        make_button(self, "Refresh status", self.refresh, row)
        make_button(self, "Show keyboard shortcuts", self.shortcuts, row)
        root.Add(row, 0, wx.EXPAND)
        self.SetSizer(root)
        self.first_focus = self.summary

    def first_show(self):
        self.refresh()

    def activated(self):
        if self.loaded:
            self.show_lines(self.ctx.info_for(self.ctx.python_exe))

    def choose(self):
        self.ctx.frame.choose_interpreter()

    def shortcuts(self):
        self.ctx.frame.show_shortcuts()

    def refresh(self, announce=False):
        python = self.ctx.python_exe
        if not python:
            self.show_lines(None)
            return
        run_bg(lambda: self.ctx.info_for(python) or probe(python), self.show_lines)

    def show_lines(self, info):
        python = self.ctx.python_exe
        lines = []
        if not python:
            lines.append("No Python interpreter is selected. Choose one with Ctrl+Y.")
        elif info is not None:
            lines.append("Active interpreter: " + python)
            if info.available:
                lines.append("Python version: %s, %s" % (info.version, info.bits))
                lines.append("pip version: " + (info.pip or "not installed"))
                lines.append("Type: " + info.kind)
            else:
                lines.append("The interpreter could not be run: " + info.error)
        tasks = self.ctx.manager.tasks
        lines.append("Saved projects: %d" % len(list_projects()))
        lines.append("Virtual environments: %d" % len(envs.list_envs()))
        lines.append("Running tasks: %d" % len(self.ctx.manager.running_tasks()))
        if tasks:
            last = tasks[-1]
            lines.append("Last task: %s, %s" % (last.title, last.status))
        lines.append("Screen reader speech: " + ("available" if self.ctx.speech.available else "unavailable"))
        self.summary.SetValue("\n".join(lines))
        self.summary.SetInsertionPoint(0)
