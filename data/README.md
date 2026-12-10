# Dữ liệu

## `raw/default_of_credit_card_clients.xls`

**Nguồn:** UCI Machine Learning Repository, *Default of Credit Card Clients* (id 350), giấy phép CC BY 4.0.
https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients

Yeh, I. C., & Lien, C. H. (2009). The comparisons of data mining techniques for the predictive accuracy of probability of default of credit card clients. *Expert Systems with Applications*, 36(2), 2473–2480.

30.000 khách hàng thẻ tín dụng tại Đài Loan, dữ liệu tháng 4–9/2005. Dòng 0 của file là header phụ (`X1..X23`, `Y`), header thật ở dòng 1 (`load_raw()` trong `src/data/load_data` đã xử lý).

| Cột gốc | Tên sau làm sạch | Ý nghĩa |
|---|---|---|
| `ID` | index `id` | Mã khách, không phải feature |
| `LIMIT_BAL` | `limit_bal` | Hạn mức tín dụng (NT$), một giá trị cho cả 6 kỳ |
| `SEX` | `sex` | 1 = nam, 2 = nữ. **Không dùng làm feature**, chỉ để kiểm tra fairness |
| `EDUCATION` | `education` | 1 = sau đại học, 2 = đại học, 3 = trung học, 4 = khác; 0/5/6 → `unknown` |
| `MARRIAGE` | `marriage` | 1 = kết hôn, 2 = độc thân, 3 = khác; 0 → `unknown` |
| `AGE` | `age` | Tuổi |
| `PAY_0`, `PAY_2`..`PAY_6` | `pay_1`..`pay_6` | Trạng thái trả nợ tháng 9 → tháng 4. -2 = không phát sinh chi tiêu, -1 = trả đủ, 0 = trả tối thiểu, 1..8 = trễ 1..8 tháng. **Không có `PAY_1` trong file gốc** |
| `BILL_AMT1`..`BILL_AMT6` | `bill_amt1`..`bill_amt6` | Dư nợ sao kê tháng 9 → tháng 4 (âm = số dư có) |
| `PAY_AMT1`..`PAY_AMT6` | `pay_amt1`..`pay_amt6` | Số tiền đã trả tháng 9 → tháng 4. Khoản trả tháng i dùng để trả sao kê tháng i+1 |
| `default payment next month` | `default` | Target: 1 = không thanh toán tối thiểu kỳ tháng 10/2005 (22,12%) |

Chi tiết kiểm tra schema: `notebooks/02_data_understanding.ipynb`; quy tắc làm sạch: `notebooks/03_data_cleaning.ipynb`.

## `processed/`

Mọi file ở đây được tạo lại bằng cách chạy các notebook theo thứ tự; không sửa tay.

| File | Tạo bởi | Nội dung |
|---|---|---|
| `credit_features.csv` | `05_feature_engineering` | Dữ liệu đã làm sạch + 34 feature mới + cột `split` (train/test, stratified 80/20, seed 42) |
| `feature_sets.csv` | `05_feature_engineering` | Feature ứng viên cho bộ `gbm` và `logreg` |
| `feature_selection.csv` | `06_statistical_analysis` | Bảng so sánh IV, MI, hệ số LR, RF permutation importance và quyết định cho từng feature |
| `final_feature_sets.csv` | `06_statistical_analysis` | Danh sách feature cuối: `gbm` (27) và `logreg` (12) |
| `oof_predictions.csv` | `07_baseline_model`, `08_model_training` | Dự đoán out-of-fold trên train của 4 mô hình + `pd_champion` |
| `oof_fold_auc.csv` | `07_baseline_model` | AUC từng fold của baseline và Logistic Regression |
| `test_predictions.csv` | `09_model_evaluation` | PD và quyết định của champion trên test, kèm PD thô của từng mô hình |
