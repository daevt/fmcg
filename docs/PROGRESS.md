# Các mốc triển khai trên máy

Xem [phân công](TEAM.md), [chuẩn bị môi trường](PLATFORMS.md), [phân tích V2](V2.md) và [đối chiếu bài nộp](SUBMISSION.md). Đọc lịch sử tích hợp bằng `git log --first-parent --oneline --decorate role/ba-main`. Dùng `git tag --list "ba-v*"` để xác nhận mốc đã gắn trong bản sao đang mở.

Các nhánh nghiên cứu được lưu trong [daevt/fmcg](https://github.com/daevt/fmcg/tree/role/ba-main). Tên cũ trong thông điệp commit được giữ nguyên để bảo toàn lịch sử. Nhánh `role/demo` có lịch sử riêng và chỉ chứa ứng dụng mô phỏng.

## Nền tảng từ 13 nhánh kỹ thuật

Bản `ba-v0.9-local` có notebook 00–17 và 5 màn hình. Lần chạy lại trong thư mục mới cho cùng mã băm của bảng đã làm sạch, đặc trưng, mô hình đã chọn, kết quả dự báo, tồn an toàn, chính sách, đề xuất và tổng hợp giám sát.

| Nhánh sau tiền tố `role/` | Chủ trì | Đầu ra đã kiểm tra |
|---|---|---|
| 01-foundation | TV5 | Môi trường Python 3.12, đường dẫn và kernel riêng |
| 02-business-data | TV1 | Mẫu 20 cửa hàng, KPI do TV2 xác định |
| 03-synthetic-data | TV1 | Hai nhóm hạn dùng và giả định nguồn cung |
| 04-eda | TV2 | Mùa vụ, khuyến mãi và khác biệt giữa cửa hàng |
| 05-data-cleaning | TV1 | Đối soát ngày thiếu và nhu cầu bị giới hạn bởi tồn kho |
| 06-feature-engineering | TV3 | Biến đầu vào tại thời điểm dự báo, lịch đánh giá do TV4 chốt |
| 07-forecasting | TV3 | Dự báo cơ sở và 16 cấu hình LightGBM |
| 08-model-evaluation | TV4 | Sai số, khoảng dự báo, mô hình đã huấn luyện |
| 09-inventory-optimization | TV2 | Sổ kho TV1, lựa chọn chính sách TV4, phân tích tác động TV2 |
| 10-api | TV5 | FastAPI trả dự báo và lượng đặt |
| 11-dashboard | TV5 | Giao diện Streamlit cho quyết định kinh doanh |
| 12-monitoring-deployment | TV5 | Theo dõi nhãn trễ và đóng gói ứng dụng |
| 13-report-release | TV2 | Báo cáo, slide và kịch bản trình diễn |

## Nâng cấp V2 theo vai trò

Chạy kiểm thử trước khi tích hợp từng nhánh bằng `--no-ff`. Chạy lại toàn bộ kiểm thử trên `role/ba-main` trước khi gắn tag. Mốc `local` chỉ ghi nhận kết quả trên máy.

| Thứ tự | Nhánh | Notebook mới | Nội dung nghiệm thu | Tag |
|---|---|---|---|---|
| 1 · TV1 | `role/data-engineer` | 18 | Lịch nhận nhãn, giao nhanh, nguồn mô phỏng độc lập | `ba-v1.1-data` |
| 2 · TV3 | `role/ml-modeling` | 19 | Huấn luyện ứng viên, so sánh cùng mẫu và lưu quyết định | `ba-v1.2-retraining` |
| 3 · TV4 | `role/ml-evaluation` | 20–21 | Đánh giá hiệu chỉnh khoảng dự báo và tối ưu chính sách từng cửa hàng | `ba-v1.3-optimization` |
| 4 · TV2 | `role/data-analyst` | 22 | Chi phí, ROI, điểm hòa vốn, mô phỏng đơn hàng và chọn nơi thử | `ba-v1.4-business-analytics` |
| 5 · TV5 | `role/mlops` | 23 | Giám sát theo ngày, kiểm tra phiên bản và hai gói ứng dụng | `ba-v2.0-local` |

## Sprint 5 trên máy

- Sprint 1–2 (`857711e`) bổ sung so sánh lượng đặt và tối ưu theo ngân sách. Sprint 3–4 (`886e67b`) bổ sung so sánh mô hình, phân tích mùa vụ và giám sát doanh số nhập từ CSV.
- Sprint 5 đồng bộ bộ lọc, xuất danh sách đặt hàng tuần, phân tích thời điểm thiếu hàng và hiển thị điểm hòa vốn cùng danh sách cửa hàng nên thử. Xem [kịch bản demo](DEMO.md) và [kết quả](V2.md).
- Đã kiểm tra HTTP và 8 màn hình bằng Streamlit AppTest trên cả hai gói. Kiểm tra kế hoạch ngân sách, 40 dòng đặt hàng và cảnh báo khi nhập doanh số. Đã đối chiếu PDF 39 trang và bộ 15 slide với kết quả nghiên cứu. Trạng thái máy chủ công khai được ghi riêng trong [nhật ký triển khai](deployment.md).

## Sprint 7 · Hồ sơ nộp bài

- Bổ sung [kết quả notebook 23](../reports/Monitoring.ipynb), [liên kết nộp bài](LINKS.md), [kịch bản phản biện](DEFENSE.md) và liên kết trên trang đầu PowerPoint. Cập nhật phụ lục báo cáo theo lần triển khai 23/12.
- Dùng `python -m tools.submission` để kiểm tra tài liệu và tạo ZIP theo danh sách tệp cố định. Thời gian và thuộc tính của tệp bên trong ZIP được chuẩn hóa. Mã băm gói đóng mới có thể khác lần triển khai cũ.
- Kiểm thử bằng môi trường khóa phiên bản, thêm quy trình kiểm tra trên GitHub cho nhánh BA. Dữ liệu sinh viên được giữ ngoài Git. Nhánh Render giữ nguyên bản Sprint 6.

## Sprint 6 · 23/12/2026

- Bổ sung năm module còn thiếu vào gói Render. Bước xuất thử nhập ứng dụng trong môi trường tách biệt để phát hiện phụ thuộc vào thư mục phát triển.
- Đối chiếu từ điển dữ liệu, kịch bản trình bày, bản Beamer và danh sách kiểm tra trước khi nộp. Hai gói nghiên cứu và mô phỏng đều qua kiểm thử HTTP và tám màn hình trên máy.
- Đã triển khai [a269e33](https://github.com/daevt/fmcg/commit/a269e33c89fe4fae43348e7f7b0a95c4cc5eb075) từ `role/demo`. Xem [kết quả kiểm tra trên Render](deployment.md) cho 18 đường dẫn API, tám màn hình và các ví dụ đối chiếu V2.

## Minh chứng kiểm thử V2

- Chạy đủ 00–23 trong hai thư mục riêng. Phiên bản nghiên cứu `2f6e339e27e59af4` dùng doanh thu Rossmann và lượng bán mô phỏng. Phiên bản demo `c4bc9439ddc4df10` dùng nguồn mô phỏng cho cửa hàng 9001–9020.
- Kiểm tra API qua HTTP trên máy và 7 màn hình bằng Streamlit AppTest cho cả hai gói. Bao gồm dự báo 1 và 14 ngày, thay đổi mức đầu tư, mô phỏng đơn hàng và ba chế độ giám sát.
- Kiểm tra phân công 24 notebook, 13 nhánh nền tảng và ghi chú thuyết trình của 15 slide trong `tests/test_responsibilities.py`. Kiểm tra cấu trúc PPTX và các trang PDF sau khi biên dịch.
- Xem [nhật ký triển khai](deployment.md) khi cần xác minh Docker, Nginx và URL bên ngoài. Việc diễn tập trên PowerPoint và xác nhận đóng góp thực tế do nhóm thực hiện.
