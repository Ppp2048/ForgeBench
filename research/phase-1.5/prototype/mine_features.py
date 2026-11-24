"""Phase 1.5 experiment: can PyDriller find feature-introducing commits?

Heuristic: a commit introduces a feature candidate when it adds a new public
top-level function to the package source. For each candidate we also record
whether the same commit (or its pull request) touches tests that mention the
function, and which PR merge brought it into the main line.

Usage: python -I mine_features.py <repo> <from_tag> <to_tag> <package_dir> <tests_dir>
Writes JSON to stdout.
"""

import json
import subprocess
import sys
import time

from pydriller import Repository


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", repo, *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def pr_merge(repo, sha):
    """First merge commit on the first-parent line that contains sha."""
    out = git(repo, "log", "--merges", "--ancestry-path", "--reverse",
              "--format=%h|%s", f"{sha}..HEAD")
    return out.splitlines()[0] if out else ""


def main():
    repo, from_tag, to_tag, pkg, tests = sys.argv[1:6]
    started = time.time()
    candidates = []
    commits = 0
    for c in Repository(repo, from_tag=from_tag, to_tag=to_tag,
                        only_no_merge=True).traverse_commits():
        commits += 1
        added = []
        test_text = ""
        for m in c.modified_files:
            path = (m.new_path or m.old_path or "").replace("\\", "/")
            if path.startswith(tests + "/"):
                test_text += m.diff or ""
            if not (path.startswith(pkg + "/") and path.endswith(".py")):
                continue
            before = {f.name for f in m.methods_before}
            for f in m.methods:
                name = f.name
                if name in before or "::" in name or "." in name:
                    continue  # existing, or a method inside a class
                if name.startswith("_"):
                    continue  # private helper
                added.append(name)
        for name in sorted(set(added)):
            candidates.append({
                "function": name,
                "commit": c.hash[:7],
                "date": c.committer_date.date().isoformat(),
                "message": c.msg.splitlines()[0],
                "tests_in_same_commit": f"+{name}" in test_text.replace(" ", "")
                or (name + "(") in test_text,
                "pr_merge": pr_merge(repo, c.hash),
            })
    print(json.dumps({"commits_scanned": commits,
                      "seconds": round(time.time() - started, 1),
                      "candidates": candidates}, indent=1))


if __name__ == "__main__":
    main()
