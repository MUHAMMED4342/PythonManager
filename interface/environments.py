import os
from pathlib import Path

import wx

from core import environment_manager as em
from core import package_manager as pm
from core import project_manager as projects
from core.python_manager import probe
from interface.actions import uninstall_flow
from interface.base import (BasePage, TaskOutput, add_labeled, ask_choice, ask_text, choose_directory,
                            confirm, fill_list, make_button, make_list, open_file_dialog, run_bg,
                            selected_indexes, show_error, show_info)
from interface.dialogs import show_text


class EnvironmentsPage(BasePage):
    title = "Virtual Environments"

    def build(self):
        self.envs = []
        self.packages = []
        root = wx.BoxSizer(wx.VERTICAL)
        self.list = add_labeled(self, root, "Virtual environments",
                                lambda p: make_list(p, [("Name", 170), ("Python", 100), ("Folder", 460)], "Virtual environments", multi=False), 2)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Create new environment", self.create, row)
        make_button(self, "Add existing environment", self.add_existing, row)
        make_button(self, "Delete environment", self.delete, row)
        make_button(self, "Environment details", self.details, row)
        make_button(self, "Set as active interpreter", self.activate, row)
        make_button(self, "Associate with project", self.associate, row)
        make_button(self, "Open folder", self.open_folder, row)
        make_button(self, "Remove from list", self.unregister, row)
        root.Add(row, 0, wx.EXPAND)
        self.pkg_list = add_labeled(self, root, "Packages of the selected environment",
                                    lambda p: make_list(p, [("Package", 300), ("Version", 140)], "Packages of the selected environment"), 2)
        self.specs = add_labeled(self, root, "Packages to install into the environment. Separate with spaces", lambda p: wx.TextCtrl(p))
        row2 = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "List packages", self.list_packages, row2)
        make_button(self, "Install package into environment", self.install, row2)
        make_button(self, "Remove selected packages", self.uninstall, row2)
        make_button(self, "Prepare from requirements.txt", self.from_requirements, row2)
        root.Add(row2, 0, wx.EXPAND)
        self.output = add_labeled(self, root, "Last task output", lambda p: TaskOutput(p, "Last task output"), 1)
        self.SetSizer(root)
        self.first_focus = self.list

    def first_show(self):
        self.refresh()

    def refresh(self, announce=False):
        self.envs = em.list_envs()
        fill_list(self.list, [(e.name, e.version, e.path) for e in self.envs])
        if announce:
            self.say("%d virtual environments listed." % len(self.envs))

    def current(self):
        picked = selected_indexes(self.list)
        if not picked or picked[0] >= len(self.envs):
            show_info(self, "Select a virtual environment from the list first.")
            return None
        return self.envs[picked[0]]

    def create(self):
        interpreters = [i for i in self.ctx.interpreters if i.available and not i.is_venv] or [i for i in self.ctx.interpreters if i.available]
        if not interpreters:
            python = self.python()
            if not python:
                return
            base = python
        else:
            current = self.ctx.python_exe
            default = next((n for n, i in enumerate(interpreters) if i.path == current), 0)
            index = ask_choice(self, "Choose the Python version the environment will be based on", "New environment", [i.label for i in interpreters], default)
            if index < 0:
                return
            base = interpreters[index].path
        name = ask_text(self, "Environment name:", "New environment")
        if not name:
            return
        if not em.valid_name(name):
            show_error(self, "The environment name is invalid. Use letters, digits, spaces, dots, hyphens and underscores.")
            return
        target = em.env_root() / name
        if target.exists():
            show_error(self, "A folder with this name already exists.")
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        self.run_task("Create virtual environment: " + name, em.create_args(base, target), after=lambda t: self.created(t, target),
                      output=self.output)

    def created(self, task, target):
        if task.returncode == 0:
            self.refresh()

    def add_existing(self):
        path = choose_directory(self, "Choose the virtual environment folder", str(em.env_root()))
        if not path:
            return
        if not em.is_venv(path):
            show_error(self, "The selected folder is not a virtual environment.")
            return
        em.register(path)
        self.refresh()
        self.say("Environment added.")

    def unregister(self):
        env = self.current()
        if not env:
            return
        if em.under_root(env.path):
            show_info(self, "This environment is in the default folder, so it cannot be removed from the list. Use the Delete environment button to delete it.")
            return
        em.unregister(env.path)
        self.refresh()
        self.say("Environment removed from the list.")

    def delete(self):
        env = self.current()
        if not env:
            return
        message = "This virtual environment and all packages in it will be permanently deleted:\n%s\nContinue?" % env.path
        if not confirm(self, message, "Delete environment"):
            return
        run_bg(lambda: em.delete_env(env.path), lambda _: self.deleted(env), self.fail)

    def deleted(self, env):
        em.unregister(env.path)
        self.refresh()
        self.say("Environment %s deleted." % env.name)

    def details(self):
        env = self.current()
        if not env:
            return
        if not env.python:
            show_error(self, "Python was not found in the environment.")
            return
        run_bg(lambda: probe(env.python), lambda info: self.show_details(env, info), self.fail)

    def show_details(self, env, info):
        text = "Name: %s\nFolder: %s\nBase Python: %s\n%s" % (env.name, env.path, env.home, info.details())
        show_text(self, "Environment details", text)

    def activate(self):
        env = self.current()
        if env and env.python:
            self.ctx.set_python(env.python)
            self.say("The active interpreter is now the %s environment." % env.name)

    def associate(self):
        env = self.current()
        if not env:
            return
        items = projects.list_projects()
        if not items:
            show_info(self, "First add a project from the Project Manager section.")
            return
        index = ask_choice(self, "Which project should the %s environment be associated with?" % env.name, "Associate with project",
                           [p["name"] for p in items])
        if index >= 0:
            projects.update_project(items[index]["path"], env=env.path)
            self.say("Environment %s was assigned to project %s." % (env.name, items[index]["name"]))

    def open_folder(self):
        env = self.current()
        if env and hasattr(os, "startfile"):
            os.startfile(env.path)

    def env_python(self):
        env = self.current()
        if not env:
            return None, None
        if not env.python:
            show_error(self, "Python was not found in the environment.")
            return None, None
        return env, env.python

    def list_packages(self):
        env, python = self.env_python()
        if python:
            run_bg(lambda: pm.list_installed(python), lambda data: self.listed(env, data), self.fail)

    def listed(self, env, data):
        self.packages = data
        fill_list(self.pkg_list, data)
        self.say("The %s environment has %d packages." % (env.name, len(data)))

    def after_change(self, task):
        if task.returncode == 0:
            self.list_packages()

    def install(self):
        env, python = self.env_python()
        if not python:
            return
        try:
            specs = pm.parse_specs(self.specs.GetValue())
        except pm.PackageError as exc:
            show_error(self, str(exc))
            return
        if not specs:
            show_info(self, "Enter the names of the packages to install.")
            return
        self.run_task("Install package into environment (%s): %s" % (env.name, " ".join(specs)), pm.install_args(python, specs),
                      explain="pip", after=self.after_change, output=self.output)

    def uninstall(self):
        env, python = self.env_python()
        if not python:
            return
        names = [self.packages[i][0] for i in selected_indexes(self.pkg_list) if i < len(self.packages)]
        if not names:
            show_info(self, "Select the packages to remove from the package list.")
            return
        uninstall_flow(self, python, names, self.after_change, self.output)

    def from_requirements(self):
        env, python = self.env_python()
        if not python:
            return
        source = open_file_dialog(self, "Choose requirements.txt", "Text file|*.txt|All files|*.*",
                                  self.ctx.settings.get("last_project_dir", ""))
        if source:
            self.run_task("Prepare environment: " + env.name, pm.requirements_args(python, Path(source)),
                          explain="pip", after=self.after_change, output=self.output)
