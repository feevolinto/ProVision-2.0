# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        scripts/check_comments.py
# Description: Audits comment coverage in every project .py file:
#              the header comment, "# SECTION:" blocks, a module
#              docstring, and a docstring on every class and function.
#              Read-only: it reports gaps and never edits a file.
# Group members: Feevol Into
# ==============================================================
"""Comment-coverage audit (Lead tool, part of the verification gate).

Supports the rubric "comments clearly explain what each section of the
code is accomplishing and how". It parses each file with `ast` (never
running it) and reports missing pieces of the comment standard in
docs/SPEC.md §9. It can only find MISSING comments; whether a comment is
clear is still judged by reading it.
"""

import ast
import os
import sys

# --------------------------------------------------------------
# SECTION: Which files are checked
# --------------------------------------------------------------
# Every .py file in these folders (plus the two entry scripts) is audited.
# Test files are held to a lighter rule: header, module docstring and a
# docstring per test class; individual test methods may rely on their names.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = ["src", "ui", "tools", "tests", "scripts"]
ENTRY_FILES = ["streamlit_app.py", "main.py"]
HEADER_LINES = ["# File:", "# Description:", "# Group members:"]


def project_files():
    """Return the relative paths of every .py file to audit, sorted."""
    paths = []
    for folder in FOLDERS:
        folder_path = os.path.join(PROJECT_ROOT, folder)
        for name in sorted(os.listdir(folder_path)):
            if name.endswith(".py"):
                paths.append(folder + "/" + name)
    for name in ENTRY_FILES:
        paths.append(name)
    return paths


# --------------------------------------------------------------
# SECTION: Checks for one file
# --------------------------------------------------------------
def is_test_file(relative_path):
    """True for files under tests/, which use the lighter rule."""
    return relative_path.startswith("tests/")


def missing_docstrings(tree, test_file):
    """Walk the syntax tree and list "line name" for each class or
    function that has no docstring. In test files only classes are
    required; private helpers named "_x" are always required too, because
    the rubric asks every section to explain itself."""
    gaps = []
    for node in ast.walk(tree):
        is_class = isinstance(node, ast.ClassDef)
        is_function = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        if not (is_class or is_function):
            continue
        if test_file and is_function and node.name.startswith("test"):
            continue  # a test's name says what it checks
        if test_file and is_function and node.name in ("setUp", "tearDown", "setUpClass", "tearDownClass"):
            continue
        if ast.get_docstring(node) is None:
            gaps.append(str(node.lineno) + " " + node.name)
    return gaps


def audit_file(relative_path):
    """Return a list of problem strings for one file (empty = clean)."""
    with open(os.path.join(PROJECT_ROOT, relative_path), encoding="utf-8") as handle:
        source = handle.read()
    problems = []
    # 1. The header comment from docs/SPEC.md §9.
    head = source[:800]
    for marker in HEADER_LINES:
        if marker not in head:
            problems.append("header is missing '" + marker + "'")
    # 2. Section blocks (skip tiny files such as package __init__).
    if "# SECTION:" not in source and len(source.splitlines()) > 40:
        problems.append("no '# SECTION:' blocks")
    # 3. Module docstring and per-definition docstrings.
    tree = ast.parse(source)
    if ast.get_docstring(tree) is None and len(source.splitlines()) > 40:
        problems.append("no module docstring")
    for gap in missing_docstrings(tree, is_test_file(relative_path)):
        problems.append("no docstring: line " + gap)
    return problems


# --------------------------------------------------------------
# SECTION: Report
# --------------------------------------------------------------
def main():
    """Audit every file, print the gaps per file and a total.
    Exit code 1 when any gap is found, so it can be used as a gate."""
    total = 0
    for relative_path in project_files():
        problems = audit_file(relative_path)
        if problems:
            print(relative_path + ": " + str(len(problems)) + " gap(s)")
            for problem in problems:
                print("    " + problem)
            total += len(problems)
    if total == 0:
        print("All comment checks passed.")
        return 0
    print("TOTAL gaps: " + str(total))
    return 1


if __name__ == "__main__":
    sys.exit(main())
