import re

import wx

from core import package_manager as pm
from core.dependency_manager import DependencyError, load_graph
from interface.actions import uninstall_flow
from interface.base import (BasePage, TaskOutput, add_labeled, ask_choice, ask_text, confirm, fill_list,
                            make_button, make_list, open_file_dialog, run_bg, save_file_dialog,
                            selected_indexes, show_error, show_info)
from interface.dialogs import show_text


class PackagesPage(BasePage):
    title = "Package Manager"

    def build(self):
        self.packages = []
        self.view = []
        self.outdated = {}
        self.timer = None
        root = wx.BoxSizer(wx.VERTICAL)
        self.filter = add_labeled(self, root, "Search installed packages", lambda p: wx.TextCtrl(p))
        self.filter.Bind(wx.EVT_TEXT, lambda event: self.apply_filter(True))
        self.list = add_labeled(self, root, "Installed packages",
                                lambda p: make_list(p, [("Package", 280), ("Version", 120), ("Latest version", 140)], "Installed packages"), 3)
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_list_key)
        self.specs = add_labeled(self, root, "Packages to install. Separate with spaces, use name==1.2.3 for a version",
                                 lambda p: wx.TextCtrl(p))
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Install", self.install, row)
        make_button(self, "Remove selected", self.uninstall, row)
        make_button(self, "Upgrade selected", self.upgrade, row)
        make_button(self, "Downgrade", self.downgrade, row)
        make_button(self, "Package info", self.details, row)
        make_button(self, "Refresh list", lambda: self.refresh(True), row)
        make_button(self, "Check for updates", self.check_updates, row)
        make_button(self, "Search PyPI", self.pypi_search, row)
        make_button(self, "Create requirements.txt", self.export_requirements, row)
        make_button(self, "Import requirements.txt", self.import_requirements, row)
        make_button(self, "Upgrade pip", self.upgrade_pip, row)
        make_button(self, "Clear pip cache", self.purge_cache, row)
        root.Add(row, 0, wx.EXPAND)
        self.output = add_labeled(self, root, "Last task output", lambda p: TaskOutput(p, "Last task output"), 2)
        self.SetSizer(root)
        self.first_focus = self.filter

    def first_show(self):
        self.refresh()

    def refresh(self, announce=False):
        python = self.python() if announce else self.ctx.python_exe
        if not python:
            return
        run_bg(lambda: pm.list_installed(python), lambda data: self.listed(data, announce), self.fail)

    def listed(self, data, announce):
        self.packages = data
        self.apply_filter()
        if announce:
            self.say("%d packages listed." % len(data))

    def apply_filter(self, announce=False):
        needle = self.filter.GetValue().strip().lower()
        self.view = [p for p in self.packages if needle in p[0].lower()]
        fill_list(self.list, [(n, v, self.outdated.get(pm.normalize(n), "")) for n, v in self.view])
        if announce and needle:
            if self.timer is not None:
                self.timer.Stop()
            self.timer = wx.CallLater(900, self.announce_count)

    def announce_count(self):
        try:
            self.say("%d packages found." % len(self.view))
        except RuntimeError:
            pass

    def selected_names(self):
        return [self.view[i][0] for i in selected_indexes(self.list) if i < len(self.view)]

    def target_names(self):
        names = self.selected_names()
        if names:
            return names
        try:
            return [pm.base_name(s) for s in pm.parse_specs(self.specs.GetValue())]
        except pm.PackageError:
            return []

    def on_list_key(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_DELETE:
            self.uninstall()
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.details()
        else:
            event.Skip()

    def after_change(self, task):
        if task.returncode == 0:
            self.refresh()

    def install(self):
        python = self.python()
        if not python:
            return
        try:
            specs = pm.parse_specs(self.specs.GetValue())
        except pm.PackageError as exc:
            show_error(self, str(exc))
            return
        if not specs:
            show_info(self, "Enter the names of the packages to install.")
            self.specs.SetFocus()
            return
        self.run_task("Install package: " + " ".join(specs), pm.install_args(python, specs),
                      explain="pip", after=self.after_change, output=self.output)

    def uninstall(self):
        python = self.python()
        if not python:
            return
        names = self.target_names()
        if not names:
            show_info(self, "Select the packages to remove from the list.")
            return
        uninstall_flow(self, python, names, self.after_change, self.output)

    def upgrade(self):
        python = self.python()
        if not python:
            return
        names = self.target_names()
        if not names:
            show_info(self, "Select the packages to upgrade from the list.")
            return
        self.run_task("Upgrade package: " + " ".join(names), pm.install_args(python, names, upgrade=True),
                      explain="pip", after=self.after_change, output=self.output)

    def downgrade(self):
        python = self.python()
        names = self.selected_names()
        if not python:
            return
        if len(names) != 1:
            show_info(self, "Select a single package to downgrade.")
            return
        name = names[0]
        run_bg(lambda: pm.pypi_lookup(name), lambda info: self.pick_version(python, name, info),
               lambda exc: self.pick_version(python, name, None))

    def pick_version(self, python, name, info):
        version = ""
        if info and info["versions"]:
            versions = info["versions"][:80]
            index = ask_choice(self, "Choose a version for package %s" % name, "Downgrade", versions)
            if index >= 0:
                version = versions[index]
        else:
            version = ask_text(self, "Could not reach PyPI. Enter the version to install:", "Downgrade")
        if not version:
            return
        self.run_task("Change version: %s==%s" % (name, version), pm.install_args(python, ["%s==%s" % (name, version)]),
                      explain="pip", after=self.after_change, output=self.output)

    def details(self):
        python = self.python()
        names = self.selected_names()
        if not python:
            return
        if len(names) != 1:
            show_info(self, "Select a single package to view its information.")
            return
        name = names[0]

        def collect():
            text = pm.show_text(python, name)
            try:
                graph = load_graph(python)
                node = graph.get(pm.normalize(name))
                if node:
                    users = [n["name"] for n in graph.values() if pm.normalize(name) in n["requires"]]
                    text += "\n\nRequires: " + (", ".join(node["requires"]) or "none")
                    text += "\nRequired by: " + (", ".join(sorted(users)) or "none")
            except DependencyError:
                pass
            return text

        run_bg(collect, lambda text: show_text(self, "Package info: " + name, text), self.fail)

    def check_updates(self):
        python = self.python()
        if not python:
            return
        self.say("Checking for updates.")
        run_bg(lambda: pm.list_outdated(python), self.updates_ready, self.fail)

    def updates_ready(self, data):
        self.outdated = data
        self.apply_filter()
        if not data:
            self.say("All packages are up to date.")
            return
        installed = {pm.normalize(n): (n, v) for n, v in self.packages}
        names = []
        lines = []
        for key, latest in sorted(data.items()):
            name, current = installed.get(key, (key, "?"))
            names.append(name)
            lines.append("%s: %s -> %s" % (name, current, latest))
        self.say("Updates are available for %d packages." % len(data))
        message = "Updates are available for %d packages:\n%s\n\nUpgrade them now?" % (len(data), "\n".join(lines))
        if not confirm(self, message, "Updates", True):
            return
        python = self.python()
        if not python:
            return
        for key in data:
            self.outdated.pop(key, None)
        self.run_task("Upgrade package: " + " ".join(names), pm.install_args(python, names, upgrade=True),
                      explain="pip", after=self.after_change, output=self.output)

    def pypi_search(self):
        name = ask_text(self, "Exact name of the package to search for on PyPI:", "Search PyPI", self.filter.GetValue().strip())
        if not name:
            return
        self.say("Searching PyPI.")
        run_bg(lambda: pm.pypi_lookup(name), lambda info: self.pypi_result(name, info), self.fail)

    def pypi_result(self, name, info):
        if info is None:
            show_info(self, "No package named '%s' was found on PyPI. Search works by exact name only." % name)
            return
        lines = [
            "Package: " + info["name"],
            "Latest release: " + info["version"],
            "Summary: " + info["summary"],
            "Required Python: " + (info["requires_python"] or "not specified"),
            "URL: " + info["home"],
            "",
            "Recent versions: " + ", ".join(info["versions"][:25]),
        ]
        self.specs.SetValue(info["name"])
        show_text(self, "PyPI: " + info["name"], "\n".join(lines))

    def export_requirements(self):
        python = self.python()
        if not python:
            return
        target = save_file_dialog(self, "Save requirements.txt", "requirements.txt", "Text file|*.txt",
                                  self.ctx.settings.get("last_project_dir", ""))
        if not target:
            return
        run_bg(lambda: pm.write_requirements(python, target),
               lambda count: self.say("%d packages were written to the requirements file." % count), self.fail)

    def import_requirements(self):
        python = self.python()
        if not python:
            return
        source = open_file_dialog(self, "Choose requirements.txt", "Text file|*.txt|All files|*.*",
                                  self.ctx.settings.get("last_project_dir", ""))
        if not source:
            return
        self.run_task("Install requirements: " + re.sub(r".*[\\/]", "", source), pm.requirements_args(python, source),
                      explain="pip", after=self.after_change, output=self.output)

    def upgrade_pip(self):
        python = self.python()
        if python:
            self.run_task("Upgrade pip", pm.upgrade_pip_args(python), explain="pip",
                          after=self.after_change, output=self.output)

    def purge_cache(self):
        python = self.python()
        if python and confirm(self, "Clear the pip cache?", "Cache"):
            self.run_task("Clear pip cache", pm.cache_purge_args(python), explain="pip", output=self.output)
