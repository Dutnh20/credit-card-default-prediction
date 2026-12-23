"""Dashboard Streamlit: chấm điểm PD cho một khách hàng, tổng quan mô hình và trợ lý AI (qua API).

Chạy từ thư mục gốc dự án:  streamlit run dashboard/app.py
Cần chạy notebooks 01 -> 12 trước (tạo models/best_model/ và reports/).

Logic dùng chung nằm trong các notebook src/*.ipynb. App nạp code của chúng (chỉ các ô code) thay vì chép lại,
nên dashboard chấm điểm đúng như notebook: clean() -> build_features() -> score(). Tab chấm điểm và tổng quan
chạy được cả khi API tắt; chỉ phần AI gọi API.
"""
import hashlib
import json
import os
import re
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
FEATURE_VI = {   # tên hiển thị cho cán bộ tín dụng
    **{f"pay_{i}": f"Trạng thái trả nợ {m[:2]}" for i, m in enumerate(MONTHS, 1)},
    **{f"pay_amt{i}": f"Số tiền trả {m[:2]}" for i, m in enumerate(MONTHS, 1)},
    "avg_repayment_status": "Số tháng trễ trung bình", "delay_count": "Số kỳ trễ hạn", "max_repayment_status": "Lần trễ dài nhất (tháng)",
    "consecutive_delay_count": "Số kỳ trễ liên tiếp gần nhất", "recent_delay_flag": "Đang trễ hạn kỳ T9",
    "severe_delay_flag": "Từng trễ từ 3 tháng", "repayment_instability": "Số lần đổi giữa trả đúng và trễ",
    "limit_bal": "Hạn mức", "n_revolving": "Số kỳ trả tối thiểu", "recent_payment_behavior": "Tỷ lệ trả sao kê gần nhất",
    "payment_consistency": "Tỷ lệ tháng có trả tiền", "bill_to_limit_ratio": "Dư nợ trung bình / hạn mức",
    "avg_payment": "Số tiền trả trung bình", "max_payment": "Số tiền trả lớn nhất", "payment_trend": "Xu hướng số tiền trả",
    "payment_to_bill_ratio": "Tổng trả / tổng sao kê"}
TIER_COLOR = {"1 - Thấp": "#2F7D6B", "2 - Theo dõi": "#C9A227", "3 - Cao": "#CF6A22", "4 - Rất cao": "#A8243A"}
UP, DOWN = "#A8243A", "#2F7D6B"   # tăng / giảm rủi ro
KB_EXAMPLES = ["Chính sách cho khách hạng 3 là gì?", "Chỉ số KS dùng để đo điều gì?", "Mô hình đạt AUC bao nhiêu?"]
AGENT_EXAMPLES = ["Khách 2 rủi ro thế nào, cần làm gì, theo tài liệu nào?",
                  "Tỷ lệ vỡ nợ thực tế theo nhóm hạn mức tín dụng?", "Khách hạng 4 cần xử lý ra sao?"]

