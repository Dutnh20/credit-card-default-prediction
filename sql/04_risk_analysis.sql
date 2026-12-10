-- Phân tích rủi ro sau khi chấm điểm (tập test).
-- Bảng clients: dữ liệu khách + feature (credit_features.csv); bảng scores: id, pd, tier, decision.
-- Chạy từ notebooks/11_risk_segmentation.ipynb.

-- Hồ sơ từng hạng: số khách, PD, default thực tế, hạn mức và mức dùng hạn mức
SELECT s.tier,
       COUNT(*) AS n,
       ROUND(AVG(s.pd), 4) AS pd_tb,
       ROUND(AVG(c."default"), 4) AS default_rate,
       ROUND(AVG(c.limit_bal), 0) AS han_muc_tb,
       ROUND(AVG(c.utilization_ratio), 3) AS dung_han_muc_t9_tb,
       ROUND(AVG(c.delay_count), 2) AS so_thang_tre_tb
FROM scores s JOIN clients c ON c.id = s.id
GROUP BY s.tier
ORDER BY s.tier;

-- Dư nợ và tổn thất kỳ vọng theo hạng (EL ~ PD x dư nợ dương tháng 9; LGD giả định = 100%)
SELECT s.tier,
       ROUND(SUM(MAX(c.bill_amt1, 0)) / 1e6, 2) AS du_no_trieu_ntd,
       ROUND(1.0 * SUM(MAX(c.bill_amt1, 0)) / (SELECT SUM(MAX(bill_amt1, 0)) FROM clients), 4) AS ty_trong_du_no,
       ROUND(SUM(s.pd * MAX(c.bill_amt1, 0)) / 1e6, 2) AS el_trieu_ntd,
       ROUND(SUM(s.pd * MAX(c.bill_amt1, 0)) / (SELECT SUM(s2.pd * MAX(c2.bill_amt1, 0))
                                                FROM scores s2 JOIN clients c2 ON c2.id = s2.id), 4) AS ty_trong_el
FROM scores s JOIN clients c ON c.id = s.id
GROUP BY s.tier
ORDER BY s.tier;

-- Hạng rủi ro theo trạng thái trả nợ tháng 9 (pay_1)
SELECT CASE WHEN c.pay_1 >= 2 THEN 'trễ >= 2 tháng'
            WHEN c.pay_1 = 1 THEN 'trễ 1 tháng'
            ELSE 'không trễ (-2/-1/0)' END AS trang_thai_t9,
       SUM(s.tier = '1 - Thấp') AS hang_1,
       SUM(s.tier = '2 - Theo dõi') AS hang_2,
       SUM(s.tier = '3 - Cao') AS hang_3,
       SUM(s.tier = '4 - Rất cao') AS hang_4,
       ROUND(AVG(c."default"), 4) AS default_rate
FROM scores s JOIN clients c ON c.id = s.id
GROUP BY 1
ORDER BY default_rate;

-- Khách chưa từng trễ hạn nhưng bị xếp hạng 3-4: rủi ro đến từ hành vi thanh toán / hạn mức
SELECT s.tier, COUNT(*) AS n, ROUND(AVG(c."default"), 4) AS default_rate,
       ROUND(AVG(c.limit_bal), 0) AS han_muc_tb, ROUND(AVG(c.payment_consistency), 3) AS tra_deu_tb,
       ROUND(AVG(c.recent_payment_behavior), 3) AS ty_le_tra_t9_tb
FROM scores s JOIN clients c ON c.id = s.id
WHERE c.delay_count = 0 AND s.tier IN ('3 - Cao', '4 - Rất cao')
GROUP BY s.tier
ORDER BY s.tier;
