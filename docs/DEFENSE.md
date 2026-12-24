# Diễn tập bảo vệ trong 5 phút

Mở [bản trình chiếu](../reports/FMCG_Beamer.pdf), [bản ghi chú](../reports/FMCG_Presenter.pdf) và [kịch bản thao tác](DEMO.md). Dùng bản nghiên cứu trên máy nếu muốn đối chiếu số trên slide. Mở [Render](https://fmcg-planning-demo.onrender.com/) trước khi bắt đầu và kiểm tra nhãn dữ liệu. Nếu mất mạng, dùng video đã lưu hoặc chuyển sang bản nội bộ.

| Mốc | Thao tác | Kết quả cần thấy |
|---|---|---|
| 0:00–0:45 | Nêu mục tiêu, dữ liệu và giới hạn quan sát | 20 cửa hàng, hai nhóm, mục tiêu 95% theo nhóm |
| 0:45–1:50 | Mở dự báo hàng dài hạn ngày 29/05, thay tồn kho | Xem [bảng đối chiếu](LINKS.md) để đọc đúng lượng đặt |
| 1:50–2:50 | Chọn ngân sách 10.000, phí 500, giao sớm miễn phí | Nghiên cứu chọn 8 cửa hàng, kiểm tra đạt 297/320 chu kỳ, lỗ 2.143,90 |
| 2:50–4:00 | Giám sát ngày 20/06 ở chân trời 7 ngày | Bình thường ổn định, trễ hai nhãn, cú sốc kích hoạt cảnh báo |
| 4:00–5:00 | Đối chiếu phí 250 và 500 ở chính sách theo cửa hàng | Nghiên cứu chuyển từ +423,62 sang −4.076,38. Giữ chính sách hiện tại |

## Câu hỏi phản biện

**Vì sao dùng Rossmann khi thiếu số lượng theo SKU?** Dữ liệu gốc ghi doanh thu theo cửa hàng. Nhóm phân bổ doanh thu cho hai nhóm hạn dùng rồi chia theo giá mô phỏng. Chỉ có thể kết luận trong phạm vi kịch bản. Xem A1–A2.

**Làm sao tránh nhìn trước tương lai?** Mỗi lần phát hành chỉ dùng lịch đã biết và lịch sử đến cuối ngày. Mã hóa, giá trị điền khuyết và thang đo được khớp trên phần huấn luyện. Các giai đoạn chọn mô hình, hiệu chỉnh, chọn chính sách và kiểm tra tách theo thời gian. Xem A3.

**Vì sao độ phủ 97,4% mà vẫn thiếu hàng?** Độ phủ đếm từng dự báo ngày mở cửa. Một tuần thiếu một đơn vị đã khiến cả chu kỳ không đạt. Nhu cầu cộng dồn và thời điểm giao quyết định lượng thiếu. Xem A4.

**Vì sao có ba kết quả 306, 296 và 297 trên 320?** Lần lượt là quy tắc chung theo nhóm, quy tắc theo cửa hàng và phương án ngân sách. Mức chung 306/320 vẫn che khuất nhóm dài hạn chỉ đạt 94,4%. Xem A5.

**Vì sao chưa mở rộng tại cửa hàng 733?** Lượng thiếu giảm 709 nhưng khoản tiết kiệm 496,16 chưa đủ bù phí 500. Cần xác nhận cả phụ phí giao sớm trước khi thử. Xem A6–A7.

**Cảnh báo có tự đổi mô hình không?** Sau ít nhất 7 quan sát trong 14 ngày, MAE phải vượt cả 10 và 1,25 lần mốc hiệu chỉnh trong hai ngày liên tiếp. Cảnh báo yêu cầu người phụ trách kiểm tra. Mô hình thử giảm MAE khoảng 1,7% trên 12.320 dự báo, dưới ngưỡng 5%. Xem [kết quả đã chạy](../reports/Monitoring.ipynb).

**Vì sao số trên web khác báo cáo?** Bản web dùng các cửa hàng 9001–9020 với dữ liệu tổng hợp độc lập. Cùng quy trình nhưng mô hình được huấn luyện riêng. Xem A8.

**Ai thực hiện từng phần?** Mỗi người trình bày thay đổi thực tế, chỉ ra tệp và giải thích cách tự kiểm tra. Phân công TV1–TV5 là đề xuất. Trình bày trung thực phần có AI hỗ trợ và đối chiếu quy định của lớp trước khi nộp.
