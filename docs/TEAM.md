# Phân công nhóm FMCG theo 5 vai trò

Đây là phương án bàn giao theo đề. TV1–TV5 là mã tạm để gắn tên khi chốt nhóm. Mỗi notebook, slide và nhánh kỹ thuật có một người chủ trì. Các nhánh đã tích hợp ghi lại quá trình xây dựng bản tham khảo có hỗ trợ AI. Không dùng lịch sử đó làm bằng chứng đóng góp cá nhân.

| Thành viên | Vai trò | Nhánh làm việc | Notebook | Slide | Người kiểm tra |
|---|---|---|---|---|---|
| TV1 | Data Engineer | `codex/role-data-engineer` | 02, 03, 06, 13 | 4, 5, 7 | TV4 |
| TV2 | Data Analyst | `codex/role-data-analyst` | 01, 04, 05, 15 | 1–3, 6, 15 | TV1 |
| TV3 | ML Engineer — Modeling | `codex/role-ml-modeling` | 07, 09, 10 | 8, 11 | TV4 |
| TV4 | ML Engineer — Evaluation | `codex/role-ml-evaluation` | 08, 11, 12, 14 | 9, 10, 12 | TV2 |
| TV5 | MLOps Lead | `codex/role-mlops` | 00, 16, 17 | 13, 14 và demo | TV3 |

## 1. Chuẩn bị và nhận việc

Xem [nền tảng cần chuẩn bị theo vai trò](PLATFORMS.md) và mở worktree của bản BA. Mỗi người kiểm tra nhánh hiện tại và chỉ chuyển nhánh khi thư mục làm việc sạch. Ví dụ cho TV3 trên máy local đã có đủ năm nhánh.

```powershell
git status --short --branch
git switch codex/role-ml-modeling
uv sync --frozen
uv run python tools/check_role.py TV3 --list
uv run python tools/check_role.py TV3
```

Lệnh cuối chạy kiểm thử theo vai trò. Thay TV3 bằng mã của mình. Nếu dùng nhiều máy, chỉ chuyển nhánh sau khi có bản sao Git đã được nhóm chia sẻ hợp lệ. Mỗi người dùng dữ liệu Rossmann riêng với quyền truy cập phù hợp. Các notebook chạy theo thứ tự 00–17 ở lần đầu để tạo đủ đầu vào.

## 2. Nhiệm vụ, đầu ra và điều kiện bàn giao

### TV1 · Data Engineer

- Phụ trách lấy dữ liệu, kiểm tra khóa và chọn 5 cửa hàng mỗi loại. Viết logic sinh hai nhóm hàng, lịch giảm giá, thời gian giao, thời tiết mô phỏng, tồn kho và hạn dùng. Ghi tên, kiểu, đơn vị, miền giá trị và giả định của từng trường vào [data dictionary](data-dictionary.md).
- Duy trì `collection.py`, `simulation.py`, `reference_stock.py`, `cleaning.py` và phần sổ kho trong `inventory.py`. Các module phân tích ở `src/fmcg/`.
- Bàn giao `generated_panel.parquet` cho TV2 và `cleaned_panel.parquet` cho TV3, TV4. Sau bước hiệu chỉnh của TV4, tái hiện sổ kho FEFO theo ngày cho TV2.
- TV4 kiểm tra tổng doanh thu, khóa duy nhất, khoảng trống 184 ngày, cân bằng nhập–xuất–hủy và cách loại nhãn thiếu. TV1 viết chương 2, mục 4.1 và mục 6.2–6.3 về vận hành kho và chi phí.

### TV2 · Data Analyst

- Xác định câu hỏi đặt hàng và [KPI](kpi-dictionary.md). Phân tích xu hướng, STL chu kỳ 7 ngày, ACF/PACF, các đỉnh bất thường, ABC–XYZ, ngày lễ và khuyến mãi trên kỳ phát triển.
- Duy trì `eda.py`, `eda_plots.py`, phần biểu đồ và phân tích tác động của `policy.py`. Phối hợp TV5 kiểm tra cách trình bày dashboard. Giải thích các cửa hàng có kết quả trái chiều khi tăng tồn an toàn.
- Bàn giao danh sách đặc trưng có căn cứ cho TV3. Tổng hợp bảng khuyến nghị 40 chuỗi và luận cứ thử nghiệm theo cửa hàng từ kết quả TV4 đã khóa.
- TV1 đối chiếu biểu đồ với sổ kho và nguồn. TV2 biên tập báo cáo, viết tóm tắt, chương 1, 3, 8 và tổng hợp slide. TV2 chủ biên chương 6, diễn giải kết quả 6.5–6.8. Kiểm tra chi phí, lượng thiếu, hàng hết hạn và tỷ lệ tuần đủ hàng trước khi đề xuất triển khai.

### TV3 · ML Engineer — Modeling

- Viết `features.py`, `selection.py` và `inference.py`. Tạo lag, rolling, biến lịch, mã hóa và chuẩn hóa theo tập train. Làm baseline tuần, trung bình trượt, Holt–Winters và 16 cấu hình LightGBM.
- Nhận lịch đánh giá đã khóa từ TV4. Gửi dự báo từng fold, cấu hình được chọn, mô hình, encoder và ví dụ đầu vào cho TV4 và TV5. Phối hợp TV1 khi thay công thức đặt hàng.
- TV4 thay đổi nhãn sau ngày chốt để thử rò rỉ, đối chiếu bộ dự báo cùng ngày, cùng chuỗi, đủ 14 horizon. TV3 viết mục 4.2, 5.1 và ví dụ tính đơn đặt hàng ở 6.1.

