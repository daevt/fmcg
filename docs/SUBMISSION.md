# Đối chiếu bài nộp Business Analytics

Bảng dưới ghi nhận minh chứng trong bản tham khảo. Kết quả nghiên cứu dựa trên doanh thu Rossmann. Số đơn vị bán theo nhóm, tồn kho, thời gian giao và chi phí đều được mô phỏng. Bản demo dùng đầu vào độc lập, nên chỉ số và mã cửa hàng sẽ khác báo cáo.

| Yêu cầu | Chủ trì | Minh chứng | Phạm vi kiểm tra |
|---|---|---|---|
| M1. Bài toán và KPI | TV2 | [Câu hỏi kinh doanh](business-understanding.md), [KPI](kpi-dictionary.md), 01 | 20 cửa hàng × 2 nhóm hạn dùng |
| M1. Nguồn, trường tự sinh và lịch nhận dữ liệu | TV1 | 02–03, 18, [từ điển dữ liệu](data-dictionary.md) | Tách nguồn nghiên cứu và demo |
| M2. EDA, chu kỳ, tự tương quan, ngoại lệ và so sánh | TV2 | 04–05, chương 3 | Kỳ phát triển |
| M3. Làm sạch và đối soát | TV1 | 06, [nhật ký quyết định](cleaning-decisions.md) | Kiểm tra trước và sau xử lý |
| M4. Đặc trưng và lịch chia tập | TV3, TV4 | 07–08, kiểm thử thay nhãn tương lai | Chốt dữ liệu theo thời điểm dự báo |
| M5. Dự báo, đánh giá và độ bất định | TV3, TV4 | 09–12, 20, sai số, độ phủ, độ rộng khoảng và đệm tồn kho | So sánh trên cùng khóa dự báo |
| M6. API và dashboard | TV5 | 16, [API](api.md), [dashboard](dashboard.md) | HTTP nội bộ, 8 màn hình, xuất đơn tuần và nhập doanh số CSV cho cả hai gói |
| M6. Triển khai miễn phí | TV5 | [Quy trình và trạng thái triển khai](deployment.md) | Xác minh riêng trên URL bên ngoài với dữ liệu mô phỏng |
| M7. Giám sát và huấn luyện lại | TV5, TV3 | 17–19, 23, [hướng dẫn](monitoring.md) | Phát lại lịch sử, nhãn trễ, cú sốc, quyết định giữ hoặc đề nghị thay mô hình |
| M8. Khuyến nghị và chọn nơi thử nghiệm | TV2, TV4, TV1 | 13–15, 21–22, [phân tích V2](V2.md) | So sánh chính sách, chi phí, lượng thiếu, hàng hết hạn và ROI |
| M8. Báo cáo và trình bày | TV2, TV5 | [PDF](../reports/FMCG.pdf), [PPTX](../reports/FMCG.pptx), [Beamer](../reports/FMCG_Beamer.pdf), [ghi chú](../reports/FMCG_Presenter.pdf), [kịch bản](DEMO.md) | Cần diễn tập với phần mềm trình chiếu |
| Mã nguồn và đóng góp | Cả nhóm | [Phân công](TEAM.md), [lịch sử kỹ thuật](PROGRESS.md) | Xác nhận đóng góp và quyền xem mã nguồn theo yêu cầu môn học |

## Bộ tài liệu Sprint 7

- Mở [danh sách liên kết](LINKS.md), [notebook 23 đã chạy](../reports/Monitoring.ipynb) và [câu hỏi bảo vệ](DEFENSE.md). Notebook 17 dùng mô hình ban đầu, notebook 20 hiệu chỉnh khoảng dự báo và notebook 23 xác minh phiên bản cuối.
- Chạy `uv run --locked python -m tools.submission` để tạo `artifacts/FMCG-reference.zip` từ sáu tài liệu đã duyệt. Kiểm tra tệp SHA256.json sau khi giải nén. Tên và MSSV chỉ có trong bản lớp lưu riêng trên máy.
- Dùng bản có danh sách thành viên để nộp qua kênh riêng của lớp. Gửi đúng đường dẫn nhánh nghiên cứu và thử mở bằng tài khoản được cấp quyền. Trang gốc của kho có thể mở nhánh demo.

## Kiểm tra trước khi nộp

1. Điền tên, MSSV và đóng góp thực tế vào hồ sơ nhóm. Đề yêu cầu thành viên tự viết mã. Nêu rõ phạm vi dùng bản tham khảo có AI hỗ trợ và xác nhận những phần từng thành viên đã tự thực hiện.
2. Kiểm tra nguồn, điều kiện chia sẻ dữ liệu và quyền truy cập của giảng viên. Nộp liên kết [role/ba-main](https://github.com/daevt/fmcg/tree/role/ba-main) cho mã phân tích, 24 notebook, báo cáo và slide. Nhánh `role/demo` phục vụ Render. Cả hai nằm trong kho riêng tư `daevt/fmcg`.
3. Đối chiếu `model_manifest.json` của lần chạy nghiên cứu với kết quả trong PDF và slide. Giải thích rõ chênh lệch giữa chính sách theo nhóm ở 15 và theo cửa hàng ở 21. Ghi giả định phí triển khai và giao nhanh khi trình bày ROI.
4. Xuất bản demo tổng hợp vào thư mục mới theo [hướng dẫn](deployment.md). Chạy kiểm thử trên chính gói xuất, kiểm tra 8 màn hình và thử mở video dự phòng khi ngắt mạng.
5. Trước buổi trình bày, mở lại URL trong phụ lục từ trình duyệt chưa đăng nhập, kiểm tra `/api/health`, dự báo, thao tác trên giao diện và giám sát. Ghi lại thời điểm, phiên bản, commit demo và mã băm gói trong [nhật ký triển khai](deployment.md).
6. Diễn tập với slide, chuẩn bị gói chạy nội bộ khi mất mạng và đối chiếu từng người thuyết trình với ghi chú slide. Chỉ mô tả kết quả kinh doanh trong phạm vi thử nghiệm mô phỏng.
