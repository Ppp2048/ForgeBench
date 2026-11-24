"""Which tests executed the body of a given function? (Coverage.py dynamic contexts)

Usage: python -I tests_for_function.py <coverage data file> <source file> <function name>
"""

import ast
import sys

import coverage


def function_lines(path, name):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
            body_start = node.body[0].lineno
            # skip the docstring: it is never "executed"
            if isinstance(node.body[0], ast.Expr) and isinstance(
                getattr(node.body[0], "value", None), ast.Constant
            ) and len(node.body) > 1:
                body_start = node.body[1].lineno
            return set(range(body_start, node.end_lineno + 1))
    raise SystemExit(f"{name} not found in {path}")


def main():
    data_file, source, name = sys.argv[1:4]
    data = coverage.CoverageData(basename=data_file)
    data.read()
    measured = [f for f in data.measured_files() if f.replace("\\", "/").endswith(source)]
    if not measured:
        raise SystemExit(f"{source} not measured")
    path = measured[0]
    wanted = function_lines(path, name)
    contexts_by_line = data.contexts_by_lineno(path)
    tests = set()
    executed = set()
    for line in wanted:
        ctx = [c for c in contexts_by_line.get(line, []) if c]
        if ctx:
            executed.add(line)
            tests.update(ctx)
    print(f"function {name}: {len(wanted)} body lines, {len(executed)} executed")
    print(f"tests that executed it: {len(tests)}")
    for t in sorted(tests):
        print("  ", t)


if __name__ == "__main__":
    main()
