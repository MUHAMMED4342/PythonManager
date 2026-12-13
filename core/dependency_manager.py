import json

from .errors import last_line
from .package_manager import PROTECTED, normalize, pip_args
from .process_manager import run_capture

GRAPH_SCRIPT = '''
import json, re
from importlib import metadata
try:
    from packaging.requirements import Requirement
except Exception:
    Requirement = None

def norm(value):
    return re.sub(r"[-_.]+", "-", value).lower()

graph = {}
for dist in metadata.distributions():
    name = dist.metadata["Name"]
    if not name:
        continue
    needs = set()
    for raw in dist.requires or []:
        if Requirement is not None:
            try:
                req = Requirement(raw)
            except Exception:
                continue
            if req.marker is not None and not req.marker.evaluate({"extra": ""}):
                continue
            needs.add(norm(req.name))
        else:
            if ";" in raw:
                continue
            match = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", raw.strip())
            if match:
                needs.add(norm(match.group(0)))
    graph[norm(name)] = {"name": name, "version": dist.version, "requires": sorted(needs), "summary": dist.metadata["Summary"] or ""}
print(json.dumps(graph))
'''


class DependencyError(Exception):
    pass


def load_graph(python):
    result = run_capture([python, "-c", GRAPH_SCRIPT], timeout=180)
    if not result.ok:
        raise DependencyError(last_line(result.text))
    try:
        return json.loads(result.out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise DependencyError("Could not read dependency information.")


def reverse_map(graph):
    users = {key: [] for key in graph}
    for key, node in graph.items():
        for need in node["requires"]:
            if need in users:
                users[need].append(key)
    return users


def missing(graph):
    result = {}
    for key, node in graph.items():
        absent = [need for need in node["requires"] if need not in graph]
        if absent:
            result[key] = absent
    return result


def unused(graph):
    users = reverse_map(graph)
    return sorted(k for k, v in users.items() if not v and k not in PROTECTED)


def dependents(graph, names):
    wanted = {normalize(n) for n in names}
    result = {}
    for key, node in graph.items():
        if key in wanted:
            continue
        for need in node["requires"]:
            if need in wanted:
                result.setdefault(need, []).append(node["name"])
    return result


def pip_check(python):
    result = run_capture(pip_args(python, "check"), timeout=180)
    text = result.text or "No problems found."
    return result.ok, text
