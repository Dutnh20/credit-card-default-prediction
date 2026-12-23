# Credit Card Default Prediction

Dự đoán **xác suất default (PD)** kỳ tháng 10/2005 cho 30.000 khách hàng thẻ tín dụng tại Đài Loan (UCI *Default of Credit Card Clients*), phân khách thành hạng rủi ro, giải thích lý do bằng SHAP và đề xuất hành động cho từng hạng.

## Kết quả chính (tập test, 6.000 khách, chỉ dùng một lần)

| | |
|---|---|
| Mô hình | XGBoost, 27 feature (`models/best_model/`) |
| Xếp hạng rủi ro | AUC 0,779 (CI 95% [0,765; 0,796]), Gini 0,56, KS 0,43 |
| So với mốc | Logistic Regression AUC 0,749; baseline chỉ dùng `pay_1` AUC 0,701 |
| Xác suất | Brier 0,135, calibration tốt sẵn (không cần isotonic) |
| Quyết định | Can thiệp khi PD ≥ 0,14 (giả định chi phí FN : FP = 5 : 1): bắt 81% khách default, can thiệp 52% khách |
| Hạng rủi ro | 20% khách rủi ro nhất chứa khoảng một nửa số ca default |
| Fairness | Giới tính đạt quy tắc 4/5; nhóm tuổi < 25 **không đạt** (tỷ số 0,62), cần xem xét trước khi triển khai |

Tóm tắt cho người không chạy notebook: [`reports/final_report.pdf`](reports/final_report.pdf).

## Cấu trúc

```
├── data/
│   ├── raw/default_of_credit_card_clients.xls
│   ├── processed/                     # tạo bởi notebooks (xem data/README.md)
│   └── README.md
├── notebooks/
│   ├── 01_business_understanding.ipynb
│   ├── 02_data_understanding.ipynb    # schema thật, thứ tự thời gian, ý nghĩa mã PAY
│   ├── 03_data_cleaning.ipynb
│   ├── 04_eda.ipynb
│   ├── 05_feature_engineering.ipynb   # 34 feature mới + kiểm định, split train/test
│   ├── 06_statistical_analysis.ipynb  # kiểm định thống kê + feature selection
│   ├── 07_baseline_model.ipynb        # baseline pay_1, Logistic Regression
│   ├── 08_model_training.ipynb        # tuning XGBoost/LightGBM, calibration, ngưỡng (≈ 9 phút)
│   ├── 09_model_evaluation.ipynb      # test một lần, fairness, lưu best_model
│   ├── 10_shap_analysis.ipynb
│   ├── 11_risk_segmentation.ipynb
│   └── 12_business_recommendations.ipynb   # hành động + final_report.pdf
├── sql/                               # chạy trên SQLite trong bộ nhớ từ notebook 02, 04, 11
├── src/                               # module dùng chung, dạng notebook (.ipynb)
│   ├── data/{load_data, preprocessing}
│   ├── features/feature_engineering
│   ├── models/{train, evaluate, predict}
│   └── risk/{segmentation, recommendations}
├── models/
│   ├── candidates/                    # 4 mô hình fit trên train + decisions.json (từ 08)
│   └── best_model/                    # xgboost_pd.json + model_metadata.json (từ 09)
├── reports/
│   ├── figures/
│   ├── model_comparison.csv
│   ├── risk_analysis.csv
│   ├── fairness.csv
│   └── final_report.pdf
├── dashboard/app.py                   # Streamlit
├── tests/{test_preprocessing, test_features}.ipynb
├── PLAN.md                            # quy trình, quy tắc, quyết định đã ghi nhận
└── requirements.txt
```

**`src/` và `tests/` là notebook.** Mỗi notebook trong `src/` chỉ chứa định nghĩa (hằng số, hàm), không chạy phân tích. Notebook phân tích nạp chúng bằng `%run`, ví dụ `%run ../src/features/feature_engineering.ipynb`. Dashboard nạp cùng các notebook này bằng cách chạy các ô code của chúng, nên notebook và dashboard dùng chung một đoạn code làm sạch, tạo feature và chấm điểm.

