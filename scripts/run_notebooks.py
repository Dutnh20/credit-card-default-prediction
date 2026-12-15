"""Chạy notebook (hỗ trợ glob) bằng nbclient; không ghi output vào file.

Dùng:  .venv\\Scripts\\python.exe scripts\\run_notebooks.py tests\\test_x.ipynb
"""
import glob
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError

sys.stdout.reconfigure(errors="replace")   # console Windows cp1252 không in được tiếng Việt
for pattern in sys.argv[1:]:
    if not glob.glob(pattern):
        print(f"FAIL không có notebook nào khớp: {pattern}")
        sys.exit(1)
    for path in map(Path, sorted(glob.glob(pattern))):
        nb = nbformat.read(path, as_version=4)
        start = time.time()
        client = NotebookClient(nb, timeout=None, kernel_name="python3",
                                resources={"metadata": {"path": str(path.resolve().parent)}})
        try:
            client.execute()
        except CellExecutionError as e:
            print(f"FAIL {path.name}\n{str(e)[-3000:]}")
            sys.exit(1)
        print(f"OK   {path.name} ({time.time() - start:.1f}s)")
