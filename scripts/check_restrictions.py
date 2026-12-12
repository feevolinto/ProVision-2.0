# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        scripts/check_restrictions.py
# Description: Checks project code against the course restrictions,
#              layer by layer: core (src/, main.py), UI (streamlit_app.py,
#              ui/), the one project JavaScript file (ui/map3d.js,
#              drawing only) and data-prep tools (tools/).
# Group members: Feevol Into
# ==============================================================
"""Restriction checker (Lead tool, run in every verification gate).

It parses each project .py file with Python's own `ast` module (it never
imports or runs them) and checks three course rules:
  1. every file starts with the header comment from docs/SPEC.md §9;
  2. each layer imports only what it is allowed to (core = standard
     library only; UI = core + the pinned UI libraries; tools = may use
     urllib), so no ready-made graph/MST/shortest-path code sneaks in;
  3. the hand-built data-structure and algorithm files use no Python
     dict or set, because the course asks us to build those ourselves.
Exit code 0 means every rule passed; 1 means at least one problem.
"""

import ast
import os
import re
import sys

# --------------------------------------------------------------
# SECTION: Rules per layer
# --------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Core layer: Python standard library only, no ready-made algorithms.
CORE_FORBIDDEN = [
    "networkx", "igraph", "scipy", "numpy", "heapq", "queue",
    "graphlib", "collections", "matplotlib", "PIL", "tkinter",
    "streamlit", "streamlit_folium", "folium", "branca", "pandas", "pydeck",
    "requests", "urllib", "httpx", "tools",
]

# UI layer: may use streamlit/folium/streamlit_folium/branca/pandas, but no
# graph, hashing, shortest-path, MST or routing library and no network calls.
UI_FORBIDDEN = [
    "networkx", "igraph", "scipy", "heapq", "queue", "graphlib",
    "osmnx", "routingpy", "openrouteservice", "polyline",
    "requests", "urllib", "httpx", "sklearn", "tools", "tkinter", "pydeck",
]

# Project JavaScript (D-049, D-050): drawing only. It may not load anything by
# itself, and the only web address allowed in it is the free map tile service.
# ui/vendor/ holds third-party files as published and is not checked.
JS_FILES = [os.path.join("ui", "map3d.js")]
JS_FORBIDDEN = ["fetch(", "XMLHttpRequest", "WebSocket", "import(", "innerHTML"]
JS_ALLOWED_ADDRESS = "https://tiles.openfreemap.org/"

# Tools layer: data-prep scripts. Free to use urllib; checked for header only.
TOOLS_FORBIDDEN = [
    "networkx", "igraph", "osmnx", "routingpy", "openrouteservice",
]

# Files that implement required data structures / algorithms themselves.
NO_DICT_SET_FILES = [
    "hash_table.py", "graph.py", "union_find.py",
    "kruskal.py", "min_heap.py", "dijkstra.py", "rates.py", "planner.py",
]

HEADER_MARKERS = [
    "Mindanao Construction Supply Network Mapping System",
    "Group members:",
]


# --------------------------------------------------------------
# SECTION: File discovery
# --------------------------------------------------------------
def python_files_in(folder):
    """Return the full paths of the .py files directly inside `folder`
    (relative to the project root), sorted by name; [] if it is missing."""
    folder_path = os.path.join(PROJECT_ROOT, folder)
    if not os.path.isdir(folder_path):
        return []
    return [os.path.join(folder_path, name)
            for name in sorted(os.listdir(folder_path)) if name.endswith(".py")]


def existing_files(names):
    """Turn project-relative file names into full paths, keeping only the
    files that exist (so the checker also works on a half-built project)."""
    paths = [os.path.join(PROJECT_ROOT, name) for name in names]
    return [path for path in paths if os.path.isfile(path)]


def list_layers():
    """Returns (layer name, files, forbidden modules). tools is forbidden in core and ui."""
    return [
        ("core", python_files_in("src") + existing_files(["main.py"]), CORE_FORBIDDEN),
        ("ui", existing_files(["streamlit_app.py"])
         + python_files_in("ui"), UI_FORBIDDEN),
        ("tools", python_files_in("tools"), TOOLS_FORBIDDEN),
    ]


