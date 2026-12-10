# Kho tri thức

Các file `.md` trong thư mục này (trừ file `README.md` này) được cắt thành đoạn, tạo embedding và nạp vào bảng `kb_chunks` để trợ lý hỏi đáp tìm kiếm.

## Thêm tài liệu

1. Tạo file `.md` mới trong `knowledge/`. Dòng `# ` đầu tiên là tiêu đề; các mục `##`, `###` được dùng làm đường dẫn heading của từng đoạn.
2. Nạp lại: `python api/seed.py` (chạy lại an toàn; mỗi file được xoá dòng cũ rồi chèn mới). Lệnh in số đoạn của từng file.
3. Tài liệu ngân hàng công khai (ví dụ quy định phân loại nợ) do người dùng tự thêm; kho tri thức mặc định chỉ chứa dữ kiện có trong repo.
