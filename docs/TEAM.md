# Phân công 5 vai trò cho dự án FMCG

TV1–TV5 là mã phân công đề xuất. Nếu tự thực hiện, dùng từng mã để tách phần xây dựng và phần kiểm tra. Ghi rõ phần tự kiểm tra khi chưa có người duyệt độc lập. Nhóm bốn người có thể để TV3 kiêm TV5 và giao TV4 kiểm tra chéo MLOps.

[Bảng cấu hình](../config/roles.yaml) phân công đủ 24 notebook, 15 slide, 13 nhánh nền tảng và các bộ kiểm thử. Lịch sử Git của bản tham khảo có AI hỗ trợ chỉ ghi nhận các mốc kỹ thuật. Khi nộp bài, ghi tên và đóng góp thực tế của từng người.

| Mã | Vai trò | Nhánh làm việc | Notebook | Slide | Kiểm tra chéo |
|---|---|---|---|---|---|
| TV1 | Data Engineer | `role/data-engineer` | 02, 03, 06, 13, 18 | 4, 5, 7 | TV4 |
| TV2 | Data Analyst | `role/data-analyst` | 01, 04, 05, 15, 22 | 1–3, 6, 15 | TV1 |
| TV3 | ML Engineer — Modeling | `role/ml-modeling` | 07, 09, 10, 19 | 8, 11 | TV4 |
| TV4 | ML Engineer — Evaluation | `role/ml-evaluation` | 08, 11, 12, 14, 20, 21 | 9, 10, 12 | TV2 |
| TV5 | MLOps Lead | `role/mlops` | 00, 16, 17, 23 | 13, 14 và demo | TV3 |

## 1. Thứ tự thực hiện

- Chuẩn bị [môi trường](PLATFORMS.md) và chạy 00–23 theo thứ tự trên `role/ba-main` để có đủ đầu vào. Nhánh cũ của một vai trò có thể dừng ở mốc bàn giao trước đó.
- Phần nâng cấp theo thứ tự TV1 → TV3 → TV4 → TV2 → TV5. TV1 chốt lịch nhận nhãn. TV3 huấn luyện mô hình ứng viên. TV4 đánh giá khoảng dự báo và chốt chính sách. TV2 tính hiệu quả đầu tư. TV5 kiểm tra toàn bộ ứng dụng. Xem [lịch sử kiểm thử](PROGRESS.md) và [hướng dẫn V2](V2.md).
- Mỗi lần bàn giao cần ghi mã commit, phiên bản dữ liệu hoặc mô hình, kết quả kiểm thử, thay đổi KPI và giới hạn còn lại.

## 2. Đầu ra và điều kiện nghiệm thu

### TV1 · Data Engineer

- Chọn 5 cửa hàng mỗi loại. Từ doanh thu cửa hàng, mô phỏng hai nhóm hạn dùng, lượng bán, khuyến mãi và điều kiện giao hàng. Ghi rõ nguồn, đơn vị và giả định trong [từ điển dữ liệu](data-dictionary.md).
- Bàn giao `generated_panel.parquet` cho TV2, `cleaned_panel.parquet` cho TV3 và TV4. Đối soát sổ kho FEFO, thời điểm nhận nhãn và lịch giao nhanh ở 13, 18. Bàn giao `arrival_calendar.csv` và nguồn demo độc lập cho TV5.
- TV4 kiểm tra khóa duy nhất, ngày thiếu, cân bằng nhập–xuất–hủy, nhãn chưa công bố và giới hạn giao nhanh tối thiểu một ngày. TV1 viết chương 2, mục 4.1 và 6.2–6.3.

### TV2 · Data Analyst

- Chốt [KPI](kpi-dictionary.md), phân tích STL chu kỳ 7 ngày, ACF/PACF, ngoại lệ, ABC–XYZ và tác động của khuyến mãi trên kỳ phát triển. Bàn giao căn cứ chọn đặc trưng cho TV3.
- So sánh chi phí, lượng thiếu, hàng hết hạn và tỷ lệ chu kỳ đủ hàng của 40 chuỗi. Tách kết quả theo nhóm ở 15 khỏi phương án theo cửa hàng ở 22. Bàn giao `finance.csv`, `financial_totals.csv` và `financial_pilot.json`.
- TV1 đối chiếu với sổ kho và kiểm tra chi phí triển khai, phụ phí giao nhanh và điểm hòa vốn. TV2 viết tóm tắt, chương 1, 3, 8, biên tập chương 6, diễn giải 6.5–6.8 và tổng hợp slide.

