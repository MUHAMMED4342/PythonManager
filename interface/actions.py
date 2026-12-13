from core import package_manager as pm
from core.dependency_manager import DependencyError, dependents, load_graph
from core.python_manager import is_virtual
from interface.base import confirm, run_bg, show_error


def uninstall_flow(page, python, names, after=None, output=None):
    blocked = [n for n in names if pm.normalize(n) in pm.PROTECTED]
    if blocked:
        show_error(page, "These packages are required for pip to work and cannot be removed here: " + ", ".join(blocked))
        return

    def inspect():
        try:
            return dependents(load_graph(python), names)
        except DependencyError:
            return None

    run_bg(inspect, lambda deps: confirm_uninstall(page, python, names, deps, after, output))


def confirm_uninstall(page, python, names, deps, after, output):
    parts = ["These packages will be removed:", ", ".join(names)]
    if deps is None:
        parts.append("Dependencies could not be checked.")
    elif deps:
        parts.append("Warning: Other packages need these packages:")
        for key, users in sorted(deps.items()):
            parts.append("Packages that require %s: %s" % (key, ", ".join(sorted(users))))
    if not is_virtual(python):
        parts.append("This is a system Python installation. Removing packages may break other programs that use this Python.")
    parts.append("Do you want to continue?")
    if not confirm(page, "\n".join(parts), "Remove package"):
        return
    page.run_task("Remove package: " + " ".join(names), pm.uninstall_args(python, names),
                  explain="pip", after=after, output=output)
