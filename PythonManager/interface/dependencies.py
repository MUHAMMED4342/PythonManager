import wx

from core import dependency_manager as dm
from interface.actions import uninstall_flow
from interface.base import (BasePage, add_labeled, fill_list, make_button, make_list, readonly_text,
                            run_bg, selected_indexes, show_info)

MODES = ["Tüm paketler", "Başka paketlerce gerekmeyenler", "Eksik bağımlılığı olanlar"]


class DependenciesPage(BasePage):
    title = "Bağımlılık Analizi"

    def build(self):
        self.graph = {}
        self.users = {}
        self.absent = {}
        self.keys = []
        root = wx.BoxSizer(wx.VERTICAL)
        self.mode = add_labeled(self, root, "Görünüm", lambda p: wx.Choice(p, choices=MODES))
        self.mode.SetSelection(0)
        self.mode.Bind(wx.EVT_CHOICE, lambda event: self.apply())
        columns = [("Paket", 260), ("Sürüm", 110), ("Gerektirdiği", 110), ("Gerektiren", 110)]
        self.list = add_labeled(self, root, "Paketler", lambda p: make_list(p, columns, "Paketler"), 2)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda event: self.show_detail())
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda event: self.speak_detail())
        self.detail = add_labeled(self, root, "Seçili paketin bağımlılıkları", readonly_text, 1)
        row = wx.WrapSizer(wx.HORIZONTAL)
        make_button(self, "Bağımlılıkları yenile", lambda: self.refresh(True), row)
        make_button(self, "pip check çalıştır", self.run_check, row)
        make_button(self, "Eksik bağımlılıkları göster", self.show_missing, row)
        make_button(self, "Seçilenleri kaldır", self.remove, row)
        root.Add(row, 0, wx.EXPAND)
        self.result = add_labeled(self, root, "Sonuç", readonly_text, 1)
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
            self.say("%d paketin bağımlılıkları çözümlendi." % len(graph))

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
            parts.append("Özet: " + node["summary"])
        parts.append("Gerektirdikleri: " + (", ".join(node["requires"]) or "yok"))
        parts.append("Bu paketi gerektirenler: " + (", ".join(sorted(self.users.get(key, []))) or "yok"))
        if key in self.absent:
            parts.append("Eksik: " + ", ".join(self.absent[key]))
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
        self.say("pip check çalışıyor.")
        run_bg(lambda: dm.pip_check(python), self.checked, self.fail)

    def checked(self, outcome):
        ok, text = outcome
        self.result.SetValue(text)
        self.result.SetInsertionPoint(0)
        self.say("Bağımlılık sorunu bulunamadı." if ok else "Bağımlılık sorunları bulundu. Sonuç alanını okuyun.")

    def show_missing(self):
        if not self.graph:
            show_info(self, "Önce bağımlılıklar yüklenmeli.")
            return
        if not self.absent:
            text = "Eksik bağımlılık bulunamadı."
        else:
            text = "\n".join("%s paketi şunları gerektiriyor ama kurulu değil: %s" % (self.graph[k]["name"], ", ".join(v))
                             for k, v in sorted(self.absent.items()))
        self.result.SetValue(text)
        self.result.SetInsertionPoint(0)
        self.say(text if len(text) < 120 else "%d pakette eksik bağımlılık var. Sonuç alanını okuyun." % len(self.absent))

    def remove(self):
        python = self.python()
        picked = [self.graph[self.keys[i]]["name"] for i in selected_indexes(self.list) if i < len(self.keys)]
        if not python:
            return
        if not picked:
            show_info(self, "Kaldırılacak paketleri listeden seçin.")
            return
        uninstall_flow(self, python, picked, lambda task: self.refresh() if task.returncode == 0 else None)
