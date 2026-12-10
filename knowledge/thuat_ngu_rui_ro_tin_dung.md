# Thuật ngữ rủi ro tín dụng

## PD, LGD, EAD, EL

- PD (Probability of Default): xác suất khách default. Mô hình của dự án xuất ra PD cho kỳ tháng 10/2005.
- LGD (Loss Given Default): tỷ lệ tổn thất trên dư nợ khi khách đã default. Dự án này không ước lượng LGD.
- EAD (Exposure at Default): dư nợ tại thời điểm default. Dự án này không ước lượng EAD.
- EL (Expected Loss): tổn thất kỳ vọng, EL = PD × LGD × EAD. Dự án chỉ có PD nên chưa tính được EL.

## Chỉ số đánh giá mô hình

- AUC: xác suất mô hình xếp một khách default cao hơn một khách không default. Mô hình đạt AUC 0,7793 trên tập test.
- Gini: Gini = 2 × AUC − 1. Mô hình đạt 0,5586.
- KS: khoảng cách lớn nhất giữa phân phối tích lũy PD của nhóm default và nhóm không default. Mô hình đạt 0,4303.
- Brier: sai số bình phương trung bình giữa PD và nhãn thực; càng thấp càng tốt, đo chất lượng xác suất. Mô hình đạt 0,1346.
- Calibration: PD dự đoán khớp với tỷ lệ default thực tế.
- PSI: chỉ số đo độ lệch phân phối giữa dữ liệu lúc huấn luyện và dữ liệu mới; cần theo dõi khi triển khai.

## Giải thích và quyết định

- SHAP: phương pháp chia PD của từng khách thành đóng góp của từng feature (đơn vị log-odds). Dự án gộp đóng góp theo nhóm: lịch sử trễ hạn, mức dùng hạn mức, hạn mức tín dụng, hành vi thanh toán.
- Ngưỡng quyết định: PD từ 0,14 trở lên thì từ chối hoặc can thiệp. Chọn với giả định chi phí FN : FP = 5 : 1.
- FN (false negative): bỏ sót khách sẽ default. FP (false positive): can thiệp nhầm khách tốt.
- Hạng rủi ro: 4 hạng (1 – Thấp, 2 – Theo dõi, 3 – Cao, 4 – Rất cao) chia theo ranh giới PD; xem tài liệu chính sách hạng rủi ro.
- FPR (false positive rate): tỷ lệ khách tốt bị can thiệp nhầm; dùng để so sánh fairness giữa các nhóm.
- Quy tắc 4/5: tỷ số tỷ lệ duyệt giữa nhóm và nhóm tham chiếu phải từ 0,8 trở lên.