### TV4 · ML Engineer — Evaluation

- Chốt bốn mốc rolling-origin trước khi TV3 chọn mô hình. Tách kỳ calibration, 16 tuần chọn chính sách và 8 tuần kiểm tra. Kiểm tra MAE, RMSE, MAPE, WAPE, bias, độ phủ và độ rộng khoảng dự báo.
- Duy trì `evaluation.py`, `interpret.py` và phần chấm điểm, chọn chính sách của `policy.py`. Tính riêng khoảng dự báo ngày 90% và đệm P95 sai số tích lũy. So sánh 30 tổ hợp cùng trạng thái đầu kỳ và kiểm tra đối chứng giữ nguyên đệm.
- Bàn giao `test_metrics.csv`, `safety_stock.csv`, `policies.csv`, `choices.csv`, `pilot.json` cho TV2 và TV5. TV2 kiểm tra mẫu số, chi phí và kết luận kinh doanh. TV4 viết mục 4.3, 5.2–5.4, 6.4 và phương pháp kiểm định ở 6.5–6.7.

### TV5 · MLOps Lead

- Duy trì môi trường Python, FastAPI, Streamlit, Docker, Nginx và `monitoring.py`. Đảm bảo API suy luận từ đúng phiên bản mô hình và dashboard khớp số liệu đã kiểm tra.
- Lưu sổ dự báo theo phiên bản, tách thời điểm nhận nhãn, theo dõi sai số 14 ngày, PSI và cảnh báo. Mô phỏng nhu cầu tăng 1.000 đơn vị. Ghi quy trình điều tra, huấn luyện lại và rollback.
- TV3 kiểm tra API 1 và 14 ngày ra cùng lượng đặt, ngày thiếu thông tin bị từ chối đúng, dashboard đủ 5 trang. TV5 viết chương 7 và phụ lục, chuẩn bị [demo](DEMO.md), [triển khai](deployment.md) và bằng chứng đường dẫn hoạt động khi xuất bản được phép.

## 3. Bản đồ các nhánh đã tích hợp

Các số dưới đây là tiền tố sau `codex/`. Nhánh 06 và 09 có phần việc giao nhau nên chia quyền sửa theo file hoặc hàm, tránh hai người cùng sửa một notebook.

| Nhánh | Chủ trì | Bàn giao hoặc phối hợp |
|---|---|---|
| 01-foundation | TV5 | TV1 kiểm tra đường dẫn và môi trường |
| 02-business-data | TV1 | TV2 viết notebook 01, chốt KPI |
| 03-synthetic-data | TV1 | TV2 kiểm tra phân phối, TV4 kiểm tra giả định |
| 04-eda | TV2 | TV3 nhận kết luận về mùa vụ và lag |
| 05-data-cleaning | TV1 | TV4 kiểm tra nhãn đánh giá |
| 06-feature-engineering | TV3 | TV4 chốt các fold trong notebook 08 |
| 07-forecasting | TV3 | TV4 so sánh trên cùng khóa dự báo |
| 08-model-evaluation | TV4 | TV3 xuất model, TV5 kiểm tra phiên bản |
| 09-inventory-optimization | TV2 | TV1 làm sổ kho 13, TV4 chấm 14, TV2 giải thích 15 |
| 10-api | TV5 | TV3 đối chiếu dự báo |
| 11-dashboard | TV5 | TV2 duyệt biểu đồ và KPI |
| 12-monitoring-deployment | TV5 | TV4 kiểm tra cảnh báo |
| 13-report-release | TV2 | Mỗi người kiểm tra phần mình viết, TV5 kiểm tra demo |

## 4. Quy trình review

1. Sau khi nhận dữ liệu hoặc mô hình, kiểm tra phiên bản và chạy notebook phụ thuộc. Kiểm tra nhiệm vụ bằng `uv run python tools/check_role.py TV1` với mã phù hợp.
2. Chỉ commit tệp thuộc phần việc của mình. Chuyển cho người kiểm tra mã commit, kết quả test, thay đổi KPI và giới hạn còn lại. Để trống tên người thực hiện cho đến khi có đóng góp thực.
3. Khi tích hợp thay đổi mới, cập nhật nhánh công việc từ `codex/ba-main`, giải quyết xung đột và chạy lại kiểm thử liên quan. Người tích hợp merge bằng `--no-ff` vào `codex/ba-main` sau khi review.
4. Đối chiếu [tiến độ](PROGRESS.md) và [checklist nộp bài](SUBMISSION.md). Repo hiện làm local. Không đẩy dữ liệu thô hoặc gói phát hành riêng tư lên GitHub công khai.

Nếu tự làm, giữ đủ 5 vai trò, đi theo thứ tự notebook 00–17. Tách lượt xây dựng khỏi lượt kiểm tra và ghi rõ phần tự kiểm tra khi chưa có người duyệt độc lập.

Nếu nhóm có 4 người, TV3 có thể kiêm vai trò TV5. Khi đó TV4 kiểm tra chéo phần MLOps để người làm không tự duyệt.
