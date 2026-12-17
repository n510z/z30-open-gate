"""Check local Markdown links with case-sensitive paths, even on Windows."""
from pathlib import Path
import re
root = Path(__file__).resolve().parents[1]
files = {p.relative_to(root).as_posix() for p in root.rglob("*")
         if not set(p.relative_to(root).parts) & {".git",".venv","private",".local","__pycache__"}}
count = 0
for name in files:
    if not name.endswith(".md"):
        continue
    p = root / name
    for url in re.findall(r"\]\(([^)]+)\)",p.read_text("utf8")):
        if url.startswith(("https://","http://","#")):
            continue
        target = (p.parent / url.split("#")[0]).resolve().relative_to(root).as_posix()
        if target not in files:
            raise ValueError((name,url))
        count+=1
print("PASS",count,"local documentation links")
