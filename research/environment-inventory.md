# Environment inventory

Checked on 2026-11-23. Every result below comes from a command run on this machine.

## Workspace location

The brief names `~/sideprojects` as the working directory. That path does not exist
(`C:\Users\KIIT0001\sideprojects`: no such directory). The workspace that holds
ForgeBench and the research repositories is **`D:\sideproject`** (singular, drive D).
All Phase 0 work used that folder.

## Tools

| Tool | Status | Version / detail | Location |
|---|---|---|---|
| Operating system | OK | Windows 11 Home Single Language, build 10.0.26300 (was 26200.9711 before the restart) | |
| Python | OK | 3.14.2 (`python`, `python3`) | `C:\Users\KIIT0001\AppData\Local\Python\bin` |
| `py` launcher | Missing | not on PATH | |
| uv | OK | 0.11.23 | `C:\Users\KIIT0001\.local\bin\uv` |
| Node.js | OK | v24.16.0 | `C:\Program Files\nodejs` |
| npm | OK | 11.13.0 | `C:\Program Files\nodejs` |
| Git | OK | 2.53.0.windows.2 (Git Bash available) | |
| Docker CLI | OK | 29.5.3 | `C:\Program Files\Docker\Docker\resources\bin` |
| Docker engine | OK (started 2026-11-23) | 29.5.3 on Docker Desktop, 12 CPUs, ~7.6 GiB RAM for containers; `docker run hello-world` works. Docker Desktop must be running (it was not on at first) | |
| Graphviz (`dot`) | OK (installed 2026-11-23) | 16.1.2 via winget; installer did not add it to PATH, so `C:\Program Files\Graphviz\bin` was added to the user PATH | `C:\Program Files\Graphviz\bin` |
| Rust (`rustc`) / Cargo | OK | rustup 1.29.3, rustc and cargo 1.100.0, stable MSVC toolchain. A hello-world `cargo run` builds and runs | `C:\Users\KIIT0001\.cargo\bin` |
| MSVC C++ Build Tools | OK (installed 2026-11-23) | Visual Studio Build Tools 2026 (18.12), C++ workload. Installer asked for a restart to finish | |
| Go | OK (installed 2026-11-23) | 1.27.4 via winget | `C:\Program Files\Go\bin` |
| winget | OK, not on PATH | 1.29.380; `%LOCALAPPDATA%\Microsoft\WindowsApps` is missing from PATH, so run it by full path | |
| GitHub CLI (`gh`) | Missing (not required) | | |
| Task (`task`) | Missing (not required) | used by codegraph's `Taskfile.yml` | |

## What the gaps block

- **Docker engine:** Harbor runs tasks in containers, so ForgeBench task verification
  will need it. Start Docker Desktop. CodeGraphContext's Neo4j backend also needs it.
- Rust 1.100.0 meets RepoDNA's and codegraph's 1.85+ requirement, and now links.
- Go 1.27.4 meets limoxel's `go 1.26.5`. Graphviz is ready.
- **Python 3.14 only:** CodeGraphContext supports 3.10 to 3.14; its FalkorDB Lite default
  is Unix-only, so on Windows it falls back to KuzuDB. uv can install other Python
  versions per project if a tool needs one.

## Changes made on 2026-11-23 (at the user's request)

- Installed Go 1.27.4 and Graphviz 16.1.2 with winget.
- Rustup was already installed (winget found it and reported no upgrade).
- Added `C:\Program Files\Graphviz\bin` to the user PATH.
- Installed Visual Studio Build Tools 2026 with the C++ workload (first attempt failed
  because the admin prompt was not approved; the retry succeeded). Rust builds now.

- Restarted Windows (now build 10.0.26300); Rust, Go and Graphviz still work afterwards.
- Started Docker Desktop; `docker run hello-world` succeeded.

## Still to do

- None for the toolchain. Optional: add `%LOCALAPPDATA%\Microsoft\WindowsApps` to the
  user PATH so `winget` works without its full path.
