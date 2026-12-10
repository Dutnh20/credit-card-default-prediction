# Từ điển dữ liệu

## Nguồn dữ liệu

UCI Machine Learning Repository, Default of Credit Card Clients (id 350), giấy phép CC BY 4.0. Tác giả: Yeh, I. C., và Lien, C. H. (2009), Expert Systems with Applications, 36(2), 2473–2480. Dữ liệu gồm 30.000 khách hàng thẻ tín dụng tại Đài Loan, tháng 4–9/2005.

## Các cột

- ID (index id): mã khách, không phải feature.
- LIMIT_BAL (limit_bal): hạn mức tín dụng (NT$), một giá trị cho cả 6 kỳ.
- SEX (sex): 1 = nam, 2 = nữ. Không dùng làm feature, chỉ để kiểm tra fairness.
- EDUCATION (education): 1 = sau đại học, 2 = đại học, 3 = trung học, 4 = khác; 0, 5, 6 chuyển thành unknown.
- MARRIAGE (marriage): 1 = kết hôn, 2 = độc thân, 3 = khác; 0 chuyển thành unknown.
- AGE (age): tuổi.
- BILL_AMT1 đến BILL_AMT6 (bill_amt1 đến bill_amt6): dư nợ sao kê tháng 9 lùi về tháng 4; số âm là số dư có.
- PAY_AMT1 đến PAY_AMT6 (pay_amt1 đến pay_amt6): số tiền đã trả tháng 9 lùi về tháng 4. Khoản trả tháng i dùng để trả sao kê tháng i+1.
- default payment next month (default): nhãn, 1 = không thanh toán tối thiểu kỳ tháng 10/2005 (22,12%).

## Trạng thái trả nợ PAY

PAY_0 và PAY_2 đến PAY_6 được đổi tên thành pay_1 đến pay_6, từ tháng 9 lùi về tháng 4. File gốc không có PAY_1. Ý nghĩa mã:

- -2: không phát sinh chi tiêu.
- -1: trả đủ.
- 0: trả tối thiểu.
- 1 đến 8: trễ từ 1 đến 8 tháng.

## Lưu ý về file

Dòng 0 của file gốc là header phụ (X1..X23, Y), header thật ở dòng 1. Dữ liệu đã xử lý (credit_features.csv và các file khác) được tạo lại bằng cách chạy các notebook theo thứ tự; không sửa tay. Train/test chia stratified 80/20, seed 42.
