# Chính sách hạng rủi ro

Khách hàng được xếp vào 4 hạng rủi ro dựa trên xác suất default (PD) của mô hình XGBoost. Mỗi hạng có hành động khuyến nghị và nhịp theo dõi riêng. Đây là đề xuất nghiệp vụ, chưa được kiểm chứng bằng thử nghiệm thực tế.

## Ranh giới các hạng

Ranh giới hạng được chốt trên PD out-of-fold của tập train, không nhìn vào tập test.

- Hạng 1 – Thấp: PD < 0,0992 (phân vị 30% của PD out-of-fold). Đây là 30% khách an toàn nhất.
- Hạng 2 – Theo dõi: 0,0992 ≤ PD < 0,14. Dưới ngưỡng quyết định, vẫn được duyệt.
- Hạng 3 – Cao: 0,14 ≤ PD < 0,3377. Vượt ngưỡng quyết định: can thiệp.
- Hạng 4 – Rất cao: PD ≥ 0,3377 (phân vị 80%). Đây là 20% khách rủi ro nhất, ưu tiên can thiệp.

PD đúng bằng một ranh giới thì thuộc hạng trên.

## Ngưỡng quyết định và giả định chi phí

Quy tắc quyết định: PD ≥ 0,14 thì từ chối hoặc can thiệp. Ngưỡng này chọn với giả định chi phí bỏ sót khách default (FN) gấp 5 lần chi phí can thiệp nhầm khách tốt (FP), tức tỷ lệ FN : FP = 5 : 1. Tỷ lệ này là giả định, cần thay bằng tổn thất và lợi nhuận thực tế của ngân hàng. Trên tập test, ngưỡng 0,14 bắt 81% khách default và can thiệp 52% khách.

## Hạng 1 – Thấp: hành động và theo dõi

- Hành động: duy trì; có thể xem xét tăng hạn mức hoặc ưu đãi giữ chân.
- Theo dõi: định kỳ hằng quý.

## Hạng 2 – Theo dõi: hành động và theo dõi

- Hành động: duyệt bình thường; không tăng hạn mức tự động.
- Theo dõi: hằng tháng, cảnh báo nếu phát sinh trễ hạn.

## Hạng 3 – Cao: hành động và theo dõi

- Hành động: nhắc nợ sớm trước kỳ sao kê; tạm dừng tăng hạn mức.
- Theo dõi: hằng tháng, kèm điểm PD mới.

## Hạng 4 – Rất cao: hành động và theo dõi

- Hành động: liên hệ chủ động, đề xuất kế hoạch trả nợ; rà soát hoặc giảm hạn mức chưa dùng.
- Theo dõi: hằng tuần cho đến khi PD giảm.

## Kết quả theo hạng trên tập test

| Hạng | Số khách | Tỷ lệ default thực tế | % số ca default |
|---|---|---|---|
| 1 – Thấp | 1769 | 6,8% | 9,1% |
| 2 – Theo dõi | 1094 | 12,0% | 9,9% |
| 3 – Cao | 1937 | 20,5% | 30,0% |
| 4 – Rất cao | 1200 | 56,4% | 51,0% |
