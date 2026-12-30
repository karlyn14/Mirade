"""One-time step before publishing: rename the package folder `app/` to `mirade/` and fix every import.
Run from the project folder:  py -3.11 scripts/rename_app_to_mirade.py   (then: py -3.11 -m pytest -q)
Only imports and module paths are changed; the FastAPI variable called `app` is left alone. Safe to run twice."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP = ("/.git", "/.venv", "/venv", "__pycache__", "/experiments", "/benchmark", "/dashboard", "/node_modules")
if os.path.isdir(os.path.join(ROOT, "app")) and not os.path.exists(os.path.join(ROOT, "mirade")):
    os.rename(os.path.join(ROOT, "app"), os.path.join(ROOT, "mirade"))
    print("renamed app/ -> mirade/")
changed = 0
for root, _, files in os.walk(ROOT):
    if any(x in root.replace("\\", "/") for x in SKIP):
        continue
    for f in files:
        p = os.path.join(root, f)
        if f.endswith(".py"):
            s = o = open(p, encoding="utf-8").read()
            s = re.sub(r"\bfrom app(\.| import)", r"from mirade\1", s)
            s = re.sub(r"\bimport app\b(?!\w)", "import mirade", s)
            s = re.sub(r"([\"'])app\.(\w+)", r"\1mirade.\2", s)          # module paths in strings (monkeypatch targets)
            s = re.sub(r"\(see app/(\w+\.py)\)", r"(see mirade/\1)", s)
        elif f.endswith(".md") and (f == "README.md" or "/docs" in root.replace("\\", "/")):
            s = o = open(p, encoding="utf-8").read()
            s = re.sub(r"`app/(\w+\.py)`", r"`mirade/\1`", s)
            s = s.replace("| `app/` |", "| `mirade/` |")
        else:
            continue
        if s != o:
            open(p, "w", encoding="utf-8").write(s)
            changed += 1
print(f"updated {changed} files. Now run: py -3.11 -m pytest -q")