## Cách chạy

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

1. **Test:** chạy `tests/test_preprocessing.ipynb` và `tests/test_features.ipynb`. Ô cuối in `OK - ...` nếu đạt. `test_features` còn kiểm tra rằng `build_features()` tái tạo đúng `data/processed/credit_features.csv`.
2. **Notebooks:** chạy `notebooks/01` → `12` theo thứ tự. Mỗi notebook đọc file do notebook trước tạo ra (bảng trong `data/README.md`), không chạy lại notebook khác.
3. **Dashboard** (sau khi đã chạy đến `12`):
   ```powershell
   streamlit run dashboard/app.py
   ```
   - *Chấm điểm khách hàng:* nhập hồ sơ 6 tháng (hoặc chọn sẵn một khách trong tập test), xem PD, quyết định, hạng rủi ro, hành động khuyến nghị và lý do rủi ro theo nhóm.
   - *Tổng quan mô hình:* bảng so sánh mô hình, hạng rủi ro, fairness và các hình chính.

## Hệ thống AI

Dịch vụ chấm điểm, giải thích bằng LLM, hỏi đáp tài liệu (RAG) và agent, chạy trên mô hình PD ở trên.

```
Streamlit :8501 ──HTTP──> FastAPI :8000 ──> Postgres + pgvector :5433
 (tab Trợ lý AI)            │   ├─ chấm điểm + SHAP (src/service)
                            │   ├─ giải thích (src/llm)        ──> Gemini API
                            │   ├─ hỏi tài liệu (src/rag)      ──> Gemini API + embedding
                            │   └─ agent (src/agent): get_client, score_client, explain_prediction,
                            │        search_knowledge, run_sql (role chỉ đọc)  ──> Gemini API
                            └─ ghi bảng clients, predictions, kb_chunks
```

**Chạy bằng Docker** (cổng: db 5433 vì Postgres trên máy đã dùng 5432, api 8000, dashboard 8501):

```powershell
copy .env.example .env      # bắt buộc với bản clone mới; .env không được commit
docker compose up -d --build
```

`db`, `api` và `dashboard` tự chạy lại mỗi khi Docker khởi động. Muốn có ngay sau khi mở máy, bật *Start Docker Desktop when you sign in* trong Settings của Docker Desktop. Muốn tắt hẳn (ví dụ để nhường cổng 5433 cho dự án khác): `docker compose stop`; chạy lại bằng `docker compose up -d`.

