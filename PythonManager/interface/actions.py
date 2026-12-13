from core import package_manager as pm
from core.dependency_manager import DependencyError, dependents, load_graph
from core.python_manager import is_virtual
from interface.base import confirm, run_bg, show_error


def uninstall_flow(page, python, names, after=None, output=None):
    blocked = [n for n in names if pm.normalize(n) in pm.PROTECTED]
    if blocked:
        show_error(page, "Şu paketler pip'in çalışması için gereklidir ve buradan kaldırılamaz: " + ", ".join(blocked))
        return

    def inspect():
        try:
            return dependents(load_graph(python), names)
        except DependencyError:
            return None

    run_bg(inspect, lambda deps: confirm_uninstall(page, python, names, deps, after, output))


def confirm_uninstall(page, python, names, deps, after, output):
    parts = ["Şu paketler kaldırılacak:", ", ".join(names)]
    if deps is None:
        parts.append("Bağımlılıklar denetlenemedi.")
    elif deps:
        parts.append("Uyarı: Bu paketlere başka paketler ihtiyaç duyuyor:")
        for key, users in sorted(deps.items()):
            parts.append("%s paketini gerektirenler: %s" % (key, ", ".join(sorted(users))))
    if not is_virtual(python):
        parts.append("Bu bir sistem Python kurulumudur. Paketleri kaldırmak bu Python'u kullanan diğer programları bozabilir.")
    parts.append("Devam etmek istiyor musunuz?")
    if not confirm(page, "\n".join(parts), "Paket kaldır"):
        return
    page.run_task("Paket kaldır: " + " ".join(names), pm.uninstall_args(python, names),
                  explain="pip", after=after, output=output)
