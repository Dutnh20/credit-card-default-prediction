"""Dashboard Streamlit: chấm điểm PD cho một khách hàng, tổng quan mô hình và trợ lý AI (qua API).

Chạy từ thư mục gốc dự án:  streamlit run dashboard/app.py
Cần chạy notebooks 01 -> 12 trước (tạo models/best_model/ và reports/).

Logic dùng chung nằm trong các notebook src/*.ipynb. App nạp code của chúng (chỉ các ô code) thay vì chép lại,
nên dashboard chấm điểm đúng như notebook: clean() -> build_features() -> score(). Tab chấm điểm và tổng quan
chạy được cả khi API tắt; chỉ phần AI gọi API.
"""
import hashlib
import json
import numbers
import os
from pathlib import Path

import altair as alt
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
PAY_CODE = {v: k for k, v in PAY_STATUS.items()}
EDUCATION = {1: "Sau đại học", 2: "Đại học", 3: "Trung học", 4: "Khác", 5: "Không rõ (5)", 6: "Không rõ (6)", 0: "Không rõ (0)"}
MARRIAGE = {1: "Đã kết hôn", 2: "Độc thân", 3: "Khác", 0: "Không rõ"}
MONTHS = ["T9/2005", "T8/2005", "T7/2005", "T6/2005", "T5/2005", "T4/2005"]   # chỉ số 1..6 trong dữ liệu gốc
RAW_PAY = ["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]
TIER_COLOR = {"1 - Thấp": "#16a34a", "2 - Theo dõi": "#ca8a04", "3 - Cao": "#ea580c", "4 - Rất cao": "#dc2626"}
UP, DOWN = "#dc2626", "#16a34a"   # tăng / giảm rủi ro
KB_EXAMPLES = ["Chính sách cho khách hạng 3 là gì?", "Chỉ số KS dùng để đo điều gì?", "Mô hình đạt AUC bao nhiêu?"]
AGENT_EXAMPLES = ["Khách 2 rủi ro thế nào, cần làm gì, theo tài liệu nào?",
                  "Tỷ lệ default thực tế theo hạn mức tín dụng?", "Khách hạng 4 cần xử lý ra sao?"]

CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1400px;}
.hero {background: linear-gradient(120deg, #312e81 0%, #4f46e5 55%, #0ea5e9 100%); color: #fff;
       border-radius: 18px; padding: 1.4rem 1.8rem; margin-bottom: 1.2rem; box-shadow: 0 8px 24px rgba(49,46,129,.25);}
.hero h1 {color: #fff; font-size: 1.9rem; margin: 0 0 .2rem 0; padding: 0;}
.hero p {color: #e0e7ff; margin: 0 0 .8rem 0;}
.chip {display: inline-block; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.28);
       border-radius: 999px; padding: .15rem .7rem; margin: 0 .35rem .35rem 0; font-size: .82rem;}
.risk {border-radius: 16px; padding: 1.1rem 1.3rem; color: #fff; margin-bottom: .8rem;}
.risk .label {opacity: .9; font-size: .85rem; text-transform: uppercase; letter-spacing: .04em;}
.risk .pd {font-size: 2.6rem; font-weight: 800; line-height: 1.1;}
.risk .tag {display: inline-block; background: rgba(255,255,255,.22); border-radius: 999px;
            padding: .1rem .7rem; margin-right: .4rem; font-weight: 600; font-size: .9rem;}
.scale {position: relative; height: 12px; border-radius: 999px; overflow: hidden; display: flex; margin: .6rem 0 .2rem 0;}
.scale-wrap {position: relative;}
.marker {position: absolute; top: -5px; width: 4px; height: 22px; background: #0f172a; border-radius: 2px;}
.scale-legend {display: flex; justify-content: space-between; font-size: .75rem; color: #64748b;}
.action {background: #fff; border: 1px solid #e2e8f0; border-left: 5px solid var(--c); border-radius: 12px;
         padding: .8rem 1rem; margin-bottom: .6rem;}
div[data-testid="stMetric"] {background: #fff;}
</style>
"""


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


@st.cache_data(ttl=15, show_spinner=False)
def api_health():
    """Trạng thái API cho sidebar; None nếu không kết nối được."""
    try:
        r = httpx.get(f"{API_URL}/health", timeout=2)
        return r.json() if r.is_success else None
    except httpx.HTTPError:
        return None


@st.cache_data
def load_test_customers():
    """Dữ liệu gốc của khách test (để điền sẵn form) + PD và nhãn thực tế."""
    raw = S["load_raw"]().astype({"ID": "int64"}).set_index("ID")
    pred = pd.read_csv(S["PROCESSED_DIR"] / "test_predictions.csv", index_col="id")
    return raw.loc[pred.index], pred


def signed_bars(values, height):
    """Biểu đồ thanh ngang: đỏ = làm tăng rủi ro, xanh = làm giảm rủi ro."""
    df = pd.DataFrame({"tên": values.index, "giá trị": values.to_numpy()})
    return (alt.Chart(df).mark_bar(cornerRadiusEnd=4)
            .encode(x=alt.X("giá trị:Q", title="đóng góp (log-odds)"), y=alt.Y("tên:N", sort="-x", title=None),
                    color=alt.when(alt.datum["giá trị"] > 0).then(alt.value(UP)).otherwise(alt.value(DOWN)),
                    tooltip=["tên", alt.Tooltip("giá trị:Q", format="+.3f")])
            .properties(height=height))


def risk_card(pd_value, decision, tier, cutoffs):
    """Thẻ màu theo hạng: PD lớn, hạng, quyết định và thang PD với các ngưỡng hạng."""
    color = TIER_COLOR[tier]
    bounds = [0, *cutoffs, 1]
    segs = "".join(f'<div style="width:{(b - a) * 100:.2f}%;background:{TIER_COLOR[t]}"></div>'
                   for a, b, t in zip(bounds, bounds[1:], TIER_COLOR))
    st.markdown(f"""
<div class="risk" style="background:linear-gradient(135deg,{color},{color}cc)">
  <div class="label">Xác suất vỡ nợ tháng tới</div>
  <div class="pd">{pd_value:.1%}</div>
  <span class="tag">Hạng {tier}</span><span class="tag">{decision.capitalize()}</span>
</div>
<div class="scale-wrap"><div class="scale">{segs}</div>
  <div class="marker" style="left:calc({min(pd_value, 1) * 100:.2f}% - 2px)"></div></div>
<div class="scale-legend"><span>0%</span>{"".join(f"<span>{c:.0%}</span>" for c in cutoffs)}<span>100%</span></div>
""", unsafe_allow_html=True)


def show_explanation(res):
    e = res["explanation"]
    with st.container(border=True):
        top = st.container(horizontal=True)
        top.markdown("#### :material/auto_awesome: Giải thích của AI")
        top.badge(f"nguồn: {res['source']}", color="green" if res["source"] in ("llm", "cached") else "orange")
        st.markdown(f"**Tóm tắt.** {e['summary']}")
        for f in e["factors"]:
            arrow = ":red[▲ tăng rủi ro]" if f["direction"] == "tăng rủi ro" else ":green[▼ giảm rủi ro]"
            st.markdown(f"- **{f['group']}** · {arrow}: {f['evidence']}")
        st.markdown(f"**Hành động đề xuất.** {e['recommended_action']}")
        st.markdown("**Thư gửi khách hàng**")
        st.info(e["customer_message"], icon=":material/mail:")
        for c in e["caveats"]:
            st.caption(f":material/info: {c}")
        for p in res["problems"]:
            st.warning(p)


st.set_page_config(page_title="Credit Risk AI", page_icon="💳", layout="wide")
S = load_src()
if not (S["BEST_MODEL_DIR"] / "model_metadata.json").exists():
    st.error("Chưa có models/best_model/. Hãy chạy notebooks 01 -> 12 trước.")
    st.stop()
META = S["load_metadata"](S["BEST_MODEL_DIR"])
CUTOFFS = META["risk_tiers"]["cutoffs"]
THRESHOLD = META["decision"]["threshold"]
FN, FP = META["decision"]["cost_ratio_fn_fp"]
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(f"""
<div class="hero">
  <h1>💳 Credit Risk AI</h1>
  <p>Dự đoán xác suất vỡ nợ (PD) thẻ tín dụng · giải thích bằng AI · trợ lý chính sách và agent phân tích</p>
  <span class="chip">Mô hình {META['model']}</span><span class="chip">AUC test {META['test_metrics']['AUC']:.3f}</span>
  <span class="chip">Can thiệp khi PD ≥ {THRESHOLD:.2f}</span><span class="chip">Chi phí FN : FP = {FN} : {FP} (giả định)</span>
</div>""", unsafe_allow_html=True)

raw_test, pred_test = load_test_customers()
with st.sidebar:
    st.markdown("### :material/person_search: Khách hàng")
    pick = st.selectbox("Điền sẵn từ một khách trong tập test (id), hoặc chọn 'nhập tay'",
                        ["nhập tay", *pred_test.index[:500].tolist()], index=1)
    st.markdown("### :material/monitor_heart: Hệ thống")
    health = api_health()
    st.markdown(f":green[● API đang chạy] · {health['model_version']}" if health else ":red[● API không kết nối]")
    st.caption(f"{API_URL} · phần AI cần API và GEMINI_API_KEY")
    st.markdown("### :material/stacked_bar_chart: Hạng rủi ro")
    bounds = [0, *CUTOFFS, 1]
    for (tier, color), a, b in zip(TIER_COLOR.items(), bounds, bounds[1:]):
        st.markdown(f'<span style="color:{color}">■</span> **{tier}** · PD {a:.0%}–{b:.0%}', unsafe_allow_html=True)

tab_score, tab_overview, tab_ai = st.tabs([":material/speed: Chấm điểm khách hàng", ":material/insights: Tổng quan mô hình",
                                           ":material/smart_toy: Trợ lý AI"])

with tab_score:
    base = raw_test.loc[pick] if pick != "nhập tay" else pd.Series(
        {"LIMIT_BAL": 50000, "AGE": 30, "EDUCATION": 2, "MARRIAGE": 2, **{c: 0 for c in RAW_PAY},
         **{f"BILL_AMT{i}": 20000 for i in range(1, 7)}, **{f"PAY_AMT{i}": 2000 for i in range(1, 7)}})
    k = f"_{pick}"   # key theo khách: đổi khách thì form nạp lại giá trị
    form_col, result_col = st.columns([1.25, 1], gap="large")

    with form_col:
        with st.container(border=True):
            st.markdown("##### :material/badge: Hồ sơ")
            c1, c2 = st.columns(2)
            values = {
                "LIMIT_BAL": c1.number_input("Hạn mức (NT$)", min_value=1000, max_value=10_000_000, step=10000,
                                             value=int(base["LIMIT_BAL"]), key="limit" + k),
                "AGE": c2.number_input("Tuổi", min_value=18, max_value=100, value=int(base["AGE"]), key="age" + k),
                "EDUCATION": c1.selectbox("Học vấn", list(EDUCATION), format_func=EDUCATION.get,
                                          index=list(EDUCATION).index(int(base["EDUCATION"])), key="edu" + k),
                "MARRIAGE": c2.selectbox("Hôn nhân", list(MARRIAGE), format_func=MARRIAGE.get,
                                         index=list(MARRIAGE).index(int(base["MARRIAGE"])), key="mar" + k),
            }
            st.caption("Tuổi, học vấn, hôn nhân không bao giờ được dùng làm lý do quyết định.")
        with st.container(border=True):
            st.markdown("##### :material/calendar_month: Lịch sử 6 tháng")
            st.caption("T9/2005 là tháng gần nhất. Khoản trả tháng i dùng để trả sao kê tháng trước đó. Sửa trực tiếp trong bảng.")
            history = pd.DataFrame({
                "Tháng": MONTHS,
                "Trạng thái trả nợ": [PAY_STATUS[int(base[c])] for c in RAW_PAY],
                "Dư nợ sao kê": [int(base[f"BILL_AMT{i}"]) for i in range(1, 7)],
                "Số tiền đã trả": [int(base[f"PAY_AMT{i}"]) for i in range(1, 7)]})
            edited = st.data_editor(history, key="hist" + k, hide_index=True, width="stretch", num_rows="fixed",
                                    disabled=["Tháng"], column_config={
                                        "Trạng thái trả nợ": st.column_config.SelectboxColumn(options=list(PAY_STATUS.values()), required=True),
                                        "Dư nợ sao kê": st.column_config.NumberColumn(min_value=-10_000_000, max_value=10_000_000,
                                                                                      step=1000, format="%d", required=True),
                                        "Số tiền đã trả": st.column_config.NumberColumn(min_value=0, max_value=10_000_000,
                                                                                        step=1000, format="%d", required=True)})
            edited = edited.fillna(history)   # ô bị xoá trắng: giữ giá trị cũ
            for i, row in enumerate(edited.itertuples(index=False), start=1):
                values[RAW_PAY[i - 1]] = PAY_CODE[row[1]]
                values[f"BILL_AMT{i}"], values[f"PAY_AMT{i}"] = int(row[2]), int(row[3])

    # Cùng đường đi với notebook: dữ liệu gốc -> clean -> build_features -> score / SHAP
    raw = pd.DataFrame([{"ID": 0 if pick == "nhập tay" else int(pick), **values}])
    features = S["build_features"](S["clean"](raw))
    result = S["score"](features, S["BEST_MODEL_DIR"]).iloc[0]
    shap = S["shap_contributions"](features, S["BEST_MODEL_DIR"])
    tier = str(S["assign_tier"]([result["pd"]], CUTOFFS)[0])
    action = S["TIER_ACTIONS"][tier]

    with result_col:
        risk_card(result["pd"], result["decision"], tier, CUTOFFS)
        m1, m2, m3 = st.columns(3)
        m1.metric("PD (xác suất default tháng tới)", f"{result['pd']:.1%}", border=True)
        m2.metric("Quyết định", result["decision"], border=True)
        m3.metric("Hạng rủi ro", tier, border=True)
        st.markdown(f'<div class="action" style="--c:{TIER_COLOR[tier]}"><b>Hành động:</b> {action["hành động"]}<br>'
                    f'<b>Theo dõi:</b> {action["theo dõi"]}</div>', unsafe_allow_html=True)
        if pick != "nhập tay":
            actual = pred_test.loc[pick, "default"]
            edited_note = "" if raw.drop(columns="ID").iloc[0].equals(raw_test.loc[pick, list(values)].astype("int64")) \
                else " · đã sửa so với dữ liệu gốc"
            st.caption(f"Thực tế (tập test): {'default' if actual == 1 else 'không default'}{edited_note}")

    reasons = S["group_contributions"](shap).iloc[0].sort_values(ascending=False)
    top = shap.drop(columns="base").iloc[0]
    top = top.reindex(top.abs().sort_values(ascending=False).index[:8])
    left, right = st.columns(2, gap="large")
    with left.container(border=True):
        st.markdown("##### Đóng góp theo nhóm lý do")
        st.caption("Đỏ = làm tăng rủi ro, xanh = làm giảm rủi ro (SHAP, log-odds).")
        st.altair_chart(signed_bars(reasons, 220), width="stretch")
    with right.container(border=True):
        st.markdown("##### 8 feature ảnh hưởng nhiều nhất")
        st.caption("Rê chuột lên thanh để xem giá trị đóng góp.")
        shown = {f: f"{f} = {v:.4g}" if isinstance(v := features.iloc[0][f], numbers.Number) else f"{f} = {v}" for f in top.index}
        st.altair_chart(signed_bars(top.rename(shown), 220), width="stretch")

    # Giải thích AI lưu trong session theo bộ dữ liệu nhập: trang chạy lại không làm mất, sửa dữ liệu thì ẩn bản cũ
    input_key = hashlib.sha1(json.dumps(values, sort_keys=True).encode()).hexdigest()
    if st.button("Giải thích bằng AI", type="primary", icon=":material/auto_awesome:"):
        with st.spinner("Đang chấm điểm và giải thích..."):
            scored = call_api("/score", values)
            res = call_api(f"/predictions/{scored['prediction_id']}/explain", timeout=180) if scored else None
        if res:
            st.session_state["explain"] = {"key": input_key, "res": res}
    saved = st.session_state.get("explain")
    if saved and saved["key"] == input_key:
        show_explanation(saved["res"])

with tab_overview:
    reports, figures = S["REPORTS_DIR"], S["FIGURES_DIR"]
    t = META["test_metrics"]
    cols = st.columns(5)
    for col, key in zip(cols, ["AUC", "Gini", "KS", "PR-AUC", "Brier"]):
        col.metric(f"{key} (test)", f"{t[key]:.3f}", border=True)
    left, right = st.columns(2, gap="large")
    with left.container(border=True):
        st.markdown("##### So sánh mô hình (test)")
        st.dataframe(pd.read_csv(reports / "model_comparison.csv", index_col="model").round(4), width="stretch")
    with right.container(border=True):
        st.markdown("##### Fairness (test)")
        st.caption("Giới tính và tuổi không phải feature của mô hình.")
        st.dataframe(pd.read_csv(reports / "fairness.csv", index_col=["thuộc tính", "nhóm"]).round(3), width="stretch")
    with st.container(border=True):
        st.markdown("##### Hạng rủi ro và hành động (test)")
        tiers = pd.read_csv(reports / "risk_analysis.csv", index_col="tier")
        st.dataframe(S["action_table"](tiers)[["n", "tỷ trọng khách", "pd_mean", "default_rate", "% số ca default",
                                               "hành động", "theo dõi"]].round(3), width="stretch")
    st.markdown("##### Hình")
    for pair in [(("roc_pr_test.png", "ROC và Precision-Recall"), ("shap_top15.png", "15 feature quan trọng nhất (SHAP)")),
                 (("decile_test.png", "Default rate theo decile PD"), ("risk_tiers_test.png", "Hạng rủi ro")),
                 (("calibration_oof.png", "Calibration (OOF)"), ("cost_curve.png", "Chi phí theo ngưỡng"))]:
        for col, (img, caption) in zip(st.columns(2, gap="large"), pair):
            with col.container(border=True):
                st.image(str(figures / img), caption=caption)

with tab_ai:
    kb_col, agent_col = st.columns([1, 1.2], gap="large")

    with kb_col.container(border=True):
        st.markdown("#### :material/menu_book: Hỏi tài liệu")
        st.caption("Trả lời chỉ từ tài liệu chính sách nội bộ, có dẫn nguồn. Gõ có dấu hoặc không dấu đều được.")
        with st.form("kb_form", border=False):
            question = st.text_input("Câu hỏi về chính sách / quy trình", max_chars=1000)
            asked = st.form_submit_button("Hỏi", type="primary", icon=":material/search:")
        examples = st.container(horizontal=True)
        clicked = [ex for ex in KB_EXAMPLES if examples.button(ex, key=f"kb_ex_{ex}", type="tertiary")]   # vẽ đủ mọi nút
        question = clicked[0] if clicked else question if asked else ""
        if question.strip():
            with st.spinner("Đang tra tài liệu..."):
                res = call_api("/kb/ask", {"question": question}, timeout=180)
            if res:
                st.session_state.setdefault("kb_history", []).insert(0, {"q": question, "res": res})
        for item in st.session_state.get("kb_history", [])[:5]:   # 5 câu gần nhất, mới nhất trên cùng
            with st.container(border=True):
                st.markdown(f"**:material/help: {item['q']}**")
                st.markdown(item["res"]["answer"])
                if item["res"]["sources"]:
                    with st.expander(f"Nguồn ({len(item['res']['sources'])})"):
                        for src in item["res"]["sources"]:
                            st.markdown(f"**[{src['n']}] {src['title']}** · `{src['source']}`")
                            st.caption(src["cited_text"])

    with agent_col.container(border=True):
        head = st.container(horizontal=True, vertical_alignment="center")
        head.markdown("#### :material/smart_toy: Agent phân tích")
        chat = st.session_state.setdefault("chat", [])   # luôn xen kẽ user/assistant, bắt đầu bằng user
        if head.button("Xoá hội thoại", icon=":material/delete:", disabled=not chat):
            chat.clear()
            st.rerun()
        st.caption("Agent tự gọi công cụ: hồ sơ khách, chấm điểm, giải thích, tra tài liệu, SQL chỉ đọc.")
        box = st.container(height=460, border=False)
        with box:
            if not chat:
                st.markdown(":gray[Chưa có hội thoại. Chọn một câu gợi ý hoặc gõ câu hỏi bên dưới.]")
            for turn in chat:
                with st.chat_message(turn["role"]):
                    st.markdown(turn["content"])
                    if turn.get("tool_calls"):
                        with st.expander(f"Công cụ đã gọi ({len(turn['tool_calls'])})"):
                            st.json(turn["tool_calls"])
        examples = st.container(horizontal=True)
        clicked = [ex for ex in AGENT_EXAMPLES if examples.button(ex, key=f"agent_ex_{ex}", type="tertiary")]
        message = st.chat_input("Hỏi agent (ví dụ: khách 2 rủi ro thế nào, cần làm gì, theo tài liệu nào)", max_chars=2000)
        message = message or (clicked[0] if clicked else None)
        if message:
            with box:
                with st.chat_message("user"):
                    st.markdown(message)
            history = [{"role": t["role"], "content": t["content"][:8000]} for t in chat[-20:]]   # API giới hạn 20 lượt, 8000 ký tự
            with st.spinner("Agent đang làm việc..."):
                res = call_api("/agent/chat", {"message": message, "history": history}, timeout=180)
            if res:   # chỉ lưu khi thành công để lịch sử luôn xen kẽ
                chat += [{"role": "user", "content": message},
                         {"role": "assistant", "content": res["answer"], "tool_calls": res["tool_calls"]}]
                st.rerun()
