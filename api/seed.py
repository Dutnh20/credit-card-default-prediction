"""Nạp 30000 khách hàng vào PostgreSQL (chạy lại an toàn). Chạy từ thư mục gốc: python api/seed.py"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)   # src/data/load_data tìm thư mục gốc từ thư mục đang chạy

from api.nbload import API_NOTEBOOKS, load_src  # noqa: E402

S = load_src(API_NOTEBOOKS)
engine = S["get_engine"]()
S["init_db"](engine)
df = S["clean"](S["load_raw"]())
print(S["load_clients"](engine, df, S["split_train_test"](df)))
print(S["ingest"](engine))   # kho tri thức: {source: số đoạn}
