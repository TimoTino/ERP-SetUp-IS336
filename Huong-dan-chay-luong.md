# Hướng dẫn chạy các luồng trên Odoo (DB `is336`)

Thứ tự chạy giống sơ đồ: **Đặt lịch → Check-in + kiểm tra vật tư → Bán POS → Trừ kho → RFQ → PO → Nhận hàng → Kiểm kê → Thanh toán NCC → Chốt ngày → Hoa hồng**, sau đó là các phần mở rộng.
Mỗi bước có phần "Thử ngoại lệ" để chụp ảnh minh họa cho bảng ngoại lệ.

## 0. Chuẩn bị

1. Bật Odoo: trong `01_Do-an/04_Odoo` chạy `docker compose up -d`, sau đó mở http://localhost:8070 và đăng nhập admin.
2. **Mở phiên POS:** vào Điểm bán lẻ, chọn "Quầy tiệm nail" và bấm Mở phiên. Nếu không có phiên POS đang mở, check-in sẽ không tạo được đơn.
3. Giờ trên demo là **giờ Việt Nam**. Tiệm mở 9:00–19:00, riêng thứ Bảy đến 17:00, nghỉ Chủ nhật và thứ Ba.
4. PIN đăng nhập POS của từng nhân viên nằm trong `scripts/seed/skeleton_data.py`.
   - Chủ tiệm là quản lý POS.
   - Các thợ (Thợ 1–5) là nhân viên thường.
5. Nên backup trước khi chạy. Lệnh backup có trong `README.md`.

---

## 1. BP-07 – Đặt lịch hẹn

1. Vào **Lịch → Lịch hẹn tiệm → Mới**.
2. Nhập:
   - Khách: chọn một khách mẫu, ví dụ KH001.
   - Dịch vụ: chọn 1–2 dịch vụ. Giờ kết thúc tự tính theo thời lượng dịch vụ.
   - Thợ, số khách, giờ hẹn: chọn giờ trong khung mở cửa hôm nay.
3. Bấm **Lưu**.

**Thử ngoại lệ** (mỗi trường hợp đều phải báo lỗi và không cho lưu):

| Thao tác | Kết quả mong đợi |
|---|---|
| Đặt vào Chủ nhật, thứ Ba, hoặc ngoài 9:00–19:00 (thứ Bảy sau 17:00) | Báo lỗi giờ mở cửa (E01) |
| Đặt Thợ 3 lúc 10:00 (Thợ 3 chỉ làm 13:00–19:00) | Báo lỗi ngoài ca (E02) |
| Đặt 2 lịch cho cùng một thợ, trùng giờ | Báo lỗi trùng lịch (E02) |
| Để trống số điện thoại của khách | Không cho lưu |
| Để một lịch quá giờ hẹn hơn 30 phút mà không check-in | Lịch tự chuyển sang "Không đến". Cron chạy định kỳ, có thể phải chờ |

## 2. BP-07 → BP-02 – Check-in và kiểm tra vật tư

1. Mở lịch hẹn vừa tạo và bấm **Check-in**.
2. Nếu đủ vật tư và mọi dịch vụ đều có BOM, Odoo báo "Đã tạo đơn POS nháp…".

**Thử ngoại lệ:**

| Thao tác | Kết quả mong đợi |
|---|---|
| Lịch hẹn có **DV14 Dip Ombré** (cố ý không có BOM) | Hộp thoại có khung vàng. Nhân viên đánh dấu "đã kiểm tra thực tế" rồi bấm **Xác nhận, tạo đơn POS** |
| Dịch vụ thiếu vật tư, ví dụ DV03 khi VT28/VT29 đang âm | Khung đỏ liệt kê vật tư thiếu. Chỉ chủ tiệm (quản lý POS) mới thấy nút xác nhận |
| Bấm **Chưa tạo đơn** | Khách vẫn được ghi đã check-in nhưng không có đơn POS. Muốn tạo sau thì bấm "Tạo đơn POS" trên lịch hẹn |
| Đóng phiên POS rồi check-in | Báo chưa có phiên POS đang mở |

> Nếu dịch vụ nào cũng đủ hàng, có thể tạo ca thiếu bằng cách đặt "Số khách" thật lớn, ví dụ 200.

## 3. BP-01 – Bán dịch vụ tại POS

1. Mở giao diện POS và đăng nhập bằng PIN Chủ tiệm (kiêm thu ngân).
2. Mở đơn nháp vừa được tạo từ check-in. Đơn đã có khách, dịch vụ và thợ.
3. Chọn từng dòng và bấm nút **Thợ** để kiểm tra hoặc đổi thợ.
4. Bấm **Thanh toán**, chọn **Thẻ** hoặc **Tiền mặt**, rồi bấm **Xác nhận**.

