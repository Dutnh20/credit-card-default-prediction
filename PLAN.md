# Quy trình phân tích – Dự đoán default thẻ tín dụng

## 1. Bài toán

- **Mục tiêu:** ước lượng xác suất default (PD), tức khả năng khách không thanh toán tối thiểu vào tháng 10/2005, cho 30.000 khách hàng thẻ tín dụng tại Đài Loan (UCI *Default of Credit Card Clients*).
- **Target:** `default` (1 = default, tỷ lệ 22,1%).
- **Dữ liệu đầu vào:** hạn mức, nhân khẩu học, mã trạng thái trả nợ `PAY_0..PAY_6`, dư nợ sao kê `BILL_AMT1..6` và số tiền đã trả `PAY_AMT1..6` (từ tháng 4 đến tháng 9/2005).
- **Metric chính:**
  - Khả năng xếp hạng rủi ro: AUC / Gini và KS.
  - Hiệu quả vận hành: recall và precision tại ngưỡng được chọn theo chi phí FN/FP.
  - Độ tin cậy của xác suất: Brier score.

## 2. Luồng dữ liệu

```
data/default of credit card clients.xls
  └─ notebook/data_preparation.ipynb            làm sạch → df, X, y (trong bộ nhớ)
       ├─ notebook/exploratory_data_analysis_and_processing.ipynb   EDA + câu hỏi nghiệp vụ
       └─ notebook/feature_engineering.ipynb    kiểm tra dữ liệu, split, tạo & kiểm định feature
            └─ data/processed/credit_features.csv   (feature + cột split)
               data/processed/feature_sets.csv      (feature ứng viên)
                 └─ notebook/model.ipynb            thống kê, feature selection
                      └─ data/processed/feature_selection.csv
                         data/processed/final_feature_sets.csv   (gbm: 27, logreg: 12)
                           └─ notebook/model_evaluation.ipynb   modeling, evaluation, SHAP
                                └─ models/xgboost_pd.json        (mô hình champion)
                                   models/model_metadata.json    (feature, category, ngưỡng, metric)
```

Thứ tự chạy là **data_preparation → feature_engineering → model → model_evaluation**.
- EDA và feature_engineering tự gọi `data_preparation` qua `%run`.
- `model.ipynb` và `model_evaluation.ipynb` chỉ đọc file CSV trong `data/processed/`, không chạy lại các notebook trước.

## 3. Các giai đoạn

| # | Giai đoạn | Notebook | Input → Output | Việc chính | Trạng thái |
|---|---|---|---|---|---|
| 0 | Môi trường | – | `requirements.txt` → `.venv` | Pin pandas 3.0.6 (bản 3.1.2 bị Windows Application Control chặn DLL) | ✅ |
| 1 | Làm sạch | data_preparation | xls → `df`, `X`, `y` | Bỏ dòng header lặp, chuẩn hóa tên cột (`PAY_0` → `pay_1`), đưa ID làm index, chuyển kiểu dữ liệu, kiểm tra category, giá trị bất thường, outlier (IQR), xử lý mã đặc biệt | ✅ |
| 2 | EDA | exploratory_… | `df` → biểu đồ, câu trả lời | Demographics, hạn mức, lịch sử trả nợ, dư nợ/thanh toán, correlation; 10 câu hỏi nghiệp vụ | ✅ |
| 3 | Feature engineering | feature_engineering | `df` → `credit_features.csv`, `feature_sets.csv` | Kiểm tra dữ liệu thật (thứ tự thời gian, căn PAY_AMT_i ↔ BILL_AMT_{i+1}), split, 29 feature, kiểm định (trùng, Spearman, VIF, IV, leakage, fairness) | ✅ |
| 4 | Phân tích thống kê | model | CSV → bảng, biểu đồ | Thống kê mô tả, phân phối, Chi-square, Mann-Whitney, Welch t-test, correlation, hiệu chỉnh BH, CI 95%, bảng yếu tố rủi ro | ✅ |
| 5 | Feature selection | model | CSV → `final_feature_sets.csv` | Correlation, VIF, MI, hệ số LR (độ ổn định dấu qua 5 fold), RF permutation importance, tiêu chí nghiệp vụ | ✅ |
| 6 | Modeling | model_evaluation | `credit_features.csv`, `final_feature_sets.csv` → mô hình | Baseline (`pay_1`), Logistic Regression (bộ `logreg`), **XGBoost** và **LightGBM** (bộ `gbm`); tuning bằng CV trên train; calibration; chọn ngưỡng theo chi phí | ✅ |
| 7 | Evaluation & fairness | model_evaluation | mô hình → bảng, biểu đồ | Đánh giá test **1 lần** (CI bootstrap), quyết định tại ngưỡng, decile, fairness theo SEX và nhóm tuổi | ✅ |
| 8 | Giải thích & báo cáo | model_evaluation | mô hình → kết luận | SHAP toàn cục và cục bộ, permutation importance, khuyến nghị nghiệp vụ | ✅ |
| 9 | Lưu mô hình | model_evaluation | mô hình → `models/` | File mô hình + metadata; hàm `score()` mẫu; kiểm tra tải lại khớp 100% | ✅ |

