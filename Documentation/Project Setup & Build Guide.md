# LatticeBAS — Project Setup & Build Guide

This guide explains how to obtain the repository, prepare a compatible Python environment, install dependencies, configure an IDE, launch LatticeBAS, run its validation suite, and troubleshoot common setup problems.

The instructions use standard Python tooling (`venv` and `pip`) and do not require a particular IDE. Visual Studio Code is used as an example. The repository metadata is authoritative for the supported Python version and pinned dependency versions.

## 1. Prerequisites

### 1.1 Required software

| Requirement | Version / notes | Purpose |
|---|---|---|
| Windows 10/11 | Recommended and primary desktop target | Runs the CustomTkinter GUI |
| CPython | **3.14.5** | Exact interpreter version declared by `.python-version` and `pyproject.toml` |
| Git | Current stable release | Clone and update the repository |
| Tk support | Must be included with the Python installation | Native GUI and file dialogs |
| Internet connection | Needed for initial clone and package installation | Not required for ordinary offline runs after setup |

Use **CPython**, not PyPy, for the documented environment. The project pins CPython 3.14.5 and uses Tk/Matplotlib GUI dependencies; do not assume another Python implementation or a different interpreter version is interchangeable with the tested project environment.

### 1.2 Check whether Git is installed

Open PowerShell or Command Prompt:

```powershell
git --version
```

Expected: a Git version is printed. If the command is not recognized, install Git for Windows, close and reopen the terminal, and repeat the check.

### 1.3 Check the Python launcher and installed interpreters

```powershell
py --version
py -0p
```

`py -0p` lists Python installations registered with the Windows Python launcher. Check whether CPython 3.14.5 is present. If it is not, install Python 3.14.5 from the official Python downloads page and enable the Python launcher/PATH options where offered.

Then verify the exact interpreter:

```powershell
py -3.14 --version
py -3.14 -c "import sys; print(sys.version); print(sys.executable)"
```

The full version must report **3.14.5** for the repository's declared environment. If `py -3.14` selects another 3.14 patch release, use the explicit path to the 3.14.5 interpreter when creating the environment.

### 1.4 Check Tkinter before installing project packages

```powershell
py -3.14 -m tkinter
```

A small Tk test window should appear. Close it after confirming it opens. If the module is missing or the window cannot initialize, repair/reinstall the CPython installation with Tcl/Tk support before continuing. A working Python interpreter without working Tk support is insufficient for the desktop application.

### 1.5 Check pip

```powershell
py -3.14 -m pip --version
```

If pip is missing, run:

```powershell
py -3.14 -m ensurepip --upgrade
```

Then repeat the version check.

## 2. Clone the repository

Choose a directory in which you keep development projects. For example:

```powershell
cd D:\Projects
git clone https://github.com/Muhammad2775/LatticeBAS.git
cd LatticeBAS
```

Confirm that the repository was cloned correctly:

```powershell
git status
git branch --show-current
dir
```

The root should contain `LatticeBAS.py`, `GUI.py`, `GraphModel.py`, `PolicyTree.py`, `DominatorEngine.py`, `LinkCutTree.py`, `Validation.py`, `Data`, `Documentation`, and `pyproject.toml`.

If Git reports that the repository cannot be found or accessed, verify the URL and your network connection. The repository is public, so authentication should not normally be required for cloning.

## 3. Create a virtual environment

Create the environment from the repository root using the CPython 3.14.5 interpreter:

```powershell
py -3.14 -m venv .venv
```

If multiple 3.14 patch versions are installed, invoke the full path to the 3.14.5 executable instead:

```powershell
& "C:\Path\To\Python3145\python.exe" -m venv .venv
```

The exact path depends on the installation location. You can discover registered interpreter paths with `py -0p`.

### 3.1 Activate in PowerShell

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation because of the execution policy, you can avoid changing the machine-wide policy by invoking the environment's interpreter directly for all commands, for example:

```powershell
.\.venv\Scripts\python.exe --version
```

Alternatively, for the current PowerShell process only, you may use an appropriately restricted process-scoped execution-policy setting if permitted by your system policy. Do not weaken organizational security policy on a managed machine.

### 3.2 Activate in Command Prompt

```bat
.venv\Scripts\activate.bat
```

### 3.3 Activate in Git Bash

```bash
source .venv/Scripts/activate
```

### 3.4 Verify the environment

With the environment activated:

```powershell
python --version
python -c "import sys; print(sys.executable)"
```

The executable path should point inside the repository's `.venv` directory, and the interpreter should be Python 3.14.5.

Upgrade the installer tooling inside the environment:

```powershell
python -m pip install --upgrade pip setuptools wheel
```

