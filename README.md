# Odoo local (Docker) – Đồ án IS336

Odoo **19.0 Community** + PostgreSQL 16, chạy bằng Docker Desktop.

- URL: http://localhost:8070  (cổng 8069 đang dùng cho stack `seminar-ai-erp` riêng)
- Master password (Database Manager): `is336-admin` — xem `config/odoo.conf`
- Chỉ dùng cho môi trường local/dev. Không dùng các mật khẩu này khi đưa lên hosting.

## Lệnh thường dùng (chạy trong thư mục này)

```powershell
docker compose up -d          # khởi động
docker compose stop           # tạm dừng (giữ dữ liệu)
docker compose logs -f odoo   # xem log
docker compose restart odoo   # khởi động lại Odoo (vd: sau khi thêm module mới)
docker compose down           # xóa container, GIỮ dữ liệu (volume)
docker compose down -v        # xóa luôn dữ liệu — cẩn thận!
```

## Tạo database lần đầu

1. Mở http://localhost:8070 → form *Create Database*.
2. Master password: `is336-admin`; đặt tên DB (vd. `is336`), email/mật khẩu admin, Language: Tiếng Việt, Country: Vietnam.
3. Tick *Demo data* nếu chỉ muốn thử; DB cho đồ án thật thì **không** tick.

## Module đã cài (DB `is336`, 24/11/2026)

Công ty: Việt Nam, VND, hệ thống tài khoản `l10n_vn` (218 tài khoản), giao diện tiếng Việt.

`point_of_sale`, `pos_hr` (chọn nhân viên trên POS), `stock`, `mrp` (BOM kiểu kit) + `pos_mrp`, `purchase` + `purchase_stock`, `account` (Invoicing), `contacts`, `crm`, `calendar`, `hr`, `base_automation` (automation rules – việc #57), `spreadsheet_dashboard` (dashboard BI – việc #56).

⚠️ **Appointments (`appointment`) là module Enterprise** → không có trên Community. Đặt lịch (BP-07) dùng `calendar` + CRM, hoặc giữ Fresha.


## Custom module

- Đặt module vào `addons/<ten_module>/` (có `__manifest__.py`).
- Lần đầu thêm module: `docker compose restart odoo` (thư mục rỗng sẽ bị Odoo bỏ qua khi khởi động).
- Sau đó: Apps → *Update Apps List* → cài module. `dev_mode = reload,xml` tự nạp lại khi sửa code.

## Backup / restore

Dùng http://localhost:8070/web/database/manager → *Backup* (file .zip gồm DB + filestore) / *Restore*. Lưu bản backup vào `../03_Du-lieu/backup/` khi cần chia sẻ trong nhóm.

## Đổi phiên bản

Sửa `ODOO_VERSION` trong `.env` (có sẵn 18.0, 19.0, 20.0). DB tạo ở phiên bản này **không** mở được ở phiên bản khác — đổi phiên bản trước khi nhập dữ liệu thật.