## 4. Quy tắc bắt buộc

1. **ID** chỉ là index, không bao giờ là feature.
2. **SEX** không dùng làm predictor. Chỉ giữ lại để đánh giá fairness.
3. **PAY_\*** là mã trạng thái, không phải số ngày trễ:
   - -2 = không phát sinh giao dịch, -1 = trả đủ, 0 = revolving (trả tối thiểu); ba mã này không có thứ tự.
   - 1..8 = số tháng trễ.
4. **Biến xu hướng** chỉ được tạo sau khi đã kiểm chứng thứ tự thời gian (index 1 = tháng 9 là tháng gần nhất, index 6 = tháng 4).
5. **Chống leakage:**
   - Không dùng target hay dữ liệu tương lai để tạo feature.
   - Mọi bước học tham số (scaler, imputer, feature selection, SMOTE nếu dùng) chỉ fit trên train hoặc bên trong pipeline theo từng fold.
   - Tập test chỉ dùng **một lần** ở bước đánh giá cuối.
6. **Chọn feature** không dựa vào một tiêu chí duy nhất (chỉ p-value hoặc chỉ một loại importance).
7. **Không tạo feature chỉ để tăng số lượng.** Feature trùng hoặc chỉ khác hệ số nhân thì bỏ.

## 5. Quyết định đã ghi nhận

| Vấn đề | Quyết định | Lý do |
|---|---|---|
| EDUCATION 0/5/6, MARRIAGE 0 | Gộp thành `unknown`, không xóa dòng | Các mã này không có trong định nghĩa UCI nhưng chiếm số lượng đáng kể; xóa đi sẽ làm lệch mẫu |
| EDA chạy trên toàn bộ 30.000 khách (gồm cả test) | Giữ nguyên | EDA chỉ mô tả, không fit tham số. Các ngưỡng feature lấy từ EDA (utilization ≥ 0,8, severe delay ≥ 3) đã được kiểm lại trên train ở feature_engineering |
| 35 dòng trùng (khi bỏ ID) | Giữ | Phần lớn là khách không hoạt động (bill = pay = 0). 21 nhóm trùng có nhãn khác nhau, tức là các khách hàng khác nhau thật. 15 nhóm nằm ở cả train lẫn test, ảnh hưởng dưới 0,1% |
| `X` trong data_preparation còn cột `sex` | Không dùng `X` để train | Bước modeling lấy danh sách cột từ `final_feature_sets.csv`, file này đã loại `sex` |
| Split train/test | Stratified 80/20, seed 42, tạo một lần ở feature_engineering và lưu vào cột `split` | Các notebook sau dùng đúng split này; tỷ lệ default ở train và test đều là 22,12% |
| `final_feature_sets.csv` tách riêng khỏi `feature_sets.csv` | Không ghi đè | Chạy lại feature_engineering sẽ không xóa kết quả selection |
| Mô hình nằm ở notebook riêng `model_evaluation.ipynb` | Tách khỏi `model.ipynb` | `model.ipynb` chỉ còn thống kê và feature selection; phần modeling đọc kết quả của nó từ `final_feature_sets.csv` |
| Mất cân bằng lớp (22% default) | Không dùng class weight hay SMOTE | Giữ xác suất đúng thang PD; xử lý bằng cách chọn ngưỡng |
| Tỷ lệ chi phí FN : FP | Giả định 5 : 1, kèm bảng độ nhạy cho 2, 3, 5, 10 | Dataset không có số liệu thu hồi nợ hay lợi nhuận; **cần thay bằng số thật của ngân hàng** |

