-- Khám phá dữ liệu gốc (bảng raw_clients: tên cột như file Excel, chưa làm sạch).
-- Chạy từ notebooks/02_data_understanding.ipynb.

-- Tổng quan: số dòng, số ID khác nhau, tỷ lệ default
SELECT COUNT(*) AS n_rows,
       COUNT(DISTINCT ID) AS n_ids,
       ROUND(AVG("default payment next month"), 4) AS default_rate
FROM raw_clients;

-- EDUCATION: mã 0 không có trong định nghĩa UCI; 5, 6 là unknown
SELECT EDUCATION, COUNT(*) AS n, ROUND(AVG("default payment next month"), 4) AS default_rate
FROM raw_clients
GROUP BY EDUCATION
ORDER BY EDUCATION;

-- MARRIAGE: mã 0 không có trong định nghĩa UCI
SELECT MARRIAGE, COUNT(*) AS n, ROUND(AVG("default payment next month"), 4) AS default_rate
FROM raw_clients
GROUP BY MARRIAGE
ORDER BY MARRIAGE;

-- PAY_0 (trạng thái tháng 9/2005): -2 và 0 không có trong mô tả UCI nhưng chiếm phần lớn
SELECT PAY_0, COUNT(*) AS n, ROUND(AVG("default payment next month"), 4) AS default_rate
FROM raw_clients
GROUP BY PAY_0
ORDER BY PAY_0;

-- Giá trị đặc biệt ở kỳ gần nhất (tháng 9)
SELECT SUM(BILL_AMT1 < 0) AS du_no_am,
       SUM(BILL_AMT1 = 0) AS du_no_bang_0,
       SUM(PAY_AMT1 = 0) AS tra_bang_0,
       SUM(BILL_AMT1 > LIMIT_BAL) AS du_no_vuot_han_muc
FROM raw_clients;

-- Khách không hoạt động: dư nợ và thanh toán đều bằng 0 cả 6 kỳ
SELECT COUNT(*) AS n_khong_hoat_dong,
       ROUND(AVG("default payment next month"), 4) AS default_rate
FROM raw_clients
WHERE BILL_AMT1 = 0 AND BILL_AMT2 = 0 AND BILL_AMT3 = 0 AND BILL_AMT4 = 0 AND BILL_AMT5 = 0 AND BILL_AMT6 = 0
  AND PAY_AMT1 = 0 AND PAY_AMT2 = 0 AND PAY_AMT3 = 0 AND PAY_AMT4 = 0 AND PAY_AMT5 = 0 AND PAY_AMT6 = 0;
