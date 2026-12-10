-- Phân khúc khách hàng (bảng clients: dữ liệu đã làm sạch).
-- Chạy từ notebooks/04_eda.ipynb.

-- Theo nhóm hạn mức
SELECT CASE WHEN limit_bal <= 50000 THEN '1. <= 50k'
            WHEN limit_bal <= 100000 THEN '2. 50-100k'
            WHEN limit_bal <= 200000 THEN '3. 100-200k'
            WHEN limit_bal <= 500000 THEN '4. 200-500k'
            ELSE '5. > 500k' END AS nhom_han_muc,
       COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate, ROUND(AVG(bill_amt1), 0) AS du_no_tb_t9
FROM clients
GROUP BY 1
ORDER BY 1;

-- Theo nhóm tuổi
SELECT CASE WHEN age < 25 THEN '1. < 25'
            WHEN age < 35 THEN '2. 25-34'
            WHEN age < 45 THEN '3. 35-44'
            WHEN age < 60 THEN '4. 45-59'
            ELSE '5. 60+' END AS nhom_tuoi,
       COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate, ROUND(AVG(limit_bal), 0) AS han_muc_tb
FROM clients
GROUP BY 1
ORDER BY 1;

-- Theo học vấn x hôn nhân (chỉ nhóm >= 300 khách)
SELECT education, marriage, COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate
FROM clients
GROUP BY education, marriage
HAVING COUNT(*) >= 300
ORDER BY default_rate DESC;

-- Theo giới tính (chỉ để tham chiếu fairness; sex không phải feature của mô hình)
SELECT sex, COUNT(*) AS n, ROUND(AVG("default"), 4) AS default_rate, ROUND(AVG(limit_bal), 0) AS han_muc_tb
FROM clients
GROUP BY sex;

-- Phân khúc hành vi: trạng thái tháng 9 x mức dùng hạn mức tháng 9
SELECT CASE WHEN pay_1 >= 1 THEN 'đang trễ' ELSE 'không trễ' END AS trang_thai_t9,
       CASE WHEN 1.0 * bill_amt1 / limit_bal >= 0.8 THEN 'dùng >= 80% hạn mức' ELSE 'dùng < 80% hạn mức' END AS muc_dung,
       COUNT(*) AS n,
       ROUND(1.0 * COUNT(*) / (SELECT COUNT(*) FROM clients), 4) AS ty_trong,
       ROUND(AVG("default"), 4) AS default_rate
FROM clients
GROUP BY 1, 2
ORDER BY default_rate DESC;
