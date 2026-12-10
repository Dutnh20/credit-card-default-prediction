"""Nạp code (chỉ các ô code) của các notebook src/*.ipynb vào một namespace, như dashboard/app.py."""
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
# Thứ tự nạp; mỗi task thêm notebook của mình vào cuối danh sách.
API_NOTEBOOKS = ["data/load_data", "data/preprocessing", "features/feature_engineering",
                 "models/predict", "risk/segmentation", "risk/recommendations", "db/database",
                 "service/scoring", "llm/explainer", "rag/knowledge_base", "rag/assistant", "agent/tools", "agent/agent"]


def load_src(names=API_NOTEBOOKS):
    ns = {"__name__": "src_notebooks"}
    for name in names:
        nb = nbformat.read(ROOT / "src" / f"{name}.ipynb", as_version=4)
        for cell in nb.cells:
            if cell.cell_type == "code":
                exec(compile(cell.source, f"src/{name}.ipynb", "exec"), ns)
    return ns
