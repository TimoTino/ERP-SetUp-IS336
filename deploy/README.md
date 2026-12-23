# Đưa đồ án lên hosting (#59)

Đã triển khai thử ngày 23/12/2026 trên Azure (VM B2s, Ubuntu 24.04). Bạn cần tự mua/đăng ký VPS (Ubuntu, từ 2 GB RAM) và một tên miền trỏ về IP của VPS.

**Trước khi đưa lên:** đổi mật khẩu admin trong Odoo (từ 8 ký tự, không dùng lại mật khẩu local); khóa tài khoản không dùng. DB chỉ chứa dữ liệu giả.

1. Trên máy đang chạy: `.\scripts\backup.ps1` (sau khi đổi mật khẩu).
2. Chép thư mục `addons`, `deploy` và hai file sao lưu lên VPS.
3. Trên VPS: cài Docker, mở cổng 80 và 443.
4. `cp .env.example .env`, điền `DOMAIN` và `DB_PASSWORD`.
5. `sh restore.sh is336_....dump is336_....filestore.tar.gz`
6. Mở `https://<tên miền>`, đăng nhập, mở một đơn POS và một lịch hẹn để kiểm tra.
7. Bảo vệ xong thì tắt: `docker compose down`.