Using `python -m pip` ensures that pip belongs to the selected virtual environment rather than another Python installation.

## 4. Install project dependencies

### 4.1 Runtime dependencies

Install the exact runtime versions declared by the repository's `pyproject.toml`:

```powershell
python -m pip install customtkinter==6.0.0 matplotlib==3.11.2 networkx==3.7
```

These packages provide the desktop interface, graph visualization/layout assistance, and plotting canvas. The core graph model, Link-Cut Tree, and dominator algorithms are implemented in the project itself; NetworkX is not the algorithmic authority for those operations.

### 4.2 Validation dependency

The consolidated validation suite uses JSON Schema validation. Install the pinned development dependency as well:

```powershell
python -m pip install jsonschema==4.26.0
```

### 4.3 Optional development tools

Ruff and ty are development tools, not runtime requirements for launching the application. If you want to run the repository's lint/format or static-type checks, install their pinned versions:

```powershell
python -m pip install ruff==0.17.6 ty==1.3.0
```

If you do not use these tools, you can skip this step. Their absence must not prevent normal application execution or the standard-library `unittest` suite, provided the runtime and validation dependencies are installed.

### 4.4 Verify installed packages

```powershell
python -m pip show customtkinter matplotlib networkx jsonschema
python -m pip check
```

`pip check` should report no broken dependency requirements.

You can also verify imports directly:

```powershell
python -c "import customtkinter, matplotlib, networkx, jsonschema; print('Imports OK')"
```

## 5. Configure an IDE

The project can be opened in any Python-capable IDE. The IDE must use the interpreter inside the repository's `.venv` directory.

### 5.1 Visual Studio Code

1. Open VS Code.
2. Select **File → Open Folder** and choose the cloned `LatticeBAS` directory.
3. Install Microsoft's Python extension if it is not already installed.
4. Open the Command Palette (`Ctrl+Shift+P`).
5. Select **Python: Select Interpreter**.
6. Choose the interpreter at `.venv\Scripts\python.exe`.
7. Open a new integrated terminal and verify:

```powershell
python --version
python -c "import sys; print(sys.executable)"
```

The integrated terminal and Run/Debug actions should use the same `.venv` interpreter.

### 5.2 Other IDEs

For PyCharm, Visual Studio, or another IDE, configure the project interpreter to the existing environment:

```text
<repository>\.venv\Scripts\python.exe
```

Do not let the IDE silently select a global Python installation or create a second environment with a different interpreter version.

## 6. Run LatticeBAS

Run from the repository root so relative data and report paths resolve as expected:

```powershell
python .\LatticeBAS.py
```

If the environment is not activated, invoke the interpreter explicitly:

```powershell
.\.venv\Scripts\python.exe .\LatticeBAS.py
```

The application opens the desktop GUI. Load the bundled topology/scenario data or use the guided demonstration. Select a scenario and configuration, execute an analysis, inspect the Enterprise Graph and Dominator Tree, navigate mutation snapshots, and inspect the right-hand analysis panel.

Normal simulation uses the local bundled/user-supplied data. Internet access is not required after the dependencies have been installed.

## 7. Run validation

From the repository root, run the consolidated test suite:

```powershell
python .\Validation.py
```

For verbose test names and individual results:

```powershell
python -m unittest -v Validation
```

The completed v0.1.0 suite contains 47 tests. A successful run should report 47 passing tests with no failures, errors, or skips. If the count differs, first verify that you are using the synchronized repository revision and the correct `.venv` interpreter.

The suite checks graph contracts and DAG validation, policy-tree branches, Link-Cut Tree operations, initial and decremental dominator analysis, independent fixed-point oracle comparisons, and report/output behaviour.

## 8. Optional Ruff and type checks

These commands are optional and require the tools from Section 4.3.

Check lint rules:

```powershell
ruff check .
```

Apply Ruff's automatic safe fixes where appropriate:

```powershell
ruff check . --fix
```

Check formatting without modifying files:

```powershell
ruff format --check .
```

Format files:

```powershell
ruff format .
```

Run the configured ty checker:

```powershell
ty check
```

Review any proposed formatting or lint changes before committing them. Do not automatically apply broad changes to a frozen project baseline without reviewing the diff and rerunning validation.

## 9. Reports and generated files

The application writes generated artifacts under the repository's `Reports` directory:

| Directory | Contents |
|---|---|
| `Reports/Graphs/` | Enterprise Graph and Dominator Tree PNG exports |
| `Reports/Runs/` | Run summary CSV, mutation CSV, dominator CSV, and JSON run details |
| `Reports/Validation/` | Validation summaries or related validation artifacts when generated |

A target becoming unreachable is a valid analysis result; it is not an application error. The run record should still be generated, with no witness path where no source-to-target path exists.