# --------------------------------------------------------------
# SECTION: Individual checks
# --------------------------------------------------------------
def check_header(source_text):
    """Return one problem per header line (File/Description/Group members)
    missing from the first 800 characters of the file; [] when complete."""
    head = source_text[:800]
    return [f"missing header text: '{m}'" for m in HEADER_MARKERS if m not in head]


def imported_names(tree):
    """Yields (line number, full module name) for every import statement."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.lineno, node.module


def check_imports(tree, forbidden):
    """Return one problem per import whose top-level package is in the
    layer's `forbidden` list. "a.b.c" is judged by "a", so a submodule
    of a forbidden package (e.g. scipy.sparse) is caught too."""
    problems = []
    for line, name in imported_names(tree):
        if name.split(".")[0] in forbidden:
            problems.append(f"line {line}: forbidden import '{name}'")
    return problems


def check_no_dict_set(tree):
    """Return one problem per dict/set use in the syntax tree: literals
    ({...}), comprehensions, and calls to dict(), set(), frozenset() or
    hash(). Applied only to the hand-built data-structure files, which must
    store everything in lists and our own HashTable instead."""
    problems = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", "?")
        if isinstance(node, (ast.Dict, ast.DictComp)):
            problems.append(f"line {line}: dict literal/comprehension not allowed here")
        elif isinstance(node, (ast.Set, ast.SetComp)):
            problems.append(f"line {line}: set literal/comprehension not allowed here")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("dict", "set", "frozenset", "hash"):
                problems.append(f"line {line}: built-in '{node.func.id}()' not allowed here")
    return problems


def check_javascript(source_text):
    """Header, banned loading calls and web addresses, line by line."""
    problems = check_header(source_text)
    for line_number, line in enumerate(source_text.splitlines(), start=1):
        for word in JS_FORBIDDEN:
            if word in line:
                problems.append(f"line {line_number}: '{word}' not allowed here")
        for found in re.finditer(r"https?://", line):
            if not line.startswith(JS_ALLOWED_ADDRESS, found.start()):
                problems.append(f"line {line_number}: web address other than "
                                f"{JS_ALLOWED_ADDRESS}")
    return problems


def report(layer_name, relative, problems):
    """Prints the result for one file and returns how many problems it has."""
    if problems:
        print(f"FAIL [{layer_name}] {relative}")
        for problem in problems:
            print(f"     - {problem}")
    else:
        print(f"ok   [{layer_name}] {relative}")
    return len(problems)


# --------------------------------------------------------------
# SECTION: Main
# --------------------------------------------------------------
def main():
    """Check every file of every layer and print "ok"/"FAIL" per file.

    Steps: (1) list the files per layer; (2) parse each into a syntax tree
    (a syntax error counts as a problem); (3) run the header and import
    checks, plus the no-dict/set check for the listed core files;
    (4) print a total. Returns the process exit code (0 = all passed)."""
    layers = list_layers()
    if not any(files for _, files, _ in layers):
        print("No code files found yet. Nothing to check.")
        return 0

    total_problems = 0
    for layer_name, files, forbidden in layers:
        for path in files:
            relative = os.path.relpath(path, PROJECT_ROOT)
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            try:
                tree = ast.parse(text, filename=relative)
            except SyntaxError as error:
                print(f"FAIL [{layer_name}] {relative}: syntax error: {error}")
                total_problems += 1
                continue

            problems = check_header(text) + check_imports(tree, forbidden)
            if layer_name == "core" and os.path.basename(path) in NO_DICT_SET_FILES:
                problems += check_no_dict_set(tree)

            total_problems += report(layer_name, relative, problems)

    for path in existing_files(JS_FILES):
        with open(path, encoding="utf-8") as handle:
            problems = check_javascript(handle.read())
        total_problems += report("ui js", os.path.relpath(path, PROJECT_ROOT), problems)

    print()
    if total_problems:
        print(f"{total_problems} problem(s) found.")
        return 1
    print("All restriction checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