## 6. Kết quả kiểm tra luồng (07/12/2026)

| Kiểm tra | Kết quả |
|---|---|
| 4 notebook chạy hết | ✅ Không có lỗi |
| Thứ tự phụ thuộc giữa các notebook | ✅ Đúng như sơ đồ ở mục 2 |
| Feature có dùng target hoặc dữ liệu tương lai không | ✅ Không. Mọi feature tính theo từng dòng, không học tham số |
| Thống kê và feature selection có đụng vào test không | ✅ Không. Tất cả dùng `tr = fe.loc[is_train]`, scaler nằm trong pipeline theo fold, RF dùng tập holdout tách từ train |
| ID / SEX bị loại khỏi bộ feature | ✅ |
| EDA trên toàn bộ dữ liệu, dòng trùng, `X` còn `sex` | ⚠️ Đã chấp nhận, lý do ở mục 5 |
| `model_evaluation.ipynb`: test có bị dùng trước khi chốt quyết định không (kiểm tra mã, 08/12/2026) | ✅ Không. Trước mục 7, test chỉ được dùng để dựng ma trận đầu vào. Mọi lệnh `.fit` (mô hình, scaler, encoder, isotonic) chỉ dùng train hoặc fold của train. `sex` chỉ xuất hiện trong phần fairness, và có `assert` chặn `sex` khỏi danh sách feature |
| `model_evaluation.ipynb` chạy hết, không lỗi (10/12/2026) | ✅ 550 giây. Đã tạo `models/xgboost_pd.json` và `models/model_metadata.json`; `assert` tải lại khớp 100% trên 6.000 khách test. Số liệu trong phần nhận xét khớp với output |

**Kết luận:** luồng đúng thứ tự và không có leakage. Giai đoạn 0–9 đã hoàn tất. Champion là XGBoost: AUC test 0,779 (CI [0,765; 0,796]), ngưỡng 0,14, không dùng calibration.

## 7. Giai đoạn 6–8: `notebook/model_evaluation.ipynb`

Số mục trong notebook khớp với số giai đoạn ở bảng mục 3.

**Nguyên tắc chung:**
- Mọi quyết định (chọn champion, có calibration hay không, ngưỡng) được chốt trên **dự đoán out-of-fold (OOF) của train**.
- Tập test chỉ được mở ở mục 7 của notebook, sau khi mọi quyết định đã chốt.
- Số liệu test không được dùng để quay lại đổi lựa chọn.

### 6. Modeling
1. **Bốn mô hình:**

   | Mô hình | Feature | Tiền xử lý (trong pipeline, fit lại theo từng fold) |
   |---|---|---|
   | Baseline: LR chỉ dùng `pay_1` | 1 | One-hot `pay_1`, vì mã -2/-1/0 không có thứ tự |
   | Logistic Regression | bộ `logreg` (12) | Biến tiền: `sign(x)·log(1+|x|)` rồi `StandardScaler`; biến số khác: `StandardScaler`; `education`/`marriage`: one-hot |
   | XGBoost (`xgboost==3.4.1`) | bộ `gbm` (27) | `education`/`marriage` ở kiểu `category`, kèm `enable_categorical=True` |
   | LightGBM (`lightgbm==4.7.0`) | bộ `gbm` (27) | `category`, LightGBM tự xử lý |

   Danh mục `category` lấy cố định từ train, để train và test được mã hóa giống nhau. Lưu ý với pandas 3: cột chữ đọc từ CSV có dtype `str`.
2. **CV:** mọi mô hình dùng chung 5 fold `StratifiedKFold` (seed 42) trên train.
3. **Tuning XGBoost và LightGBM:**
   - Learning rate cố định 0,03.
   - Số cây do early stopping quyết định (tối đa 3.000, dừng sau 100 vòng không cải thiện), dựa trên AUC trung bình của `xgb.cv` / `lgb.cv`.
   - Random search 20 bộ tham số, trên độ sâu/số lá, cỡ lá tối thiểu, `subsample`, `colsample_bytree` và regularization.
4. **OOF và chọn champion:** lấy dự đoán OOF của cả 4 mô hình để so AUC, Gini, KS, PR-AUC, Brier, log loss. Champion là mô hình có AUC OOF cao nhất.
5. **Calibration:** chỉ thêm isotonic calibration cho champion khi ECE > 0,02 **và** isotonic làm giảm Brier. Brier của isotonic được đo bằng cross-validation trên OOF.
6. **Chọn ngưỡng:** chọn ngưỡng cho chi phí trung bình thấp nhất trên PD OOF, với giả định FN : FP = 5 : 1. Kèm bảng độ nhạy cho các tỷ lệ 2, 3, 5, 10 và biểu đồ chi phí theo ngưỡng.