See `CSV-EXPORT-FORMAT.md`, `JSON-SCHEMA.md`, and the schema files for the exact data contracts.

## 10. Troubleshooting

### `python` or `py` is not recognized

- Reopen the terminal after installing Python.
- Check that the Python Launcher and interpreter were installed.
- Run `py -0p` to list registered interpreters.
- Use the full interpreter path if PATH/launcher registration is unavailable.

### Python version mismatch

The repository declares CPython 3.14.5. A different Python version may create an environment that appears to install packages but does not match the project baseline.

```powershell
python --version
python -c "import sys; print(sys.executable)"
```

Recreate `.venv` using the correct 3.14.5 interpreter if necessary. To recreate it, deactivate the environment, remove the `.venv` directory, and repeat Section 3. Do not delete project data or reports when recreating the environment.

### `No module named customtkinter`, `networkx`, or `matplotlib`

The dependencies were probably installed into a different interpreter. Activate `.venv`, then run:

```powershell
python -m pip install customtkinter==6.0.0 matplotlib==3.11.2 networkx==3.7
python -m pip check
```

Confirm `sys.executable` points to `.venv`.

### `No module named jsonschema` during validation

Install the validation dependency into the active environment:

```powershell
python -m pip install jsonschema==4.26.0
```

### Tkinter import or display error

Run:

```powershell
python -m tkinter
```

If the test window does not open, repair the CPython installation with Tcl/Tk support. On Linux, a system Tk package may need to be installed through the distribution's package manager. On Windows, use the official CPython installer/repair option and ensure Tcl/Tk is selected.

### PowerShell refuses to activate `.venv`

Use the environment interpreter directly instead of changing execution policy:

```powershell
.\.venv\Scripts\python.exe -m pip install customtkinter==6.0.0 matplotlib==3.11.2 networkx==3.7
.\.venv\Scripts\python.exe .\LatticeBAS.py
```

### `pip` installs to the wrong Python

Avoid bare `pip`. Use:

```powershell
python -m pip --version
python -m pip install <package>
```

Then check `python -c "import sys; print(sys.executable)"`.

### Package installation fails or reports no compatible distribution

- Confirm that the environment uses CPython 3.14.5, not PyPy or another implementation.
- Upgrade pip inside the environment.
- Check network access, proxy configuration, and package-index availability.
- Read the first package error carefully; a dependency-resolution error is different from a network timeout.
- Do not silently replace the pinned package versions with newer versions. Resolve the environment against the repository's declared versions first.

### GUI opens but data files cannot be found

Launch the application with the repository root as the current working directory:

```powershell
cd <path-to-repository>\LatticeBAS
.\.venv\Scripts\python.exe .\LatticeBAS.py
```

Also confirm that the `Data` directory and its bundled JSON/schema files are present in the checkout.

### Graph window or Matplotlib backend error

- Confirm that Tkinter works independently (`python -m tkinter`).
- Confirm Matplotlib imports in the same environment.
- Avoid mixing Python interpreters between the IDE and terminal.
- On remote/headless Linux sessions, a desktop display server and a Tk-capable Matplotlib backend are required for the GUI. The primary documented environment is a local Windows desktop.

### Validation reports failures after updating the repository

1. Confirm the active branch and commit:

```powershell
git status
git log -1 --oneline
```

2. Confirm the Python executable and version.
3. Install/verify the runtime and `jsonschema` dependencies in `.venv`.
4. Run validation from the repository root.
5. Read the first failing test and traceback; do not treat a missing dependency or missing data file as an algorithmic failure.

### Ruff or ty is not recognized

These tools are optional. If you want to use them, install them into the active environment:

```powershell
python -m pip install ruff==0.17.6 ty==1.3.0
```

Then run them through the active environment. Their absence does not prevent launching LatticeBAS.

## 11. Updating the checkout

To retrieve later repository changes:

```powershell
git pull --ff-only
```

After an update, review changed dependency metadata. If the declared dependency versions change, update the environment accordingly and rerun the validation suite before using the application.

## 12. Quick-start command summary

For a Windows PowerShell setup where Git and CPython 3.14.5 are already installed:

```powershell
git clone https://github.com/Muhammad2775/LatticeBAS.git
cd LatticeBAS
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install customtkinter==6.0.0 matplotlib==3.11.2 networkx==3.7 jsonschema==4.26.0
python .\Validation.py
python .\LatticeBAS.py
```

If activation is blocked, replace `python` in the final commands with `\.venv\Scripts\python.exe`.

---

**Environment authority:** `.python-version` and `pyproject.toml` in the repository. If this guide and the repository metadata ever disagree after a deliberate project update, follow the current repository metadata and revise this guide in the same change.
