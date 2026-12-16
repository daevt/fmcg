# Đối chiếu bài nộp Business Analytics

Bảng này ghi nhận minh chứng của bản tham khảo local. Kết quả từ kịch bản mô phỏng không phải doanh thu hay lợi nhuận thực tế của Rossmann.

| Yêu cầu | Người chủ trì | Minh chứng | Mức hoàn thành |
|---|---|---|---|
| M1. Câu hỏi kinh doanh và KPI | TV2 | [Business case](business-understanding.md), [KPI](kpi-dictionary.md), notebook 01 | Local |
| M1. Nguồn và trường tự sinh | TV1 | Notebook 02–03, [data dictionary](data-dictionary.md), cấu hình mô phỏng | Local |
| M2. EDA, chu kỳ, tự tương quan, ngoại lệ, so sánh | TV2 | Notebook 04–05, chương 3 | Local |
| M3. Làm sạch và đối soát trước/sau | TV1 | Notebook 06, [nhật ký quyết định](cleaning-decisions.md) | Local |
| M4. Đặc trưng và mốc thời gian | TV3, TV4 | Notebook 07–08, kiểm thử thay nhãn tương lai | Local |
| M5. Dự báo, kiểm định và độ bất định | TV3, TV4 | Notebook 09–12, bảng MAE/RMSE/MAPE, khoảng dự báo và tồn an toàn | Local |
| M6. API và dashboard | TV5 | Notebook 16, [API](api.md), [dashboard](dashboard.md), thử gói đóng riêng | Local |
| M6. Triển khai cloud miễn phí | TV5 | [Quy trình triển khai](deployment.md), kiểm tra truy cập ẩn danh | Chưa đưa lên cloud |
| M7. Theo dõi và huấn luyện lại | TV5 | [Notebook 17](../notebooks/17_model_monitoring.ipynb), [hướng dẫn](monitoring.md), tab giám sát | Local |
| M8. Khuyến nghị theo cửa hàng | TV2, TV4 | Notebook 13–15, 40 dòng trong `artifacts/recommendations.csv` | Local |
| M8. PDF, PPTX và trình diễn | TV2, TV5 | [PDF](../reports/FMCG.pdf), [PPTX](../reports/FMCG.pptx), [kịch bản](DEMO.md) | Có bản local, chưa trình bày |
| Source code GitHub và tính nguyên gốc | Cả nhóm | Đối chiếu quy định môn học, ghi đóng góp thật, xác nhận quyền truy cập repo và dữ liệu | Chưa xuất bản |

## Khi chuẩn bị nộp

1. Điền tên, MSSV và phần việc đã làm vào hồ sơ nhóm. [Phân công](TEAM.md) là đề xuất. Đề yêu cầu thành viên tự viết code. Bản tham khảo có AI hỗ trợ cần được phân biệt rõ với mã do nhóm tự viết và kiểm chứng.
2. Xác nhận điều kiện của bộ dữ liệu trước khi chia sẻ. Chỉ đưa mã và những kết quả được phép lên repository GitHub dùng cho lớp.
3. Kiểm tra lại bộ đóng gói trong Docker, xuất bản ứng dụng theo cấu hình của nhóm và ghi link hoạt động. Kiểm thử dashboard, API và monitoring từ thiết bị không đăng nhập tài khoản hosting.
4. Sau khi kiểm tra link, thay ghi chú trạng thái local trong phụ lục báo cáo bằng thông tin triển khai đã xác minh. Chỉ gắn tag `ba-v1.0` sau khi hoàn tất các bước còn lại.
