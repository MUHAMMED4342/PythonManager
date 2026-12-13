import os
from pathlib import Path

import wx

from core import environment_manager as em
from core import package_manager as pm
from core import project_manager as pj
from interface.base import (BasePage, TaskOutput, add_labeled, ask_choice, choose_directory, confirm,
                            fill_list, make_button, make_list, open_file_dialog, run_bg,
                            selected_indexes, show_info)


class ProjectsPage(BasePage):
    title = "Project Manager"

    def build(self):
        self.items = []
        root = wx.BoxSizer(wx.VERTICAL)
        columns = [("Project", 170), ("Entry file", 150), ("Environment or interpreter", 250), ("Folder", 380)]
        self.list = add_labeled(self, root, "Projects", lambda p: make_list(p, columns, "Projects", multi=False), 2)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Add project", self.add, row)
        make_button(self, "Remove project", self.remove, row)
        make_button(self, "Assign interpreter", self.assign_python, row)
        make_button(self, "Assign environment", self.assign_env, row)
        make_button(self, "Choose entry file", self.pick_entry, row)
        make_button(self, "Create requirements.txt", self.requirements, row)
        make_button(self, "Open folder", self.open_folder, row)
        make_button(self, "Run project", self.run, row)
        root.Add(row, 0, wx.EXPAND)
        self.output = add_labeled(self, root, "Project output", lambda p: TaskOutput(p, "Project output"), 2)
        self.SetSizer(root)
        self.first_focus = self.list

    def first_show(self):
        self.refresh()

    def refresh(self, announce=False):
        self.items = pj.list_projects()
        rows = []
        for project in self.items:
            if project.get("env"):
                where = "Environment: " + Path(project["env"]).name
            elif project.get("python"):
                where = project["python"]
            else:
                where = "Active interpreter"
            entry = Path(pj.detect_entry(project)).name if pj.detect_entry(project) else "not selected"
            rows.append((project["name"], entry, where, project["path"]))
        fill_list(self.list, rows)
        if announce:
            self.say("%d projects listed." % len(self.items))

    def current(self):
        picked = selected_indexes(self.list)
        if not picked or picked[0] >= len(self.items):
            show_info(self, "Select a project from the list first.")
            return None
        return self.items[picked[0]]

    def add(self):
        path = choose_directory(self, "Choose the project folder", self.ctx.settings.get("last_project_dir", ""))
        if not path:
            return
        if pj.add_project(path) is None:
            show_info(self, "This project is already in the list.")
            return
        self.refresh()
        self.say("Project added.")

    def remove(self):
        project = self.current()
        if project and confirm(self, "Remove project %s from the list? The folder is not deleted." % project["name"], "Remove project"):
            pj.remove_project(project["path"])
            self.refresh()
            self.say("Project removed from the list.")

    def assign_python(self):
        project = self.current()
        usable = [i for i in self.ctx.interpreters if i.available]
        if not project:
            return
        if not usable:
            show_info(self, "No usable interpreter was found. Scan from the Python Versions section.")
            return
        index = ask_choice(self, "Choose the interpreter to link to the project", "Assign interpreter", [i.label for i in usable])
        if index >= 0:
            pj.update_project(project["path"], python=usable[index].path, env="")
            self.refresh()
            self.say("Interpreter linked to the project.")

    def assign_env(self):
        project = self.current()
        if not project:
            return
        envs = em.list_envs()
        if not envs:
            show_info(self, "There is no virtual environment. Create one from the Virtual Environments section.")
            return
        index = ask_choice(self, "Choose the environment to assign to the project", "Assign environment", [e.name for e in envs])
        if index >= 0:
            pj.update_project(project["path"], env=envs[index].path)
            self.refresh()
            self.say("Environment assigned to the project.")

    def pick_entry(self):
        project = self.current()
        if not project:
            return
        path = open_file_dialog(self, "Choose the entry file", "Python files|*.py;*.pyw|All files|*.*", project["path"])
        if path:
            pj.update_project(project["path"], entry=path)
            self.refresh()
            self.say("Entry file selected.")

    def python_for(self, project):
        return pj.interpreter_for(project) or self.python()

    def requirements(self):
        project = self.current()
        if not project:
            return
        python = self.python_for(project)
        if not python:
            return
        target = Path(project["path"]) / "requirements.txt"
        if target.exists() and not confirm(self, "requirements.txt already exists. Overwrite it?", "requirements.txt"):
            return
        run_bg(lambda: pm.write_requirements(python, target),
               lambda count: self.say("%d packages were written to the requirements file." % count), self.fail)

    def open_folder(self):
        project = self.current()
        if project and hasattr(os, "startfile"):
            os.startfile(project["path"])

    def run(self):
        project = self.current()
        if not project:
            return
        python = self.python_for(project)
        if not python:
            return
        entry = pj.detect_entry(project)
        if not entry:
            show_info(self, "Entry file not found. Use the Choose entry file button.")
            return
        args = [python, entry] + pj.split_args(project.get("args", ""))
        self.run_task("Run project: " + project["name"], args, cwd=project["path"], explain="python", output=self.output)