Lấy key miễn phí: vào Google AI Studio (https://aistudio.google.com), bấm **Get API key**, rồi điền vào `.env` dòng `GEMINI_API_KEY=`. Đổi model bằng `GEMINI_MODEL` (mặc định `gemini-3.5-flash-lite`; bản flash-lite chạy ổn trên gói free, các bản flash thường hay báo 503 khi đông người dùng).

**Chạy trên máy:**

```powershell
docker compose up -d db
python api/seed.py
uvicorn api.main:app --port 8000
streamlit run dashboard/app.py
```

Không có `GEMINI_API_KEY` (hoặc `LLM_DISABLED=1`): giải thích rơi về mẫu có sẵn (`source = template`), hỏi tài liệu trả trích đoạn không qua LLM, agent trả 503.

| Endpoint | Chức năng |
|---|---|
| `GET /health` | Trạng thái và phiên bản mô hình |
| `GET /clients/{id}` | Hồ sơ khách (không có giới tính, nhãn default) |
| `POST /score` | Chấm điểm một hồ sơ 22 trường, lưu vào `predictions` |
| `POST /clients/{id}/score` | Chấm điểm khách đã có trong DB |
| `GET /predictions/{id}` | Đọc một kết quả chấm điểm |
| `POST /predictions/{id}/explain` | Giải thích bằng LLM (`llm` / `template` / `cached`) |
| `POST /kb/ask` | Hỏi tài liệu chính sách, có trích dẫn nguồn |
| `POST /agent/chat` | Agent dùng công cụ; nhận `message` và `history` |

**Kịch bản demo 3 bước** (dashboard http://localhost:8501):
1. Tab *Chấm điểm khách hàng*, chọn khách 2, bấm **Giải thích bằng AI**.
2. Tab *Trợ lý AI*, phần *Hỏi tài liệu*: "Chính sách cho khách hạng 3 là gì?".
3. Cùng tab, phần *Agent*: "Khách 2 rủi ro thế nào, cần làm gì, theo tài liệu nào?". Mở expander để xem các công cụ agent đã gọi (cần Gemini API).

**Dữ liệu gửi sang Gemini API:** feature đã tính, PD, hạng và đóng góp SHAP theo nhóm; không có tên và không có giới tính. Agent không đọc cột `sex` (role chỉ đọc không có quyền). Điều khoản dữ liệu của gói không trả phí có thể khác gói trả phí (ví dụ dữ liệu có thể được dùng để cải thiện sản phẩm); đọc điều khoản của Google trước khi dùng với dữ liệu thật.

**Chi phí và giới hạn:**
- Gói free của Gemini giới hạn số lần gọi mỗi phút và mỗi ngày theo từng project. Mỗi lượt agent gọi Gemini tối đa 8 lần, cộng 1 lần cho mỗi lần agent dùng `explain_prediction`, nên dễ gặp lỗi 429; khi đó API trả 503 "thử lại sau" sau khi SDK đã tự thử lại tối đa 3 lần (có giãn cách) với lỗi 429/5xx. Mỗi request Gemini có timeout 120 giây.
- Gõ tiếng Việt không dấu được: `/kb/ask` nhờ Gemini thêm dấu trước khi tìm tài liệu (thêm 1 lần gọi, vì embedding chỉ khớp tốt với câu có dấu); agent tự viết câu tìm có dấu. Không có key thì câu không dấu thường không tìm thấy tài liệu.
- Agent dừng sau số bước tối đa cố định; lịch sử tối đa 20 lượt, mỗi lượt tối đa 8000 ký tự, câu hỏi tối đa 2000 ký tự.
- Lỗi Gemini API (kể cả 429 do vượt giới hạn) trả 503; dashboard hiện cảnh báo, hai tab cũ vẫn chạy khi API tắt.
- Chưa có xác thực; chỉ dùng cục bộ.
- Bản dùng Claude API vẫn còn ở tag git `claude-version` (`git checkout claude-version`).

## Nguyên tắc

- `ID` chỉ là index; `SEX` không dùng làm feature (chỉ để kiểm tra fairness).
- Mọi feature là phép tính trên từng dòng, chỉ dùng dữ liệu đến tháng 9/2005.
- Mọi bước học tham số chỉ fit trên train (trong pipeline theo từng fold). Champion, calibration, ngưỡng quyết định và ranh giới hạng đều **chốt trên dự đoán out-of-fold của train** ở `08`, trước khi `09` mở tập test.

Chi tiết quy trình và các quyết định: [`PLAN.md`](PLAN.md).

## Giới hạn

- Dữ liệu chỉ có một giai đoạn (4–9/2005, thời kỳ khủng hoảng thẻ ở Đài Loan); cần kiểm tra trên dữ liệu các kỳ sau và theo dõi PSI.
- Tỷ lệ chi phí FN : FP = 5 : 1 là giả định; cần thay bằng tổn thất và lợi nhuận thực tế của ngân hàng.
- Hành động theo hạng (`src/risk/recommendations`) là đề xuất nghiệp vụ, chưa được kiểm chứng bằng thử nghiệm thực tế.