CSS = """
<style>
.block-container {padding-top: 2.25rem; padding-bottom: 4rem; max-width: 1240px;}
h1 {letter-spacing: -.02em; font-size: 2.25rem !important;}
h3 {font-size: 1.35rem !important;}
.stTabs [role="tab"] p {font-size: 1rem; font-weight: 500;}
.st-key-verdict {background: #fff; border-radius: 6px; padding: 1.5rem 1.75rem 1.25rem; border: 1px solid #D5DDE0;}
.st-key-verdict [data-testid="stMetricValue"] {font-size: 3.5rem; font-weight: 700; line-height: 1.1; letter-spacing: -.03em;}
.call {font-size: 1.6rem; font-weight: 700; line-height: 1.3;}
.muted {color: #52646A;}
.ruler {position: relative; margin: 1rem 0 .75rem;}
.ruler .bar {display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px;}
.ruler .bar i {height: 14px; display: block;}
.ruler .bar i.off {opacity: .32;}
.ruler .needle {position: absolute; top: -7px; width: 4px; height: 28px; margin-left: -2px; background: #17252A; outline: 2px solid #fff;}
.ruler .names {display: grid; grid-template-columns: repeat(4, 1fr); text-align: center; font-size: .88rem; margin-top: .45rem; color: #52646A;}
.ruler .names b {color: #17252A;}
.ruler .ticks {position: relative; height: 1.3rem; font-size: .8rem; color: #52646A; font-variant-numeric: tabular-nums;}
.ruler .ticks span {position: absolute; transform: translateX(-50%);}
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


def md(text):
    """Chữ do AI viết đưa vào st.markdown: chặn "$" vì hai lần "NT$" sẽ thành công thức toán."""
    return text.replace("$", r"\$")


def vi_names(text):
    """Đổi tên biến trong lời AI sang tên tiếng Việt: "delay_count=2" -> "Số kỳ trễ hạn: 2"."""
    text = re.sub(rf"\b({'|'.join(FEATURE_VI)})\b\s*[=:]\s*", lambda m: FEATURE_VI[m[1]] + ": ", text)
    return re.sub(rf"\b({'|'.join(FEATURE_VI)})\b", lambda m: FEATURE_VI[m[1]], text)


def signed_bars(values):
    """Thanh ngang: đỏ = làm tăng rủi ro, xanh = làm giảm rủi ro; xếp từ tăng nhiều nhất tới giảm nhiều nhất."""
    df = pd.DataFrame({"tên": values.index, "đóng góp": values.to_numpy()}).sort_values("đóng góp", ascending=False)
    return (alt.Chart(df).mark_bar(size=16)
            .encode(x=alt.X("đóng góp:Q", title=None, axis=alt.Axis(labels=False, ticks=False, grid=False, domain=False)),
                    y=alt.Y("tên:N", sort=df["tên"].tolist(), title=None,
                            axis=alt.Axis(labelLimit=290, labelOverlap=False, labelFontSize=13, ticks=False, domain=False)),
                    color=alt.when(alt.datum["đóng góp"] > 0).then(alt.value(UP)).otherwise(alt.value(DOWN)),
                    tooltip=["tên", alt.Tooltip("đóng góp:Q", format="+.3f", title="đóng góp (log-odds)")])
            .properties(height=30 * len(df)))


def ruler(pd_value, tier, cutoffs):
    """Thang PD: 4 hạng rộng bằng nhau (hạng 1-2 quá hẹp nếu chia đều theo PD), kim nằm đúng vị trí trong hạng của khách."""
    bounds, i = [0, *cutoffs, 1], list(TIER_COLOR).index(tier)
    pos = 25 * (i + (pd_value - bounds[i]) / (bounds[i + 1] - bounds[i]))
    bars = "".join(f'<i class="{"" if t == tier else "off"}" style="background:{c}"></i>' for t, c in TIER_COLOR.items())
    names = "".join(f"<b>{t}</b>" if t == tier else f"<span>{t}</span>" for t in TIER_COLOR)
    ticks = "".join(f'<span style="left:{25 * n}%">{c:.0%}</span>' for n, c in enumerate(cutoffs, 1))
    st.markdown(f'''<div class="ruler" role="img" aria-label="PD {pd_value:.1%}, hạng {tier}"><div class="needle" style="left:{pos:.1f}%"></div>
<div class="bar">{bars}</div><div class="ticks">{ticks}</div><div class="names">{names}</div></div>''', unsafe_allow_html=True)


def show_explanation(res):
    e = res["explanation"]
    with st.container(border=True):
        st.subheader("Giải thích của AI")
        if res["source"] == "template":
            st.caption("Gemini chưa trả lời được nên đây là bản giải thích theo mẫu.")
        left, right = st.columns([1.3, 1], gap="large")
        with left:
            st.markdown(md(vi_names(e["summary"])))
            for f in e["factors"]:
                arrow = ":red[▲ tăng rủi ro]" if f["direction"] == "tăng rủi ro" else ":green[▼ giảm rủi ro]"
                st.markdown(f"- **{f['group']}** {arrow}  \n{md(vi_names(f['evidence']))}")
        with right:
            st.markdown(f"**Đề xuất cho cán bộ**  \n{md(e['recommended_action'])}")
            st.markdown("**Lời nhắn gửi khách**")
            st.info(md(e["customer_message"]))
        st.caption("  \n".join(md(c) for c in e["caveats"]))
        for p in res["problems"]:
            st.warning(p)


st.set_page_config(page_title="Thẩm định rủi ro thẻ tín dụng", page_icon=":material/credit_score:", layout="wide")
S = load_src()
if not (S["BEST_MODEL_DIR"] / "model_metadata.json").exists():
    st.error("Chưa có models/best_model/. Hãy chạy notebooks 01 -> 12 trước.")
    st.stop()
META = S["load_metadata"](S["BEST_MODEL_DIR"])
CUTOFFS = META["risk_tiers"]["cutoffs"]
THRESHOLD = META["decision"]["threshold"]
FN, FP = META["decision"]["cost_ratio_fn_fp"]
st.markdown(CSS, unsafe_allow_html=True)
st.title("Thẩm định rủi ro thẻ tín dụng", anchor=False)
if not api_health():
    st.error(f"Không kết nối được API tại {API_URL}. Chấm điểm vẫn chạy; phần giải thích và trợ lý AI tạm không dùng được.")

tab_score, tab_overview, tab_ai = st.tabs(["Chấm điểm khách hàng", "Tổng quan mô hình", "Trợ lý AI"])

with tab_score:
    raw_test, pred_test = load_test_customers()
    pick = st.selectbox("Khách hàng", ["nhập tay", *pred_test.index[:500].tolist()], index=1, width=320,
                        format_func=lambda v: "Nhập hồ sơ mới" if v == "nhập tay" else f"Khách {v}")
    base = raw_test.loc[pick] if pick != "nhập tay" else pd.Series(
        {"LIMIT_BAL": 50000, "AGE": 30, "EDUCATION": 2, "MARRIAGE": 2, **{c: 0 for c in RAW_PAY},
         **{f"BILL_AMT{i}": 20000 for i in range(1, 7)}, **{f"PAY_AMT{i}": 2000 for i in range(1, 7)}})
    k = f"_{pick}"   # key theo khách: đổi khách thì form nạp lại giá trị
    verdict = st.container(key="verdict")   # kết luận đứng trên cùng nhưng cần dữ liệu nhập ở dưới
    form_col, reason_col = st.columns([1.15, 1], gap="large")

    with form_col:
        st.subheader("Hồ sơ và lịch sử trả nợ", anchor=False)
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
        history = pd.DataFrame({
            "Tháng": MONTHS,
            "Trạng thái trả nợ": [PAY_STATUS[int(base[c])] for c in RAW_PAY],
            "Dư nợ sao kê": [int(base[f"BILL_AMT{i}"]) for i in range(1, 7)],
            "Số tiền đã trả": [int(base[f"PAY_AMT{i}"]) for i in range(1, 7)]})
        edited = st.data_editor(history, key="hist" + k, hide_index=True, width="stretch", num_rows="fixed",
                                disabled=["Tháng"], column_config={
                                    "Tháng": st.column_config.TextColumn(width="small"),
                                    "Trạng thái trả nợ": st.column_config.SelectboxColumn(options=list(PAY_STATUS.values()), required=True),
                                    "Dư nợ sao kê": st.column_config.NumberColumn(min_value=-10_000_000, max_value=10_000_000,
                                                                                  step=1, format="localized", required=True),
                                    "Số tiền đã trả": st.column_config.NumberColumn(min_value=0, max_value=10_000_000,
                                                                                    step=1, format="localized", required=True)})
        edited = edited.fillna(history)   # ô bị xoá trắng: giữ giá trị cũ
        for i, row in enumerate(edited.itertuples(index=False), start=1):
            values[RAW_PAY[i - 1]] = PAY_CODE[row[1]]
            values[f"BILL_AMT{i}"], values[f"PAY_AMT{i}"] = int(row[2]), int(row[3])
        st.caption("Bấm vào ô trong bảng để sửa, điểm được tính lại ngay. Số tiền trả của một tháng là để trả sao kê tháng liền trước.")

    # Cùng đường đi với notebook: dữ liệu gốc -> clean -> build_features -> score / SHAP
    raw = pd.DataFrame([{"ID": 0 if pick == "nhập tay" else int(pick), **values}])
    features = S["build_features"](S["clean"](raw))
    result = S["score"](features, S["BEST_MODEL_DIR"]).iloc[0]
    shap = S["shap_contributions"](features, S["BEST_MODEL_DIR"])
    tier = str(S["assign_tier"]([result["pd"]], CUTOFFS)[0])
    action = S["TIER_ACTIONS"][tier]

    with verdict:
        m1, m2, m3 = st.columns([1, 1.1, 1.8], gap="medium", vertical_alignment="center")
        m1.metric("PD, xác suất vỡ nợ tháng tới", f"{result['pd']:.1%}")
        note = f"Từ chối khi PD từ {THRESHOLD:.0%} trở lên"
        if pick != "nhập tay":
            note = "Thực tế: khách đã vỡ nợ" if pred_test.loc[pick, "default"] == 1 else "Thực tế: khách không vỡ nợ"
            if not raw.drop(columns="ID").iloc[0].equals(raw_test.loc[pick, list(values)].astype("int64")):
                note += " (hồ sơ gốc, bạn đã sửa số liệu)"
        m2.markdown(f'<div class="call" style="color:{TIER_COLOR["4 - Rất cao"] if result["pd"] >= THRESHOLD else TIER_COLOR["1 - Thấp"]}">'
                    f'{result["decision"].capitalize()}</div><div class="muted">{note}</div>', unsafe_allow_html=True)
        m3.markdown(f"**Việc cần làm:** {action['hành động']}  \n**Theo dõi:** {action['theo dõi']}")
        ruler(result["pd"], tier, CUTOFFS)

    # Như service/scoring: học vấn, hôn nhân (nhóm "Khác") không bao giờ được nêu làm lý do
    shap = shap[[c for c in shap.columns if c in S["FEATURE_GROUP"]]]
    with reason_col:
        st.subheader("Vì sao có điểm này", anchor=False)
        st.markdown(f'<span style="color:{UP}">■</span> làm tăng rủi ro &emsp;<span style="color:{DOWN}">■</span> làm giảm rủi ro',
                    unsafe_allow_html=True)
        st.altair_chart(signed_bars(S["group_contributions"](shap).iloc[0]), width="stretch")
        st.markdown("**8 yếu tố ảnh hưởng nhiều nhất**")
        top = shap.iloc[0]
        top = top.reindex(top.abs().sort_values(ascending=False).index[:8])
        st.altair_chart(signed_bars(top.rename({f: f"{FEATURE_VI.get(f, f)}: {round(float(features.iloc[0][f]), 2):,g}" for f in top.index})),
                        width="stretch")
        st.caption("Mô hình có tính học vấn và hôn nhân vào PD, nhưng quy định không cho nêu chúng làm lý do. Tuổi không được dùng.")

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
    st.markdown(f"Mô hình đang dùng: **{META['model']}**, huấn luyện trên {META['training_data']['n_train']:,} khách. "
                f"Ngưỡng từ chối {THRESHOLD:.0%} dựa trên giả định bỏ sót một ca nợ xấu tốn gấp {FN / FP:g} lần từ chối nhầm.")
    t = META["test_metrics"]
    for col, key in zip(st.columns(5), ["AUC", "Gini", "KS", "PR-AUC", "Brier"]):
        col.metric(key, f"{t[key]:.3f}")
    # st.table: bảng tĩnh, chữ dài tự xuống dòng nên không cột nào bị che
    st.subheader("Hạng rủi ro và hành động", anchor=False)
    tiers = S["action_table"](pd.read_csv(reports / "risk_analysis.csv", index_col="tier"))
    st.table(pd.DataFrame({
        "Số khách": tiers["n"].map("{:,}".format), "Tỷ trọng": tiers["tỷ trọng khách"].map("{:.1%}".format),
        "PD trung bình": tiers["pd_mean"].map("{:.1%}".format), "Vỡ nợ thực tế": tiers["default_rate"].map("{:.1%}".format),
        "Phần ca vỡ nợ": tiers["% số ca default"].map("{:.1%}".format),
        "Việc cần làm": tiers["hành động"], "Theo dõi": tiers["theo dõi"]}).rename_axis("Hạng"))
    st.subheader("So sánh mô hình", anchor=False)
    st.table(pd.read_csv(reports / "model_comparison.csv", index_col="model")[["AUC", "AUC 95% CI", "Gini", "KS", "PR-AUC", "Brier"]]
             .rename_axis("Mô hình").rename(columns={"AUC 95% CI": "Khoảng tin cậy 95% của AUC"})
             .map(lambda v: f"{v:.3f}" if isinstance(v, float) else v))
    st.subheader("Công bằng giữa các nhóm", anchor=False)
    st.caption("Giới tính và tuổi không phải đầu vào của mô hình; bảng này kiểm tra kết quả có lệch giữa các nhóm hay không.")
    fair = pd.read_csv(reports / "fairness.csv")
    st.table(pd.DataFrame({
        "Nhóm": fair["nhóm"].replace({"female": "Nữ", "male": "Nam"}).where(fair["thuộc tính"] == "sex", "Tuổi " + fair["nhóm"]),
        "Số khách": fair["n"].map("{:,.0f}".format), "Vỡ nợ thực tế": fair["default rate thực tế"].map("{:.1%}".format),
        "PD trung bình": fair["PD dự đoán TB"].map("{:.1%}".format), "AUC": fair["AUC"].map("{:.3f}".format),
        "Tỷ lệ duyệt": fair["tỷ lệ duyệt"].map("{:.1%}".format), "Bắt đúng nợ xấu": fair["TPR (recall)"].map("{:.1%}".format),
        "Từ chối nhầm": fair["FPR"].map("{:.1%}".format)}).set_index("Nhóm"))
    st.subheader("Biểu đồ đánh giá", anchor=False)
    for pair in [(("roc_pr_test.png", "ROC và Precision-Recall"), ("risk_tiers_test.png", "Tỷ trọng và tỷ lệ vỡ nợ theo hạng")),
                 (("decile_test.png", "Tỷ lệ vỡ nợ theo 10 nhóm PD"), ("shap_top15.png", "15 yếu tố quan trọng nhất")),
                 (("cost_curve.png", "Chi phí theo ngưỡng từ chối"), ("calibration_oof.png", "PD dự đoán so với thực tế"))]:
        for col, (img, caption) in zip(st.columns(2, gap="large"), pair):
            col.markdown(f"**{caption}**")
            col.image(str(figures / img))

with tab_ai:
    agent_col, kb_col = st.columns([1.35, 1], gap="large")

    with agent_col:
        chat = st.session_state.setdefault("chat", [])   # luôn xen kẽ user/assistant, bắt đầu bằng user
        head = st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center")
        head.subheader("Agent phân tích", anchor=False)
        if chat and head.button("Xoá hội thoại", type="tertiary", icon=":material/delete:"):
            chat.clear()
            st.rerun()
        st.caption("Tự tra hồ sơ, chấm điểm, giải thích, đọc tài liệu và thống kê dữ liệu để trả lời.")
        clicked = [] if chat else [ex for ex in AGENT_EXAMPLES if st.button(ex, key=f"agent_ex_{ex}")]   # vẽ đủ mọi nút
        box = st.container(height=520, border=False, autoscroll=True) if chat else st.container()
        with box:
            for turn in chat:
                with st.chat_message(turn["role"]):
                    st.markdown(md(turn["content"]))
                    if turn.get("tool_calls"):
                        with st.expander(f"Công cụ đã gọi ({len(turn['tool_calls'])})"):
                            st.code("\n".join(f"{c['name']}({', '.join(f'{a}={v}' for a, v in c['input'].items())})"
                                              for c in turn["tool_calls"]), language="python", wrap_lines=True)
        message = st.chat_input("Hỏi về khách hàng, chính sách hoặc số liệu", max_chars=2000)
        message = message or (clicked[0] if clicked else None)
        if message and message.strip():
            with box:
                with st.chat_message("user"):
                    st.markdown(md(message))
            history = [{"role": t["role"], "content": t["content"][:8000]} for t in chat[-20:]]   # API giới hạn 20 lượt, 8000 ký tự
            with st.spinner("Agent đang làm việc..."):
                res = call_api("/agent/chat", {"message": message, "history": history}, timeout=180)
            if res:   # chỉ lưu khi thành công để lịch sử luôn xen kẽ
                chat += [{"role": "user", "content": message},
                         {"role": "assistant", "content": res["answer"], "tool_calls": res["tool_calls"]}]
                st.rerun()

    with kb_col:
        st.container(horizontal=True).subheader("Hỏi tài liệu", anchor=False)   # cùng khung với tiêu đề agent để thẳng hàng
        st.caption("Chỉ trả lời từ tài liệu nội bộ, có dẫn nguồn. Gõ không dấu cũng được.")
        with st.form("kb_form", border=False):
            question = st.text_input("Câu hỏi về chính sách, quy trình", max_chars=1000)
            asked = st.form_submit_button("Hỏi", type="primary")
        answers = st.session_state.setdefault("kb_history", [])
        clicked = [] if answers else [ex for ex in KB_EXAMPLES if st.button(ex, key=f"kb_ex_{ex}")]
        question = clicked[0] if clicked else question if asked else ""
        if question.strip():
            with st.spinner("Đang tra tài liệu..."):
                res = call_api("/kb/ask", {"question": question}, timeout=180)
            if res:
                answers.insert(0, {"q": question, "res": res})
                st.rerun()
        for item in answers[:5]:   # 5 câu gần nhất, mới nhất trên cùng
            with st.container(border=True):
                st.markdown(f"**{md(item['q'])}**")
                st.markdown(md(item["res"]["answer"]))
                if item["res"]["sources"]:
                    with st.expander(f"Nguồn ({len(item['res']['sources'])})"):
                        for src in item["res"]["sources"]:
                            st.markdown(f"**[{src['n']}] {src['title']}** `{src['source']}`")
                            st.caption(md(src["cited_text"]))
