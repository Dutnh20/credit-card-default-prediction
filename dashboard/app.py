"""Dashboard Streamlit: chấm điểm PD cho một khách hàng + tổng quan kết quả mô hình.

Chạy từ thư mục gốc dự án:  streamlit run dashboard/app.py
Cần chạy notebooks 01 -> 12 trước (tạo models/best_model/ và reports/).

Logic dùng chung nằm trong các notebook src/*.ipynb. App nạp code của chúng (chỉ các ô code) thay vì chép lại,
nên dashboard chấm điểm đúng như notebook: clean() -> build_features() -> score().
"""
import os
from pathlib import Path

import httpx
import nbformat
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)   # src/data/load_data tìm thư mục gốc từ thư mục đang chạy
API_URL = os.environ.get("API_URL", "http://localhost:8000")
SRC_NOTEBOOKS = ["data/load_data", "data/preprocessing", "features/feature_engineering",
                 "models/predict", "risk/segmentation", "risk/recommendations"]

PAY_STATUS = {-2: "-2: không phát sinh chi tiêu", -1: "-1: trả đủ", 0: "0: trả tối thiểu (xoay vòng)",
              **{k: f"{k}: trễ {k} tháng" for k in range(1, 9)}}
EDUCATION = {1: "Sau đại học", 2: "Đại học", 3: "Trung học", 4: "Khác", 5: "Không rõ (5)", 6: "Không rõ (6)", 0: "Không rõ (0)"}
MARRIAGE = {1: "Đã kết hôn", 2: "Độc thân", 3: "Khác", 0: "Không rõ"}
MONTHS = ["T9", "T8", "T7", "T6", "T5", "T4"]          # chỉ số 1..6 trong dữ liệu gốc
RAW_PAY = ["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]


@st.cache_resource
def load_src():
    ns = {}
    for name in SRC_NOTEBOOKS:
        nb = nbformat.read(ROOT / "src" / f"{name}.ipynb", as_version=4)
        for cell in nb.cells:
            if cell.cell_type == "code":
                exec(compile(cell.source, f"src/{name}.ipynb", "exec"), ns)
    return ns


def call_api(path, body=None, timeout=60):
    """POST tới API; trả JSON, hoặc None kèm st.warning khi lỗi kết nối / timeout / mã khác 2xx (không ném exception)."""
    try:
        r = httpx.post(f"{API_URL}{path}", json=body, timeout=timeout)
    except httpx.HTTPError as e:
        st.warning(f"Không gọi được API ({API_URL}): {type(e).__name__}")
        return None
    if r.is_success:
        return r.json()
    try:
        detail = r.json().get("detail", r.text)
    except ValueError:
        detail = r.text
    st.warning(f"API trả lỗi {r.status_code}: {detail}")
    return None


@st.cache_data
def load_test_customers():
    """Dữ liệu gốc của khách test (để điền sẵn form) + PD và nhãn thực tế."""
    raw = S["load_raw"]().astype({"ID": "int64"}).set_index("ID")
    pred = pd.read_csv(S["PROCESSED_DIR"] / "test_predictions.csv", index_col="id")
    return raw.loc[pred.index], pred


S = load_src()
st.set_page_config(page_title="Credit card default - PD", layout="wide")
if not (S["BEST_MODEL_DIR"] / "model_metadata.json").exists():
    st.error("Chưa có models/best_model/. Hãy chạy notebooks 01 -> 12 trước.")
    st.stop()
META = S["load_metadata"](S["BEST_MODEL_DIR"])
CUTOFFS = META["risk_tiers"]["cutoffs"]

st.title("Dự đoán khả năng vỡ nợ thẻ tín dụng")
st.caption(f"Mô hình {META['model']} · AUC test {META['test_metrics']['AUC']:.3f} · "
           f"can thiệp khi PD ≥ {META['decision']['threshold']:.2f} (giả định chi phí FN : FP = "
           f"{META['decision']['cost_ratio_fn_fp'][0]} : {META['decision']['cost_ratio_fn_fp'][1]})")
tab_score, tab_overview, tab_ai = st.tabs(["Chấm điểm khách hàng", "Tổng quan mô hình", "Trợ lý AI"])

with tab_score:
    raw_test, pred_test = load_test_customers()
    pick = st.selectbox("Điền sẵn từ một khách trong tập test (id), hoặc chọn 'nhập tay'",
                        ["nhập tay", *pred_test.index[:500].tolist()], index=1)
    base = raw_test.loc[pick] if pick != "nhập tay" else pd.Series(
        {"LIMIT_BAL": 50000, "AGE": 30, "EDUCATION": 2, "MARRIAGE": 2, **{c: 0 for c in RAW_PAY},
         **{f"BILL_AMT{i}": 20000 for i in range(1, 7)}, **{f"PAY_AMT{i}": 2000 for i in range(1, 7)}})
    k = f"_{pick}"   # key theo khách: đổi khách thì form nạp lại giá trị

    c1, c2, c3, c4 = st.columns(4)
    values = {
        "LIMIT_BAL": c1.number_input("Hạn mức (NT$)", min_value=1000, max_value=10_000_000, step=10000,
                                     value=int(base["LIMIT_BAL"]), key="limit" + k),
        "AGE": c2.number_input("Tuổi", min_value=18, max_value=100, value=int(base["AGE"]), key="age" + k),
        "EDUCATION": c3.selectbox("Học vấn", list(EDUCATION), format_func=EDUCATION.get,
                                  index=list(EDUCATION).index(int(base["EDUCATION"])), key="edu" + k),
        "MARRIAGE": c4.selectbox("Hôn nhân", list(MARRIAGE), format_func=MARRIAGE.get,
                                 index=list(MARRIAGE).index(int(base["MARRIAGE"])), key="mar" + k),
    }
    st.markdown("**Lịch sử 6 tháng** (T9/2005 là tháng gần nhất). Khoản trả tháng i dùng để trả sao kê tháng trước đó.")
    for i, (month, col) in enumerate(zip(MONTHS, st.columns(6)), start=1):
        col.markdown(f"**{month}**")
        values[RAW_PAY[i - 1]] = col.selectbox("Trạng thái", list(PAY_STATUS), format_func=PAY_STATUS.get,
                                               index=list(PAY_STATUS).index(int(base[RAW_PAY[i - 1]])), key=f"pay{i}" + k)
        values[f"BILL_AMT{i}"] = col.number_input("Dư nợ sao kê", min_value=-10_000_000, max_value=10_000_000, step=1000,
                                                  value=int(base[f"BILL_AMT{i}"]), key=f"bill{i}" + k)
        values[f"PAY_AMT{i}"] = col.number_input("Số tiền đã trả", min_value=0, max_value=10_000_000, step=1000,
                                                 value=int(base[f"PAY_AMT{i}"]), key=f"pamt{i}" + k)

    # Cùng đường đi với notebook: dữ liệu gốc -> clean -> build_features -> score / SHAP
    raw = pd.DataFrame([{"ID": 0 if pick == "nhập tay" else int(pick), **values}])
    features = S["build_features"](S["clean"](raw))
    result = S["score"](features, S["BEST_MODEL_DIR"]).iloc[0]
    shap = S["shap_contributions"](features, S["BEST_MODEL_DIR"])
    tier = str(S["assign_tier"]([result["pd"]], CUTOFFS)[0])

    st.divider()
    m1, m2, m3 = st.columns(3)
    m1.metric("PD (xác suất default tháng tới)", f"{result['pd']:.1%}")
    m2.metric("Quyết định", result["decision"])
    m3.metric("Hạng rủi ro", tier)
    action = S["TIER_ACTIONS"][tier]
    st.info(f"**Hành động:** {action['hành động']}  \n**Theo dõi:** {action['theo dõi']}")
    if pick != "nhập tay":
        actual = pred_test.loc[pick, "default"]
        st.caption(f"Thực tế (tập test): {'default' if actual == 1 else 'không default'}"
                   + ("" if raw.drop(columns="ID").iloc[0].equals(raw_test.loc[pick, list(values)].astype("int64"))
                      else " · đã sửa so với dữ liệu gốc"))

    reasons = S["group_contributions"](shap).iloc[0].sort_values(ascending=False)
    left, right = st.columns(2)
    left.markdown("**Đóng góp theo nhóm lý do** (log-odds; dương = làm tăng rủi ro)")
    left.bar_chart(reasons, horizontal=True)
    top = shap.drop(columns="base").iloc[0]
    top = top.reindex(top.abs().sort_values(ascending=False).index[:8])
    right.markdown("**8 feature ảnh hưởng nhiều nhất**")
    right.dataframe(pd.DataFrame({"giá trị": features.iloc[0][top.index].astype(str), "SHAP": top.round(3),
                                  "tác động": ["↑ rủi ro" if v > 0 else "↓ rủi ro" for v in top]}))

    if st.button("Giải thích bằng AI"):
        with st.spinner("Đang chấm điểm và giải thích..."):
            scored = call_api("/score", values)
            res = call_api(f"/predictions/{scored['prediction_id']}/explain", timeout=180) if scored else None
        if res:
            e = res["explanation"]
            st.caption(f"Nguồn: {res['source']}")
            st.markdown(f"**Tóm tắt:** {e['summary']}")
            for f in e["factors"]:
                st.markdown(f"- **{f['group']}** ({f['direction']}): {f['evidence']}")
            st.markdown(f"**Hành động đề xuất:** {e['recommended_action']}")
            st.markdown(f"**Thư gửi khách:** {e['customer_message']}")
            for c in e["caveats"]:
                st.caption(c)
            for p in res["problems"]:
                st.warning(p)

with tab_overview:
    reports, figures = S["REPORTS_DIR"], S["FIGURES_DIR"]
    t = META["test_metrics"]
    cols = st.columns(5)
    for col, key in zip(cols, ["AUC", "Gini", "KS", "PR-AUC", "Brier"]):
        col.metric(f"{key} (test)", f"{t[key]:.3f}")
    st.subheader("So sánh mô hình (test)")
    st.dataframe(pd.read_csv(reports / "model_comparison.csv", index_col="model").round(4))
    st.subheader("Hạng rủi ro và hành động (test)")
    tiers = pd.read_csv(reports / "risk_analysis.csv", index_col="tier")
    st.dataframe(S["action_table"](tiers)[["n", "tỷ trọng khách", "pd_mean", "default_rate", "% số ca default",
                                           "hành động", "theo dõi"]].round(3))
    st.subheader("Fairness (test; giới tính và tuổi không phải feature)")
    st.dataframe(pd.read_csv(reports / "fairness.csv", index_col=["thuộc tính", "nhóm"]).round(3))
    st.subheader("Hình")
    for left_img, right_img in [("roc_pr_test.png", "shap_top15.png"), ("decile_test.png", "risk_tiers_test.png"),
                                ("calibration_oof.png", "cost_curve.png")]:
        a, b = st.columns(2)
        a.image(str(figures / left_img))
        b.image(str(figures / right_img))

with tab_ai:
    st.subheader("Hỏi tài liệu")
    question = st.text_input("Câu hỏi về chính sách / quy trình (ví dụ: chính sách cho hạng 3?)", max_chars=1000)
    if st.button("Hỏi") and question.strip():
        with st.spinner("Đang tra tài liệu..."):
            res = call_api("/kb/ask", {"question": question}, timeout=180)
        if res:
            st.markdown(res["answer"])
            for src in res["sources"]:
                st.caption(f"[{src['n']}] {src['title']} ({src['source']}): {src['cited_text']}")

    st.subheader("Agent")
    chat = st.session_state.setdefault("chat", [])   # luôn xen kẽ user/assistant, bắt đầu bằng user
    for turn in chat:
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])
            if turn.get("tool_calls"):
                with st.expander(f"Công cụ đã gọi ({len(turn['tool_calls'])})"):
                    st.json(turn["tool_calls"])
    if message := st.chat_input("Hỏi agent (ví dụ: khách 2 rủi ro thế nào, cần làm gì, theo tài liệu nào)", max_chars=2000):
        with st.chat_message("user"):
            st.markdown(message)
        history = [{"role": t["role"], "content": t["content"][:8000]} for t in chat[-20:]]   # API giới hạn 20 lượt, 8000 ký tự
        with st.spinner("Agent đang làm việc..."):
            res = call_api("/agent/chat", {"message": message, "history": history}, timeout=180)
        if res:   # chỉ lưu khi thành công để lịch sử luôn xen kẽ
            chat += [{"role": "user", "content": message},
                     {"role": "assistant", "content": res["answer"], "tool_calls": res["tool_calls"]}]
            st.rerun()