**Thử ngoại lệ:**

| Thao tác | Kết quả mong đợi |
|---|---|
| Tạo đơn mới ngay tại quầy (không qua lịch hẹn), thêm dịch vụ rồi bấm Thanh toán | Báo "Đơn chưa có lịch hẹn (BP-07-E06)", không tới màn hình nhận tiền. Đơn trả hàng được miễn |
| Thêm 1 dịch vụ mới nhưng không chọn thợ, rồi bấm Thanh toán | Báo "Chưa chọn thợ (BP-01-E01)" |
| Thêm dịch vụ với số lượng 500, rồi bấm Thanh toán, đăng nhập bằng một thợ | Bị chặn vì thiếu vật tư, không tới được màn hình nhận tiền |
| Làm như trên nhưng đăng nhập bằng Chủ tiệm | Hiện nút "Vẫn bán (chủ tiệm)". Đơn được ghi lại người duyệt |
| Đơn không đổi gì kể từ lúc check-in | POS không kiểm tra lại vật tư vì đã kiểm lúc check-in |

## 4. BP-02 – Kiểm tra vật tư đã bị trừ

1. Vào **Điểm bán lẻ → Đơn hàng** và mở đơn vừa thanh toán.
2. Mở phiếu xuất kho của đơn. Vật tư bị trừ theo BOM của từng dịch vụ.
3. Kiểm tra thêm ở **Tồn kho → Báo cáo → Lịch sử dịch chuyển**, hoặc mở một vật tư để xem tồn.
4. Với dịch vụ chưa có BOM, đơn có ghi chú "Nhân viên … đã kiểm tra vật tư thực tế". Admin cũng nhận được một việc cần làm là bổ sung BOM.

## 5. BP-08 – Hồ sơ khách

1. Vào **Liên hệ** và mở khách vừa mua.
2. Bấm **Lịch sử dịch vụ** để xem dịch vụ đã làm và thợ thực hiện.
3. **Thử ngoại lệ:** tạo khách mới có số điện thoại trùng khách cũ (có hoặc không có +1 đều được). Odoo phải chặn, không cho lưu.

## 6. BP-03 – Mua vật tư (RFQ → PO)

1. Vào **Tồn kho → Vận hành → Bổ sung hàng**. Danh sách hiện các vật tư có tồn dự báo dưới mức tối thiểu.
2. Tick một vật tư, ví dụ VT28, rồi bấm **Đặt hàng**. Odoo tạo RFQ với số lượng đủ đến mức tối đa.
   - Bình thường bước này chạy tự động mỗi ngày.
3. Vào **Mua hàng → Yêu cầu báo giá** và mở RFQ vừa tạo.
4. Kiểm tra nhà cung cấp, số lượng và giá.
   - **Thử ngoại lệ "NCC không đủ hàng" (E03):** đổi Nhà cung cấp sang NCC khác. Giá tự lấy theo bảng giá của NCC mới.
5. Bấm **Xác nhận đơn hàng**. RFQ chuyển thành Đơn mua.
   - Có thể bấm In hoặc Gửi qua email để lấy file PDF.

## 7. BP-04 – Nhận hàng và kiểm tra

1. Trên đơn mua, bấm nút **Nhận hàng** (smart button phiếu nhập).
2. Nhập **Số lượng** thực nhận rồi bấm **Xác nhận**. Tồn kho tăng.

**Thử ngoại lệ:**

| Thao tác | Kết quả mong đợi |
|---|---|
| Nhập số lượng ít hơn số đặt rồi Xác nhận | Odoo hỏi có tạo phiếu nhận bổ sung (backorder) không. Chọn tạo thì phần còn lại thành phiếu mới (E01) |
| Hàng lỗi hoặc sai loại đã lỡ nhập | Mở phiếu đã hoàn tất và bấm **Trả hàng** (E02/E03) |
| Toàn bộ hàng không đạt | Không xác nhận phiếu nhận. Hủy phiếu hoặc liên hệ NCC (E04) |

3. Sau khi nhận đủ, quay lại **Bổ sung hàng**. Vật tư vừa nhập không còn trong danh sách.

## 8. BP-09 – Kiểm kê

1. Vào **Tồn kho → Vận hành → Kiểm kê thực tế**.
2. Lọc theo vị trí: Kệ sơn, Kệ phụ kiện hoặc Kho phụ.
3. Nhập **Số lượng đã đếm** cho vài vật tư. Odoo tự tính chênh lệch.
4. Chủ tiệm duyệt:
   - Đồng ý: bấm **Áp dụng**.
   - Không đồng ý: xóa số đếm và đếm lại.
