"""Make the copy of microdot.py that goes on the Pico: without docstrings.

Usage:
    python tools/strip_docstrings.py <original microdot.py> firmware/microdot.py <version>

Example:
    python tools/strip_docstrings.py downloads/microdot.py firmware/microdot.py 2.6.2

MicroPython compiles microdot.py on the Pico at each start. During the
compile it holds all docstrings of the file in RAM, and a Pico has little
RAM. The copy without docstrings needs about 24 KB less RAM at the start.

The script removes the docstrings and adds a header. It changes nothing
else, and it stops if the code of the copy is not the same as the code of
the original file.
"""
import ast
import sys

HEADER = """\
# microdot v{version} by Miguel Grinberg
# https://github.com/miguelgrinberg/microdot
# MIT license. See LICENSE-microdot.txt.
#
# This copy has no docstrings. The code is the same as in the original file.
# tools/strip_docstrings.py made this copy. MicroPython compiles this file on
# the Pico at each start. Without the docstrings, that needs much less RAM.
"""

SCOPES = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def docstring_of(node):
    """Return the docstring statement of a module, class or function, or None."""
    body = node.body
    if body and isinstance(body[0], ast.Expr):
        value = body[0].value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            return body[0]
    return None


def code_of(source):
    """The code of a source text, with all docstrings left out."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, SCOPES) and docstring_of(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.dump(tree)


def strip(source):
    lines = source.split("\n")
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, SCOPES):
            doc = docstring_of(node)
            if doc is not None:
                found.append((doc.lineno, doc.end_lineno, doc.col_offset, len(node.body) == 1))
    # From the end of the file to its start, so that the line numbers stay valid.
    for first, last, column, alone in sorted(found, reverse=True):
        if lines[first - 1][:column].strip():
            raise SystemExit("line %d: code before a docstring on the same line" % first)
        # A body that is only a docstring needs a statement in its place.
        lines[first - 1:last] = [" " * column + "pass"] if alone else []
    return "\n".join(lines), len(found)


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    source_path, copy_path, version = sys.argv[1:]
    with open(source_path, encoding="utf-8") as f:
        source = f.read().replace("\r\n", "\n")
    copy, count = strip(source)
    if code_of(copy) != code_of(source):
        raise SystemExit("The code of the copy is not the same as the original. No file written.")
    copy = HEADER.format(version=version) + copy
    with open(copy_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(copy)
    print("%d docstrings removed: %d bytes -> %d bytes. The code is the same."
          % (count, len(source.encode("utf-8")), len(copy.encode("utf-8"))))


if __name__ == "__main__":
    main()
