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

## Khung cấu hình (24/11/2026)

Đã dựng sẵn, chưa có dữ liệu thật:
- Công ty: tên tạm **"Tiệm Nail (đồ án IS336)"**, TP. Hồ Chí Minh (đổi tên thật khi chủ tiệm đồng ý).
- Cài đặt: bật *Vị trí lưu trữ* và *Đơn vị tính*.
- Kho: "Kho tiệm nail" (mã WH) với `WH/Tồn kho/Kệ sơn`, `Kệ phụ kiện`, `Kho phụ`.
- ⚠️ Sau khi chạy script cấu hình bằng `odoo shell` phải `docker compose restart odoo`, nếu không Odoo đang chạy vẫn dùng cache cũ (menu không hiện).
- Thuế: **bỏ thuế bán/mua mặc định 10%** của công ty (24/11) – chờ chủ tiệm trả lời về hóa đơn VAT; sản phẩm mới không tự gán thuế.
- Độ chính xác "Product Unit" tăng từ 2 → **3 chữ số thập phân** (để định mức BOM ghi được 0,033 chai).
- Đơn vị tính thêm: Chai, Hũ, Hộp, Gói, Cuộn (đơn vị độc lập; vật tư tính tồn theo chai/hũ…, định mức BOM ghi số lẻ, vd. 0,033 chai/lần).
- Nhóm sản phẩm: `Dịch vụ / Tay, Chân, Trang trí, Khác` · `Vật tư / Sơn, Bột, Phụ kiện, Hóa chất, Vệ sinh`; nhóm POS: Tay, Chân, Trang trí, Khác.
- POS **"Quầy tiệm nail"**: thanh toán Tiền mặt · Thẻ · Chuyển khoản / QR; đăng nhập bằng nhân viên (pos_hr); chỉ hiện 4 nhóm POS.
- Có sẵn sản phẩm "Tiền tip" của POS (giữ lại, chờ chủ tiệm trả lời có theo dõi tip không).
- 50 khách giả, nhãn **"Khách mẫu (dữ liệu giả)"**, SĐT 0911000001–0911000050.

- Thông tin công ty (24/11, tạm): địa chỉ "Số 1 Đường Mẫu (địa chỉ tạm)", SĐT 0900000010, logo tạm `../03_Du-lieu/logo_tam.png` — thay bằng thông tin thật khi chủ tiệm đồng ý.
- Nhân viên (24/11, tên giả, thẻ "Dữ liệu giả"): Chủ tiệm (quyền quản lý POS), Thợ 1, Thợ 2, Thợ 3, Thu ngân (quyền cơ bản). PIN đăng nhập POS (chỉ để test local): Chủ tiệm 1111 · Thợ 1 2222 · Thợ 2 3333 · Thợ 3 4444 · Thu ngân 5555. Administrator vẫn đăng nhập POS được (không PIN).
- Phương thức thanh toán trong hóa đơn/thanh toán: đổi "Manual Payment" → **Tiền mặt** (sổ Tiền mặt) / **Chuyển khoản** (sổ Ngân hàng).

Chưa làm: dịch vụ, vật tư, BOM, NCC + bảng giá, tồn đầu kỳ, quy tắc đặt hàng lại, tài khoản người dùng/phân quyền, thuế, automation, module hoa hồng.

Backup sau khi test 6 luồng (có dữ liệu "(test)", PO P00001–2, đơn POS 000001, lịch hẹn): `../03_Du-lieu/backup/is336_sau-test-6-luong_2026-11-24.dump`.

Bản backup trước khi dựng khung: `../03_Du-lieu/backup/is336_truoc-khung_2026-11-24.dump`. Khôi phục (xóa và tạo lại DB):

```powershell
docker compose stop odoo
docker compose exec -T db dropdb -U odoo is336
docker compose exec -T db createdb -U odoo is336
docker compose cp ..\03_Du-lieu\backup\is336_truoc-khung_2026-11-24.dump db:/tmp/is336.dump
docker compose exec -T db pg_restore -U odoo -d is336 /tmp/is336.dump
docker compose start odoo
```

## Custom module

- Đặt module vào `addons/<ten_module>/` (có `__manifest__.py`).
- Lần đầu thêm module: `docker compose restart odoo` (thư mục rỗng sẽ bị Odoo bỏ qua khi khởi động).
- Sau đó: Apps → *Update Apps List* → cài module. `dev_mode = reload,xml` tự nạp lại khi sửa code.

## Backup / restore

Dùng http://localhost:8070/web/database/manager → *Backup* (file .zip gồm DB + filestore) / *Restore*. Lưu bản backup vào `../03_Du-lieu/backup/` khi cần chia sẻ trong nhóm.

## Đổi phiên bản

Sửa `ODOO_VERSION` trong `.env` (có sẵn 18.0, 19.0, 20.0). DB tạo ở phiên bản này **không** mở được ở phiên bản khác — đổi phiên bản trước khi nhập dữ liệu thật.
