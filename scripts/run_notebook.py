import nbformat
from nbclient import NotebookClient
import sys
p = sys.argv[1] if len(sys.argv) > 1 else "notebooks/01_Data_Audit_and_Cleaning.ipynb"
nb = nbformat.read(p, 4)
NotebookClient(nb, timeout=1200, resources={"metadata": {"path": "notebooks"}}).execute()
nbformat.write(nb, p)
import base64
n = 0
for c in nb.cells:
    for o in c.get("outputs", []):
        d = o.get("data", {})
        if "image/png" in d:
            n += 1; open(f"/tmp/fig{n}.png", "wb").write(base64.b64decode(d["image/png"]))
        else:
            print(o.get("text") or d.get("text/plain", ""))