### 7. Evaluation (test, một lần)
1. Fit lại 4 mô hình trên toàn bộ train rồi dự đoán test.
2. **Bảng metric:**
   - AUC kèm CI 95% bootstrap, Gini, KS, PR-AUC, Brier, log loss.
   - Chênh lệch giữa AUC OOF và AUC test, để kiểm tra overfit.
   - ΔAUC giữa champion và từng mô hình khác, có CI bằng **bootstrap ghép cặp** (cùng một mẫu lại cho mọi mô hình).
   - Đường ROC và Precision-Recall.
3. **Tại ngưỡng đã chọn:**
   - Tỷ lệ từ chối, recall, precision, FPR, chi phí so với "duyệt tất cả"; so sánh OOF (kỳ vọng) với test.
   - Confusion matrix.
4. **Decile rủi ro:** default rate, PD trung bình, % default bắt được tích lũy và lift theo 10 nhóm. Bảng này kiểm tra cả xếp hạng lẫn calibration trên test.
5. **Fairness theo SEX** (không phải feature), tại ngưỡng đã chọn:
   - Quy tắc 4/5 cho tỷ lệ duyệt.
   - Chênh TPR, chênh FPR và chênh lệch calibration giữa hai giới, mỗi chỉ số có CI bootstrap.
   - Bảng tương tự theo nhóm tuổi, chỉ để theo dõi.

### 8. Giải thích
- **SHAP (TreeSHAP)** lấy trực tiếp từ thư viện: XGBoost dùng `pred_contribs`, LightGBM dùng `pred_contrib`. Không cần cài `shap`.
  - Notebook có `assert` kiểm tra tổng SHAP bằng đúng log-odds mà mô hình dự đoán.
  - SHAP được tính trên mô hình **trước calibration**.
- **Toàn cục:** mean |SHAP| (top 15), so cùng permutation importance trên test. Chiều tác động của mỗi feature đo bằng Spearman giữa giá trị feature và SHAP. Dependence plot cho 2 feature quan trọng nhất.
- **Cục bộ:** top 6 đóng góp cho 3 khách: PD cao nhất, sát ngưỡng, PD thấp nhất. Đây là cơ sở để nêu lý do từ chối cho khách.

### 9. Lưu mô hình để triển khai
- **Mô hình:** lưu ở định dạng gốc của thư viện (`models/xgboost_pd.json`, hoặc `lightgbm_pd.txt` nếu champion là LightGBM). Đây là mô hình fit trên train và đã được đánh giá ở mục 7, không fit lại trên toàn bộ dữ liệu.
- **`models/model_metadata.json`:**
  - Thứ tự feature và danh mục category của `education` / `marriage`.
  - Calibration, nếu có.
  - Ngưỡng và tỷ lệ chi phí giả định.
  - Metric trên test.
  - SHA-256 của `credit_features.csv`, phiên bản thư viện, lưu ý fairness.
- **Hàm `score(frame)`** trong notebook là mẫu code chấm điểm. Hàm chỉ đọc hai file trên, và báo lỗi nếu thiếu feature. Notebook có `assert` kiểm tra rằng PD và quyết định tải lại từ file khớp hoàn toàn với mục 7.

### Chưa làm
- Đóng gói `data_preparation` + `feature_engineering` thành module dùng chung. Hiện pipeline tạo feature chỉ nằm trong notebook, nên khi chấm điểm khách mới cần tính feature giống hệt lúc train.
- Theo dõi độ ổn định của mô hình theo thời gian (PSI), vì dataset chỉ có một kỳ dữ liệu.

## 8. Cách chạy

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Sau đó mở trong VS Code hoặc Jupyter và chạy theo thứ tự:
1. `notebook/feature_engineering.ipynb` (tự chạy `data_preparation`)
2. `notebook/model.ipynb`
3. `notebook/model_evaluation.ipynb` (tuning mất vài phút)

`notebook/exploratory_data_analysis_and_processing.ipynb` chạy độc lập, không ảnh hưởng đến các file trong `data/processed/`.