### TV3 · ML Engineer — Modeling

- Tạo biến trễ, thống kê cuộn, biến lịch và phép biến đổi theo tập huấn luyện. So sánh dự báo theo tuần, trung bình trượt, Holt–Winters và 16 cấu hình LightGBM trên lịch do TV4 chốt.
- Bàn giao mô hình, bộ biến đổi và ví dụ đầu vào. Ở 19, huấn luyện ứng viên bằng nhãn đã có tại ngày chốt, lưu riêng trong `challengers/` và xuất `model_comparison.json`.
- TV4 kiểm tra rò rỉ dữ liệu, so sánh cùng khóa dự báo và chu kỳ tồn kho, xác nhận quyết định giữ hoặc đề nghị thay mô hình. TV3 viết mục 4.2, 5.1 và 6.1.

### TV4 · ML Engineer — Evaluation

- Chốt 4 mốc rolling-origin, kỳ hiệu chỉnh, 16 tuần chọn chính sách và 8 tuần kiểm tra. Đối chiếu MAE, RMSE, MAPE, WAPE, bias, độ phủ và độ rộng khoảng dự báo. Tách khoảng dự báo ngày 90% khỏi đệm P95 sai số tích lũy.
- So sánh phương pháp hiệu chỉnh ở 20. Chọn chính sách kho bằng quy hoạch tuyến tính nguyên hỗn hợp ở 21. Bàn giao `interval_selection.csv`, `store_solver.csv`, `store_choices.csv`, `store_evaluation.csv` và `store_bootstrap.csv`.
- TV2 kiểm tra mẫu số, trạng thái khả thi của ràng buộc và chênh lệch chi phí trên cùng kỳ. TV4 viết mục 4.3, 5.2–5.4, 6.4 và phương pháp ở 6.5–6.7.

### TV5 · MLOps Lead

- Duy trì môi trường Python, FastAPI, Streamlit, Docker và Nginx. Kiểm tra phiên bản mô hình, sổ dự báo, thời điểm nhận nhãn, sai số 14 ngày, PSI và cảnh báo. Tái hiện ba chế độ bình thường, nhãn trễ và cú sốc.
- Bàn giao [hướng dẫn giám sát](monitoring.md), [kịch bản trình diễn](DEMO.md) và [quy trình triển khai](deployment.md). Xuất riêng gói nghiên cứu và gói demo. Ghi cách quay lại bản đã duyệt khi kiểm tra thất bại.
- TV3 kiểm tra API 1 và 14 ngày sinh cùng lượng đặt, yêu cầu sai bị từ chối, đủ 8 màn hình nội bộ và kết quả ứng viên được ẩn trước ngày chấm. TV5 viết chương 7 và phụ lục tái lập.

## 3. Làm việc theo nhánh

Ví dụ cho TV3 khi thư mục làm việc sạch và nhánh của vai trò đã được tích hợp lần trước. Nếu `--ff-only` báo phân kỳ, kiểm tra lịch sử hai nhánh trước khi tiếp tục.

```powershell
git status --short --branch
git switch role/ml-modeling
git merge --ff-only role/ba-main
uv sync --frozen
uv run python tools/check_role.py TV3 --list
```

Sau khi sửa, chạy `uv run python tools/check_role.py TV3` và các notebook phụ thuộc. Chỉ commit tệp thuộc phần việc vừa kiểm tra. Sau khi duyệt thay đổi, người tích hợp thực hiện các lệnh sau.

```powershell
git switch role/ba-main
git merge --no-ff role/ml-modeling
uv run pytest -q
git status --short --branch
```

Đối chiếu [checklist nộp bài](SUBMISSION.md) trước khi đánh dấu bản phát hành. Kho riêng tư `daevt/fmcg` chứa nhánh tích hợp `role/ba-main`, 5 nhánh theo vai trò và 13 mốc kỹ thuật. Render chạy từ `role/demo` với dữ liệu mô phỏng độc lập. Không merge lịch sử nghiên cứu vào nhánh demo.