5. Dùng bước này để đưa các vật tư bị âm (do chủ tiệm duyệt bán khi thiếu) về đúng số thực tế.

> Kiểm kê không tạo bút toán vì tồn kho định giá định kỳ.

---

## 9. BP-10 – Thanh toán nhà cung cấp

1. Mở đơn mua đã nhận hàng và bấm **Tạo hóa đơn**.
2. Nhập ngày hóa đơn, đối chiếu số lượng và giá rồi bấm **Xác nhận**.
3. Bấm **Thanh toán**, chọn phương thức rồi xác nhận. Hóa đơn chuyển sang "Đã thanh toán".

## 10. BP-06 – Chốt ngày

1. Trong giao diện POS, mở menu và chọn **Đóng máy tính tiền**.
2. Nhập số tiền mặt đếm được. Đối chiếu với số hệ thống và đóng phiên.
3. Xem doanh thu ở **Điểm bán lẻ → Báo cáo → Doanh thu tiệm**.
4. **Thử ngoại lệ:** nhập số tiền lệch, Odoo hiện chênh lệch trước khi đóng.

> Đóng phiên là không mở lại được. Làm bước này sau cùng trong ngày.

## 11. BP-05 – Hoa hồng thợ

1. Vào **Điểm bán lẻ → Hoa hồng thợ → Kỳ hoa hồng → Mới**, chọn khoảng ngày.
2. Bấm **Tính**, kiểm tra số tiền từng thợ.
3. Chủ tiệm bấm **Duyệt**, sau đó **Đánh dấu đã chi**.
4. Đối chiếu một thợ: tổng trong **Phân tích hoa hồng** phải bằng số trên kỳ.

---

# Phần mở rộng

| Chức năng | Cách thử | Kết quả mong đợi |
|---|---|---|
| Website | Mở http://localhost:8070/dich-vu | Bảng giá đúng với sản phẩm dịch vụ |
| Cổng khách hàng | Ở Liên hệ, chọn khách → Cấp quyền truy cập cổng thông tin, đăng nhập bằng khách đó, mở `/my/appointments` và `/my/services` | Chỉ thấy lịch hẹn và dịch vụ của chính mình |
| Khuyến mãi | Điểm bán lẻ → Sản phẩm → Bảng giá "Khuyến mãi", thêm quy tắc giảm có ngày hết hạn | `/dich-vu` hiện giá gạch ngang, check-in lấy giá giảm nếu còn hạn |
| Thẻ thành viên | Điểm bán lẻ → Thẻ thành viên, bấm **Nâng hạng** với khách đủ 10 lần | Giảm 5% mỗi dịch vụ (VIP+ từ 20 lần giảm 10%). Hiện chưa khách mẫu nào đủ lần |
| Dự báo vật tư | Mua hàng → Dự báo vật tư → **Tính lại dự báo**, **Hỏi AI**, **Tạo đơn mua nháp** | Chỉ tạo đơn nháp. Hỏi AI cần `GROQ_API_KEY` trong `.env` |
| Ghi chú cho AI | Mua hàng → Ghi chú cho AI, thêm ghi chú rồi Hỏi AI | Dòng AI đổi theo ghi chú được đánh dấu "Cần kiểm tra kỹ" |
| Tiêu hao vật tư | Điểm bán lẻ → Báo cáo → Tiêu hao vật tư theo dịch vụ | Số lượng tiêu hao theo từng dịch vụ |
| Khung chat | Bấm nút chat trên website, hỏi "Builder Gel Full Set là gì", "mai còn chỗ không" | Trả lời được, không nhận đặt lịch |
| Câu khách đã hỏi | Điểm bán lẻ → Chatbot web | Có các câu vừa hỏi |

---

## Ảnh nên chụp cho slide và báo cáo (lưu vào `07_Screenshots`)

| # | Ảnh |
|---|---|
| 1 | Lịch hẹn bị chặn vì ngoài giờ |
| 2 | Hộp thoại kiểm tra vật tư lúc check-in |
| 3 | Đơn POS có thợ trên từng dòng |
| 4 | POS chặn vì chưa chọn thợ |
| 5 | Phiếu xuất kho theo BOM |
| 6 | Lịch sử dịch vụ của khách |
| 7 | Màn hình Bổ sung hàng |
| 8 | RFQ và đơn mua đã xác nhận |
| 9 | Phiếu nhận hàng có backorder |
| 10 | Kiểm kê có cột chênh lệch |
