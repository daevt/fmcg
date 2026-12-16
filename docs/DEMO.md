# Kịch bản trình bày trong 5 phút

**Câu hỏi mở đầu** — Nếu tăng tồn kho giúp bớt thiếu hàng nhưng có thể làm hàng hết hạn, cửa hàng nào nên thử thay đổi cách đặt hàng?

Khi trình bày trực tuyến, mở [bản demo Render](https://fmcg-planning-demo.onrender.com/) và [Swagger](https://fmcg-planning-demo.onrender.com/api/docs). Chờ máy chủ khởi động nếu vừa tạm nghỉ. Dùng cột demo mô phỏng trong bảng dưới đây.

Sau khi [đóng gói](deployment.md), chọn **một** trong hai lệnh bên dưới. Mở [dashboard](http://127.0.0.1:8501) và [Swagger](http://127.0.0.1:8000/api/docs) ở hai tab. Dùng `GET /api/health` để đối chiếu phiên bản. Khi chạy một mình, trình bày theo thứ tự các vai trò trong bảng.

| Điểm cần kiểm tra | Nghiên cứu trong báo cáo | Demo mô phỏng độc lập |
|---|---|---|
| Lệnh chạy | `uv run python tools/demo.py --bundle` | `uv run python tools/demo.py --demo` |
| Nhãn trên giao diện | Historical simulation | Synthetic Demo Data |
| Phiên bản | `2f6e339e27e59af4` | `c4bc9439ddc4df10` |
| Cửa hàng minh họa đặt hàng | 93 | 9001 |
| Gợi ý đặt khi tồn kho tăng từ 1.167 lên 1.287 | 3.192 → 3.072 | 1.452 → 1.332 |
| Chu kỳ đủ hàng theo chính sách từng cửa hàng | 296/320 (92,5%) | 290/320 (90,6%) |
| Tiết kiệm vận hành trong 8 tuần, miễn phí giao sớm | 4.923,62 | 5.920,44 |
| Tiết kiệm ròng khi chi phí thiết lập tăng từ 250 lên 500 mỗi cửa hàng thay đổi | +423,62 → −4.076,38 | +1.670,44 → −2.579,56 |
| Cửa hàng được chọn từ 16 tuần đầu | 733 | 9013 |

Bản nghiên cứu dùng doanh thu Rossmann làm cơ sở mô phỏng. Bản demo dùng dữ liệu tự tạo hoàn toàn. Cả hai đều mô phỏng số lượng, tồn kho và chi phí. Khi trình bày kết quả nghiên cứu trên slide, dùng cột nghiên cứu.

## Thao tác theo thứ tự

| Thời gian | Người trình bày | Thao tác và điểm cần giải thích |
|---|---|---|
| 0:00–0:30 | TV2 · Data Analyst | **Executive Overview**. Đọc dòng Store trong bảng so sánh ba chính sách. Nêu số chu kỳ không thiếu hàng, đối chiếu mục tiêu 95% và chỉ ra chi phí trước phí giao sớm và thiết lập. |
| 0:30–1:00 | TV1 · Data Engineer | **Demand Analysis**. Chọn cửa hàng minh họa, nhóm Long shelf life. So sánh nhu cầu với lượng bán khi tồn kho bị giới hạn. Dùng biểu đồ theo thứ để giải thích khác biệt giữa ngày thường và ngày khuyến mãi. |
| 1:00–1:45 | TV3 · ML Modeling | **Demand Forecasting**. Chọn 29 May 2015, cùng cửa hàng và nhóm hàng. Đặt On hand = 1167, Inbound = 1880, Case size = 12. Đổi Days shown từ 14 xuống 1. Lượng đặt giữ nguyên vì vẫn phải đủ cho thời gian giao và 7 ngày giữa hai lần đặt. Tăng On hand lên 1287 và so với bảng trên. |
| 1:45–2:20 | TV4 · ML Evaluation | **Inventory Optimization**. Chọn Short shelf life, Test, Standard. Đối chiếu chính sách từng cửa hàng với quy tắc chung cả nhóm. Thử Slower delivery và xem tổn thất, hàng hết hạn trong phần Common group rule. Nhóm khóa chính sách sau 16 tuần và đánh giá trên 8 tuần tiếp theo. |
| 2:20–2:55 | TV2 · Data Analyst | **What-if Simulator**. Chọn Policy simulation, Short shelf life, 1,5×. So sánh Standard và One day earlier. Tăng Per early delivery để thấy phí giao sớm ảnh hưởng thế nào tới lợi ích ròng. |
| 2:55–3:55 | TV5 · MLOps Lead | **Model Monitoring**. Dùng cửa hàng minh họa, Long shelf life, 7 d. Với mỗi chế độ, đặt lại Actuals available through về 20 Jun 2015. Recorded ổn định, Late labels còn thiếu hai nhãn, Demand shock kích hoạt cảnh báo. Nhấn Play rồi Pause. Chuyển về 31 Jul 2015 để xem lý do giữ mô hình hiện tại. |
| 3:55–5:00 | TV2 · Data Analyst | **Financial Analysis**. Chọn By store, All stores, All groups. Giữ phí giao sớm bằng 0, tăng Setup per store từ 250 lên 500. Đọc Net savings, ROI, sau đó lọc cửa hàng được chọn trước đó. Kết luận về việc thử nghiệm dựa trên chi phí và độ đáp ứng. |

**Kết luận nghiên cứu.** Ở mức phí thiết lập 500, cả mạng lưới lỗ ròng 4.076,38 trong tám tuần. Cửa hàng 733 giảm số đơn vị thiếu từ 737 xuống 28, tiết kiệm vận hành 496,16 và vẫn thiếu 3,84 để hòa vốn. Chỉ cân nhắc thử nghiệm sau khi xác nhận tổng chi phí thiết lập và giao sớm thấp hơn phần tiết kiệm dự kiến. Tiếp tục theo dõi tỷ lệ chu kỳ đủ hàng trước khi nhân rộng.

## Khi cần kiểm chứng trực tiếp

Dùng `POST /api/forecast` trong Swagger để kiểm tra đơn thứ hai. Với demo, đổi `store` thành `9001`.

```json
{"store":93,"category":"long_life","origin":"2015-05-29","days":14,"pack":12,"stock":1287,"inbound":1880}
```

Để đối chiếu ví dụ hàng ngắn hạn trong báo cáo, dùng bản nghiên cứu, cửa hàng 93, Short shelf life, 05 Jun 2015. Với Inbound = 300, Capacity = 6000 và Case size = 12, tăng On hand từ 1200 lên 2400 sẽ giảm lượng đặt từ 3420 xuống 2220.

Xem [bảy màn hình](dashboard.md), [API](api.md) và [quy tắc cảnh báo](monitoring.md). Nếu dùng đường dẫn công khai, kiểm tra URL và các thao tác trong trình duyệt trước buổi trình bày theo [quy trình triển khai](deployment.md).
