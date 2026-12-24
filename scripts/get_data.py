"""Fetch the mirror copy of the dataset at the audited commit and check its checksum."""
import hashlib, shutil, subprocess, tempfile
from pathlib import Path
COMMIT = "35b2729b7bb4c46831cb4fb4efde29edd3a8dd7e"
SHA = "be2480b1fcb1fa123f90d731f63ab3cf44f6c97cba0a38eabee93759d411c6f7"
dest = Path(__file__).resolve().parents[1] / "data/raw/onlineretail2.rda"
with tempfile.TemporaryDirectory() as t:
    subprocess.run(["git", "clone", "-q", "https://github.com/allanvc/onlineretail2.git", t], check=True)
    subprocess.run(["git", "-C", t, "checkout", "-q", COMMIT], check=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(t) / "data/onlineretail2.rda", dest)
(dest.parents[1] / "processed").mkdir(exist_ok=True)
assert hashlib.sha256(dest.read_bytes()).hexdigest() == SHA, "checksum mismatch"
print("saved", dest)
