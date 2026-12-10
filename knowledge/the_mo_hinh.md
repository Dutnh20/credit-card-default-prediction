# Thẻ mô hình (model card)

## Mục tiêu và dữ liệu

Mô hình XGBoost dự đoán xác suất default (PD) của khách hàng thẻ tín dụng tại Đài Loan, dữ liệu UCI Default of Credit Card Clients: 30.000 khách, tháng 4–9/2005. Nhãn default = 1 nghĩa là không thanh toán tối thiểu ở kỳ tháng 10/2005. Tập train có 24.000 khách với tỷ lệ default 22,12%; tập test có 6.000 khách và chỉ được dùng một lần.

## Feature

Mô hình dùng 27 feature, mỗi feature là phép tính trên từng dòng và chỉ dùng dữ liệu đến tháng 9/2005. Các nhóm chính:

- Lịch sử trễ hạn: pay_1 đến pay_6, avg_repayment_status, delay_count, max_repayment_status, consecutive_delay_count, recent_delay_flag, severe_delay_flag, repayment_instability.
- Hạn mức và mức dùng: limit_bal, bill_to_limit_ratio.
- Hành vi thanh toán: pay_amt1, pay_amt2, pay_amt3, avg_payment, max_payment, payment_trend, payment_to_bill_ratio, n_revolving, recent_payment_behavior, payment_consistency.
- Nhân khẩu: education, marriage.

Giới tính (sex) không phải feature, chỉ dùng để kiểm tra fairness. ID chỉ là index.

## Chỉ số trên tập test

- AUC 0,7793 (khoảng tin cậy 95% [0,765; 0,796]); Gini 0,5586; KS 0,4303.
- PR-AUC 0,5621; Brier 0,1346; log loss 0,429.
- Calibration tốt sẵn, không cần isotonic.
- So với mốc: Logistic Regression AUC 0,749; baseline chỉ dùng pay_1 AUC 0,701.
- 20% khách rủi ro nhất chứa khoảng một nửa số ca default.

## Tham số huấn luyện

max_depth 4, min_child_weight 10, subsample 0,7, colsample_bytree 0,6, reg_lambda 0,1, reg_alpha 1, gamma 1, n_estimators 223, learning_rate 0,03.

## Fairness

- Giới tính: tỷ số tỷ lệ duyệt 0,92, đạt quy tắc 4/5; chênh FPR nam trừ nữ là +0,034.
- Nhóm tuổi dưới 25: không đạt quy tắc 4/5 (tỷ số 0,62), cần xem xét trước khi triển khai. Bảng chi tiết ở reports/fairness.csv.

## Giới hạn

- Dữ liệu chỉ có một giai đoạn (4–9/2005, thời kỳ khủng hoảng thẻ ở Đài Loan); cần kiểm tra trên dữ liệu các kỳ sau và theo dõi PSI.
- Tỷ lệ chi phí FN : FP = 5 : 1 là giả định.
- Hành động theo hạng là đề xuất nghiệp vụ, chưa được kiểm chứng bằng thử nghiệm thực tế.
