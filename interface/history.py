import wx

from core.process_manager import STATUS_TEXT
from interface.base import (BasePage, add_labeled, confirm, copy_text, fill_list, format_time,
                            make_button, make_list, readonly_text, save_file_dialog, selected_indexes, show_info)


class HistoryPage(BasePage):
    title = "Task History"

    def build(self):
        self.records = []
        root = wx.BoxSizer(wx.VERTICAL)
        columns = [("Date", 150), ("Task", 340), ("Status", 110), ("Exit code", 90)]
        self.list = add_labeled(self, root, "Saved tasks", lambda p: make_list(p, columns, "Saved tasks"), 2)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda event: self.show_detail())
        self.detail = add_labeled(self, root, "Details of the selected task", readonly_text, 2)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Copy output", self.copy_output, row)
        make_button(self, "Copy command", self.copy_command, row)
        make_button(self, "Rerun command", self.rerun, row)
        make_button(self, "Delete selected", self.delete, row)
        make_button(self, "Clear history", self.clear, row)
        make_button(self, "Export to file", self.export, row)
        root.Add(row, 0, wx.EXPAND)
        self.SetSizer(root)
        self.first_focus = self.list

    def activated(self):
        self.refresh()

    def refresh(self, announce=False):
        self.records = self.ctx.history.all()
        rows = [(format_time(r.get("started")), r.get("title", ""), STATUS_TEXT.get(r.get("status"), r.get("status", "")),
                 r.get("returncode", "")) for r in self.records]
        fill_list(self.list, rows)
        if not rows:
            self.detail.SetValue("")

    def chosen(self):
        return [self.records[i] for i in selected_indexes(self.list) if i < len(self.records)]

    def one(self):
        items = self.chosen()
        if len(items) != 1:
            show_info(self, "Select a single task from the list.")
            return None
        return items[0]

    def show_detail(self):
        items = self.chosen()
        if not items:
            return
        record = items[0]
        text = "\n".join([
            "Task: " + record.get("title", ""),
            "Command: " + record.get("command", ""),
            "Started: " + format_time(record.get("started")),
            "Ended: " + format_time(record.get("ended")),
            "Exit code: %s" % record.get("returncode"),
            "",
            record.get("output", ""),
        ])
        self.detail.SetValue(text)
        self.detail.SetInsertionPoint(0)

    def copy_output(self):
        record = self.one()
        if record and copy_text(record.get("output", "")):
            self.say("Output copied.")

    def copy_command(self):
        record = self.one()
        if record and copy_text(record.get("command", "")):
            self.say("Command copied.")

    def rerun(self):
        record = self.one()
        if not record or not record.get("args"):
            return
        if confirm(self, "This command will be rerun:\n" + record["command"], "Rerun"):
            self.ctx.manager.start(record["title"], record["args"], cwd=record.get("cwd") or None)

    def delete(self):
        items = self.chosen()
        if not items:
            show_info(self, "Select the records to delete.")
            return
        if confirm(self, "Delete %d records?" % len(items), "Delete records"):
            self.ctx.history.remove([r["id"] for r in items])
            self.refresh()
            self.say("Records deleted.")

    def clear(self):
        if confirm(self, "Delete the entire task history?", "Clear history"):
            self.ctx.history.clear()
            self.refresh()
            self.say("History cleared.")

    def export(self):
        if not self.records:
            show_info(self, "There are no records to export.")
            return
        target = save_file_dialog(self, "Save history", "task-history.txt", "Text file|*.txt")
        if not target:
            return
        blocks = []
        for r in self.records:
            blocks.append("%s | %s | %s | code %s\n%s\n%s\n" % (format_time(r.get("started")), r.get("title"),
                          STATUS_TEXT.get(r.get("status"), ""), r.get("returncode"), r.get("command"), r.get("output", "")))
        try:
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("\n".join(blocks))
        except OSError as exc:
            show_info(self, "Could not write the file: %s" % exc)
            return
        self.say("History exported to file.")
