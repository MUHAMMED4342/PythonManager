import wx

from core import dependency_manager as dm
from interface.actions import uninstall_flow
from interface.base import (BasePage, add_labeled, fill_list, make_button, make_list, readonly_text,
                            run_bg, selected_indexes, show_info)

MODES = ["All packages", "Not required by other packages", "With missing dependencies"]


class DependenciesPage(BasePage):
    title = "Dependency Analysis"

    def build(self):
        self.graph = {}
        self.users = {}
        self.absent = {}
        self.keys = []
        root = wx.BoxSizer(wx.VERTICAL)
        self.mode = add_labeled(self, root, "View", lambda p: wx.Choice(p, choices=MODES))
        self.mode.SetSelection(0)
        self.mode.Bind(wx.EVT_CHOICE, lambda event: self.apply())
        columns = [("Package", 260), ("Version", 110), ("Requires", 110), ("Required by", 110)]
        self.list = add_labeled(self, root, "Packages", lambda p: make_list(p, columns, "Packages"), 2)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda event: self.show_detail())
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda event: self.speak_detail())
        self.detail = add_labeled(self, root, "Dependencies of the selected package", readonly_text, 1)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Refresh dependencies", lambda: self.refresh(True), row)
        make_button(self, "Run pip check", self.run_check, row)
        make_button(self, "Show missing dependencies", self.show_missing, row)
        make_button(self, "Remove selected", self.remove, row)
        root.Add(row, 0, wx.EXPAND)
        self.result = add_labeled(self, root, "Result", readonly_text, 1)
        self.SetSizer(root)
        self.first_focus = self.mode

    def first_show(self):
        self.refresh()

    def refresh(self, announce=False):
        python = self.python() if announce else self.ctx.python_exe
        if python:
            run_bg(lambda: dm.load_graph(python), lambda graph: self.loaded_graph(graph, announce), self.fail)

    def loaded_graph(self, graph, announce):
        self.graph = graph
        self.users = dm.reverse_map(graph)
        self.absent = dm.missing(graph)
        self.apply()
        if announce:
            self.say("Dependencies of %d packages were resolved." % len(graph))

    def apply(self):
        mode = self.mode.GetSelection()
        if mode == 1:
            self.keys = dm.unused(self.graph)
        elif mode == 2:
            self.keys = sorted(self.absent)
        else:
            self.keys = sorted(self.graph)
        rows = []
        for key in self.keys:
            node = self.graph[key]
            rows.append((node["name"], node["version"], len(node["requires"]), len(self.users.get(key, []))))
        fill_list(self.list, rows)
        if not rows:
            self.detail.SetValue("")

    def detail_text(self, key):
        node = self.graph[key]
        parts = ["%s %s" % (node["name"], node["version"])]
        if node["summary"]:
            parts.append("Summary: " + node["summary"])
        parts.append("Requires: " + (", ".join(node["requires"]) or "none"))
        parts.append("Required by: " + (", ".join(sorted(self.users.get(key, []))) or "none"))
        if key in self.absent:
            parts.append("Missing: " + ", ".join(self.absent[key]))
        return "\n".join(parts)

    def current_key(self):
        picked = selected_indexes(self.list)
        if picked and picked[0] < len(self.keys):
            return self.keys[picked[0]]
        return None

    def show_detail(self):
        key = self.current_key()
        if key:
            self.detail.SetValue(self.detail_text(key))
            self.detail.SetInsertionPoint(0)

    def speak_detail(self):
        key = self.current_key()
        if key:
            self.say(self.detail_text(key).replace("\n", ". "), True)

    def run_check(self):
        python = self.python()
        if not python:
            return
        self.say("Running pip check.")
        run_bg(lambda: dm.pip_check(python), self.checked, self.fail)

    def checked(self, outcome):
        ok, text = outcome
        self.result.SetValue(text)
        self.result.SetInsertionPoint(0)
        self.say("No dependency problems found." if ok else "Dependency problems were found. Read the result field.")

    def show_missing(self):
        if not self.graph:
            show_info(self, "Dependencies must be loaded first.")
            return
        if not self.absent:
            text = "No missing dependencies found."
        else:
            text = "\n".join("%s requires the following, which are not installed: %s" % (self.graph[k]["name"], ", ".join(v))
                             for k, v in sorted(self.absent.items()))
        self.result.SetValue(text)
        self.result.SetInsertionPoint(0)
        self.say(text if len(text) < 120 else "%d packages have missing dependencies. Read the result field." % len(self.absent))

    def remove(self):
        python = self.python()
        picked = [self.graph[self.keys[i]]["name"] for i in selected_indexes(self.list) if i < len(self.keys)]
        if not python:
            return
        if not picked:
            show_info(self, "Select the packages to remove from the list.")
            return
        uninstall_flow(self, python, picked, lambda task: self.refresh() if task.returncode == 0 else None)
