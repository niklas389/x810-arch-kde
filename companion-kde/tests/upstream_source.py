# SPDX-License-Identifier: MIT
"""Tables of upstream's GTK modules, read from their source: those modules
cannot be imported without GTK, and this window keeps its own copy of what
it needs from them."""
import ast
from pathlib import Path

import galaxy_companion_kde

PACKAGE = Path(galaxy_companion_kde.UPSTREAM_LIB) / "galaxy_companion"


def _value(node):
    """A literal in which N_("text") and _("text") stand for their text."""
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("N_", "_"):
        return _value(node.args[0])
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(_value(element) for element in node.elts)
    if isinstance(node, ast.Dict):
        return {_value(key): _value(value) for key, value in zip(node.keys, node.values)}
    return ast.literal_eval(node)


def table(module, name):
    """The value assigned to `name` in upstream's module, at any depth."""
    tree = ast.parse((PACKAGE / module).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == name:
            return _value(node.value)
    raise LookupError(f"{module} has no {name}")


def texts():
    """Every text in upstream's source: what its translation function is
    given comes from these, directly or out of a table."""
    found = set()
    for path in PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                found.add(node.value)
    return found
