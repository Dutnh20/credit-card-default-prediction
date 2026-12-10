-- Phân tích default (bảng clients: dữ liệu đã làm sạch, tên cột snake_case, pay_1 = PAY_0 gốc = tháng 9/2005).
-- Chạy từ notebooks/04_eda.ipynb.

-- Tỷ lệ default chung
SELECT COUNT(*) AS n, SUM("default") AS n_default, ROUND(AVG("default"), 4) AS default_rate
FROM clients;

-- Default rate theo trạng thái trả nợ tháng gần nhất (pay_1; mã >= 3 gộp lại vì ít khách)
SELECT CASE WHEN pay_1 >= 3 THEN '3+' ELSE CAST(pay_1 AS TEXT) END AS pay_1,
       COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate
FROM clients
GROUP BY 1
ORDER BY MIN(pay_1);

-- Default rate theo số tháng trễ hạn trong 6 tháng (mã >= 1 là trễ)
SELECT (pay_1 >= 1) + (pay_2 >= 1) + (pay_3 >= 1) + (pay_4 >= 1) + (pay_5 >= 1) + (pay_6 >= 1) AS so_thang_tre,
       COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate
FROM clients
GROUP BY 1
ORDER BY 1;

-- Default rate theo mức dùng hạn mức tháng 9 (bill_amt1 / limit_bal)
SELECT CASE WHEN bill_amt1 <= 0 THEN '1. <= 0'
            WHEN 1.0 * bill_amt1 / limit_bal < 0.3 THEN '2. 0-30%'
            WHEN 1.0 * bill_amt1 / limit_bal < 0.8 THEN '3. 30-80%'
            WHEN 1.0 * bill_amt1 / limit_bal <= 1.0 THEN '4. 80-100%'
            ELSE '5. > 100%' END AS muc_dung_han_muc,
       COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate
FROM clients
GROUP BY 1
ORDER BY 1;

-- Default rate theo tỷ lệ trả sao kê kỳ trước trong tháng 9 (pay_amt1 / bill_amt2; khoản trả tháng i trả sao kê tháng i+1)
SELECT CASE WHEN bill_amt2 <= 0 THEN '1. không có dư nợ'
            WHEN pay_amt1 = 0 THEN '2. không trả'
            WHEN 1.0 * pay_amt1 / bill_amt2 < 0.1 THEN '3. < 10%'
            WHEN 1.0 * pay_amt1 / bill_amt2 < 1.0 THEN '4. 10-100%'
            ELSE '5. trả đủ' END AS ty_le_tra,
       COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate
FROM clients
GROUP BY 1
ORDER BY 1;
