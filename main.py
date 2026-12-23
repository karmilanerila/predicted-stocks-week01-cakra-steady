"""Sandbox entrypoint: copy PREDICTED.json to /output/PREDICTED.json."""
import os
import shutil

src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
if not os.path.isfile(src):
    raise SystemExit(f"PREDICTED.json missing at {src}")
os.makedirs("/output", exist_ok=True)
shutil.copyfile(src, "/output/PREDICTED.json")
print(f"wrote /output/PREDICTED.json ({os.path.getsize(src)} bytes)")
