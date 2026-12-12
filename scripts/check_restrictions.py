# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        scripts/check_restrictions.py
# Description: Checks project code against the course restrictions:
#              forbidden imports, no dict/set in data-structure and
#              algorithm files, and header comments in every file.
# Group members: [YOUR NAME]
# ==============================================================

import ast
import os
import sys

# --------------------------------------------------------------
# SECTION: Rules
# --------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE_DIRS = ["src"]
EXTRA_FILES = ["main.py"]

FORBIDDEN_MODULES = [
    "networkx", "igraph", "scipy", "numpy", "heapq", "queue",
    "graphlib", "collections", "matplotlib", "PIL",
]

# Files that implement required data structures / algorithms themselves.
NO_DICT_SET_FILES = [
    "hash_table.py", "graph.py", "union_find.py",
    "kruskal.py", "min_heap.py", "dijkstra.py",
]

HEADER_MARKERS = [
    "Mindanao Construction Supply Network Mapping System",
    "Group members:",
]


# --------------------------------------------------------------
# SECTION: File discovery
# --------------------------------------------------------------
def list_code_files():
    files = []
    for folder in CODE_DIRS:
        folder_path = os.path.join(PROJECT_ROOT, folder)
        if not os.path.isdir(folder_path):
            continue
        for name in sorted(os.listdir(folder_path)):
            if name.endswith(".py"):
                files.append(os.path.join(folder_path, name))
    for name in EXTRA_FILES:
        path = os.path.join(PROJECT_ROOT, name)
        if os.path.isfile(path):
            files.append(path)
    return files


# --------------------------------------------------------------
# SECTION: Individual checks
# --------------------------------------------------------------
def check_header(source_text):
    head = source_text[:800]
    return [f"missing header text: '{m}'" for m in HEADER_MARKERS if m not in head]


def check_imports(tree):
    problems = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        for name in names:
            top_level = name.split(".")[0]
            if top_level in FORBIDDEN_MODULES:
                problems.append(f"line {node.lineno}: forbidden import '{name}'")
    return problems


def check_no_dict_set(tree):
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


# --------------------------------------------------------------
# SECTION: Main
# --------------------------------------------------------------
def main():
    files = list_code_files()
    if not files:
        print("No code files found yet (src/ is empty). Nothing to check.")
        return 0

    total_problems = 0
    for path in files:
        relative = os.path.relpath(path, PROJECT_ROOT)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        try:
            tree = ast.parse(text, filename=relative)
        except SyntaxError as error:
            print(f"FAIL {relative}: syntax error: {error}")
            total_problems += 1
            continue

        problems = check_header(text) + check_imports(tree)
        if os.path.basename(path) in NO_DICT_SET_FILES:
            problems += check_no_dict_set(tree)

        if problems:
            total_problems += len(problems)
            print(f"FAIL {relative}")
            for problem in problems:
                print(f"     - {problem}")
        else:
            print(f"ok   {relative}")

    print()
    if total_problems:
        print(f"{total_problems} problem(s) found.")
        return 1
    print("All restriction checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
