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
docker compose down           # xóa container, GIỮ dữ liệu 
docker compose down -v        # xóa dữ liệu
```

## Tạo database lần đầu

1. Mở http://localhost:8070 → form *Create Database*.
2. Master password: `is336-admin`; đặt tên DB (vd. `is336`), email/mật khẩu admin, Language: Tiếng Việt, Country: Vietnam.
3. Tick *Demo data* nếu chỉ muốn thử; DB cho đồ án thật thì **không** tick.

## Module đã cài (DB `is336`)

Công ty: United States, USD, `l10n_us` + `l10n_us_account`, giao diện tiếng Việt.

`point_of_sale`, `pos_hr` (chọn nhân viên trên POS), `hr_holidays` (nghỉ phép của thợ), `calendar_sms` (SMS nhắc lịch), `stock`, `mrp` (BOM kiểu kit) + `pos_mrp`, `purchase` + `purchase_stock`, `account` (Invoicing), `contacts`, `crm`, `calendar`, `hr`, `base_automation` (automation rules – việc #57), `spreadsheet_dashboard` (dashboard BI – việc #56).

⚠️ **Appointments (`appointment`) là module Enterprise** → không có trên Community. Đặt lịch (BP-07) dùng `calendar` + module tự viết `nail_appointment` (thay Fresha).

## Dữ liệu chủ (master data, DB `is336`)

Nguồn: 📋 **nhóm tổng hợp** (file master data của Đạt trên Drive, 26/11; chưa có chủ tiệm xác nhận từng số) · ⚠️ **giả định** (nhóm tự đặt vì chủ tiệm chưa cung cấp; trong Odoo có ghi "(giả định)") · 🎭 **giả hoàn toàn** (chỉ để demo/test).

| Dữ liệu | Số lượng | Nguồn | Ghi chú |
|---|---|---|---|
| Dịch vụ DV01–DV38 (tên, giá USD, nhóm, thời lượng) | 38 | 📋 | DV14 Dip Ombré cố ý không có BOM (demo cảnh báo BP-02) |
| Vật tư VT01–VT45 (đơn vị, giá mua, tồn đầu kỳ, vị trí kệ) | 45 | 📋 | Tổng giá trị tồn ≈ 4.356 USD |
| Quy tắc tái đặt hàng (min/max) | 42 | 📋 | VT43–45 (dụng cụ) không có vì min = 0 |
| BOM kit / dòng định mức | 37 / 308 | 📋 | Định mức nhóm ước lượng từ dung tích bao bì |
| Nhà cung cấp NCC01 Prairie Nail Wholesale, NCC02 Sooner Spa & Salon Supply, NCC03 Local Beauty Supply | 3 | ⚠️ | Tên, SĐT +1 405-555-01xx, email example.com **hư cấu**; thời gian giao, điều khoản thanh toán tự đặt |
| Bảng giá mua theo NCC | 89 dòng | 📋 + ⚠️ | Giá NCC chính theo file của Đạt; giá NCC03 (đắt hơn ~15%) là giả định |
| Tỷ lệ hoa hồng: nail 50%, head spa 45%, wax 40% | 38 dịch vụ | ⚠️ | Chủ tiệm chưa cho tỷ lệ thật |
| Chi phí CP01 Thuê mặt bằng, CP02 Điện nước gas, CP08 Chi phí khác + NCC chủ nhà, công ty tiện ích | 3 | ⚠️ | Số tiền và đối tác đều giả định |
| Khách hàng KH001–KH080 (50 tên Mỹ, 30 tên Việt) | 80 | 🎭 | Thẻ "Khách mẫu (dữ liệu giả)", SĐT +1 405-555-01xx (mã vùng Oklahoma + dải 555 hư cấu, đủ định dạng để Odoo tạo SMS), không có email |
| Nhân viên: Chủ tiệm, Thu ngân, Thợ 1–3 | 5 | 🎭 | Số người đúng theo phỏng vấn, tên giả; PIN POS 1111–5555 chỉ để test. Chủ tiệm là quản lý POS (duyệt bán khi thiếu vật tư) |
| Ca làm của thợ: Thợ 1, 2 cả ngày 9:00–19:00; Thợ 3 chiều 13:00–19:00 (các ngày tiệm mở) | 2 lịch làm việc | ⚠️ | `scripts/seed/shifts_assumed.py`; chủ tiệm chưa cho lịch thật. Giờ là giờ Việt Nam (để nhóm dễ demo) |

## Custom module

- Đặt module vào `addons/<ten_module>/` (có `__manifest__.py`).
- Lần đầu thêm module: `docker compose restart odoo` (thư mục rỗng sẽ bị Odoo bỏ qua khi khởi động).
- Sau đó: Apps → *Update Apps List* → cài module. `dev_mode = reload,xml` tự nạp lại khi sửa code.

## Module tự viết 1: `nail_appointment` 

Đặt lịch trên Odoo theo đặc tả BP-07 TO-BE (bản Community không có Appointments). Menu **Lịch → Lịch hẹn tiệm** (lịch tuần, màu theo thợ; danh sách; form).
- Lịch hẹn gồm: khách (tìm theo tên/SĐT, tạo mới ngay = BP-08.a), dịch vụ (nhiều), số khách, thợ (không bắt buộc), giờ bắt đầu; **giờ kết thúc tự tính** từ "Thời lượng dịch vụ (phút)" trên sản phẩm (trường mới `nail_duration`, nằm dưới Danh mục trong form sản phẩm); tên lịch tự điền "Dịch vụ – Khách".
- Kiểm tra khi lưu: **SĐT khách bắt buộc** (nhập được ngay trên lịch hẹn); **E01** ngày nghỉ (CN, T3) / ngoài 9:00–19:00 (theo lịch làm việc công ty) / khung giờ kín (tổng khách trùng giờ > số thợ **đang trong ca và không nghỉ phép**); **E02** thợ nghỉ phép (đơn nghỉ đã duyệt, `hr_holidays`) / ngoài ca làm (lịch làm việc riêng của thợ) / đã có lịch trùng giờ.
- Trạng thái: Đã đặt → **Check-in** (ghi giờ check-in) / **Hủy lịch** (E05) / **Không đến** (E04). Tác vụ định kỳ 15 phút tự chuyển lịch "Đã đặt" quá giờ hẹn 30 phút sang "Không đến".
- Nhắc lịch mặc định: **SMS 3 giờ trước** (`calendar_sms`; khách tự được thêm vào người tham dự). Odoo tạo tin nhắn nhưng **gửi thật cần mua SMS credit (IAP)** — chưa mua, tin ở trạng thái lỗi "không đủ credit".
- E06 (walk-in) là quy định của tiệm, không xử lý trên hệ thống. Check-in tạo đơn POS nháp: xem module `nail_pos`.
- Đã test (shell, rollback): đặt hợp lệ, E01 ×3, E02, check-in, hủy, cron không đến.
- Trước khi dùng thật: nhập `nail_duration` cho từng dịch vụ (cột `thoi_gian_phut` trong `01_dich_vu.csv`).

## Module tự viết 2: `nail_salon_checks` 

- **BP-08 – kiểm tra trùng SĐT khách:** khi lưu liên hệ, nếu SĐT (chỉ so phần chữ số, có/không có mã +1 đều tính là trùng) đã thuộc một liên hệ khác đang hoạt động thì báo lỗi "BP-08: Số điện thoại … đã thuộc khách …" và không cho lưu. Không áp dụng cho liên hệ trong cùng công ty và liên hệ của nhân viên. Áp dụng cả khi tạo khách mới ngay trong lịch hẹn (BP-08.a) và trên POS.
- **BP-02 – kiểm tra vật tư (sửa tối 27/11):** kiểm tra **lúc check-in**, trước khi tạo đơn POS (không chặn sau khi khách đã trả tiền). Thiếu vật tư → chưa tạo đơn, hộp thoại chỉ cho chủ tiệm (quản lý POS) xác nhận vẫn bán. Dịch vụ chưa có BOM → nhân viên kiểm tra vật tư thực tế tại kệ, đánh dấu ô xác nhận rồi mới tạo đơn. Bấm "Chưa tạo đơn" thì khách vẫn được check-in; sau đó bấm **Tạo đơn POS** trên lịch hẹn (kiểm tra lại). Trên POS, nếu thu ngân thêm/đổi dịch vụ so với lúc check-in, POS kiểm tra lại **khi bấm Thanh toán** (trước khi nhận tiền); thiếu thợ cũng báo ở bước này. Mất mạng → không chặn.
- **BP-02 – ghi nhận dịch vụ chưa có BOM:** khi đơn POS thanh toán xong, dịch vụ nào (nhóm "Dịch vụ/…") chưa có BOM kiểu kit: ghi chú vào chatter của đơn POS, và tạo hoạt động To-Do "Dịch vụ chưa có BOM (BP-02)" cho Administrator trên sản phẩm đó (không tạo trùng khi hoạt động cũ chưa xong). Chủ tiệm tạo BOM và điều chỉnh tồn kho thủ công.
- Đã test (shell, rollback): trùng SĐT bị chặn với 3 cách viết, SĐT khác và liên hệ con cùng công ty vẫn lưu được; đơn POS có dịch vụ không BOM tạo đúng 1 hoạt động + ghi chú, dịch vụ có BOM không bị cảnh báo.

- Đã test trên giao diện POS (27/11): dịch vụ chưa có BOM hỏi xác nhận; thiếu vật tư chặn thu ngân; chủ tiệm bấm Vẫn bán → đơn có ghi chú.
- Đã test tối 27/11 (giao diện): check-in lịch có DV03 (thiếu vật tư) + DV14 (chưa BOM) → hộp thoại, xác nhận → đơn nháp; POS bấm Thanh toán đi thẳng sang màn hình nhận tiền; thêm dịch vụ → POS kiểm tra lại và chặn thu ngân trước khi nhận tiền.

## Module tự viết 4: `nail_pos` (27/11)

- **Check-in tạo đơn POS nháp** (BP-07 → BP-02 → BP-01): bấm Check-in trên lịch hẹn → kiểm tra vật tư (xem trên) → đơn nháp trong phiên POS đang mở (khách, dịch vụ × số khách, thợ trên từng dòng), hiện ngay trên màn hình POS (Đơn hàng → Tải đơn hàng). Chưa mở phiên → vẫn check-in, báo lỗi; mở phiên rồi bấm **Tạo đơn POS** trên lịch hẹn. Nút **Đơn POS** trên lịch hẹn.
- **Thợ theo từng dòng** (`pos.order.line.nail_employee_id`): nút **Thợ** trên POS (chọn dòng trước), tên thợ hiện trên dòng và hóa đơn. Còn dòng chưa có thợ → bấm Thanh toán bị báo lỗi, chưa sang màn hình nhận tiền (BP-01-E01).
- **Lịch sử dịch vụ theo thợ** (BP-08): nút **Lịch sử dịch vụ** trên hồ sơ khách; menu POS → Lịch sử dịch vụ (theo thợ).
- Đã test trên giao diện POS (27/11): check-in → đơn nháp hiện trên POS, chặn khi thiếu thợ, gán thợ, thanh toán, hóa đơn có tên thợ.

## Module tự viết 3: `nail_commission` (BP-05, cập nhật 16/12)

- Trường **Tỷ lệ hoa hồng (%)** trên sản phẩm dịch vụ.
- Khi đơn POS thanh toán: mỗi dòng có thợ được ghi tỷ lệ + tiền hoa hồng (đổi tỷ lệ về sau không đổi số cũ). Dòng hoàn tiền trừ đúng thợ và tỷ lệ của đơn gốc.
- Menu **Điểm bán hàng → Hoa hồng thợ** (chỉ quản lý POS): *Kỳ hoa hồng* (Tính → Duyệt → Đánh dấu đã chi, có điều chỉnh kèm lý do) và *Phân tích hoa hồng* (pivot theo thợ / ngày; sửa thợ trong danh sách rồi bấm Tính lại).
- Chưa làm: bảng lương, bút toán chi hoa hồng, chia một dịch vụ cho nhiều thợ, thợ tự xem trên tài khoản riêng.
- Test: `docker compose run --rm odoo odoo -d <ban_sao_db> -u nail_commission --test-enable --test-tags /nail_commission --stop-after-init --no-http` (chạy trên bản sao DB; Git Bash cần `MSYS_NO_PATHCONV=1`).

## Backup / restore

Dùng http://localhost:8070/web/database/manager → *Backup* (file .zip gồm DB + filestore) / *Restore*. Lưu bản backup vào `../03_Du-lieu/backup/` khi cần chia sẻ trong nhóm.

## Đổi phiên bản

Sửa `ODOO_VERSION` trong `.env` (có sẵn 18.0, 19.0, 20.0). DB tạo ở phiên bản này **không** mở được ở phiên bản khác — đổi phiên bản trước khi nhập dữ liệu thật.


