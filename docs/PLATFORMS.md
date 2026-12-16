# Chuẩn bị môi trường theo vai trò

Có thể dùng một máy để làm lần lượt cả năm vai trò. Chọn nhánh tương ứng trong [bảng phân công](TEAM.md) khi bắt đầu sửa. Dùng `codex/ba-main` để chạy bản đã tích hợp.

| Ai chuẩn bị | Nền tảng và quyền truy cập | Kiểm tra trước khi bàn giao |
|---|---|---|
| Cả nhóm | Git, [uv](https://docs.astral.sh/uv/), Python 3.12, VS Code với Python và Jupyter hoặc JupyterLab | Mở đúng worktree, đồng bộ theo `uv.lock`, chọn kernel trong `.venv`. Chạy notebook 00. |
| TV1 | [Kaggle Rossmann Store Sales](https://www.kaggle.com/competitions/rossmann-store-sales/data), quyền đọc hai tệp gốc | Đặt `train.csv`, `store.csv` trong `data/raw` hoặc cấu hình `FMCG_RAW`. Notebook 02 xác nhận nguồn, mã cửa hàng và ngày. Đối chiếu từ điển dữ liệu sau 03 và 06. |
| TV2 | Jupyter, Matplotlib, Seaborn, statsmodels và trình đọc PDF. Tectonic nếu biên dịch báo cáo. PowerPoint hoặc phần mềm tương thích để diễn tập | Mở biểu đồ STL và kết quả 40 chuỗi. Biên dịch lại báo cáo sau khi khóa dữ liệu. Kiểm tra ghi chú người thuyết trình trên slide. |
| TV3 | Python trong môi trường chung, LightGBM trên CPU và scikit-learn | Notebook 09–10 phải xuất dự báo và cấu hình đã chọn. Kiểm tra cả mô hình cơ sở lẫn mô hình học máy. |
| TV4 | Jupyter, pytest và quyền đọc dự báo đã khóa của TV3 | Kiểm tra bốn mốc đánh giá ở 08 trước khi huấn luyện, sau đó kiểm tra sai số, độ phủ ở 11–12 và chính sách ở 14. |
| TV5 | FastAPI, Uvicorn, Streamlit và trình duyệt trên máy chạy thử. Docker với Linux containers khi kiểm tra image tích hợp Nginx | Kiểm tra API, năm màn hình và dữ liệu giám sát. Chạy gói riêng bằng `tools/demo.py --check --bundle` sau khi đóng gói. |

## Lần chạy đầu trên máy khác

Mở PowerShell tại thư mục gốc của bản BA. Cấu hình nguồn trước khi chạy notebook. Không đưa khóa truy cập, dữ liệu gốc hay đường dẫn riêng của máy vào Git.

```powershell
git status --short --branch
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.cache/uv'
uv sync --frozen
uv run python --version
uv run python tools/check_role.py TV1 --list
uv run python tools/run_notebooks.py 0 17
uv run python deploy/prepare.py
uv run python tools/demo.py --check --bundle
```

Có thể thay TV1 bằng TV2–TV5. Bỏ `--list` để chạy bộ kiểm thử của vai trò đó. Notebook đã thực thi nằm trong `artifacts/executed`. Khi chỉnh một bước, chạy lại các bước phụ thuộc trước khi tổng hợp kết quả. Ví dụ sau khi thay cách sinh dữ liệu ở 03, chạy `uv run python tools/run_notebooks.py 3 17` rồi đóng gói lại.

## Trước buổi trình bày

- Mở [kịch bản demo](DEMO.md) và chạy `uv run python tools/demo.py`. Kiểm tra cổng 8000 và 8501. Nếu trùng, dùng `--api 18049 --ui 18549`. Dừng bằng Ctrl+C.
- Mở PDF và PPTX có sẵn trong `reports`. Xem mục Rebuild the deliverables trong [README](../README.md) nếu cần tạo lại. Bộ tạo slide dùng Node.js và thư viện `@oai/artifact-tool` của môi trường tạo tài liệu, tách biệt với các gói Python của dự án. Có thể chỉnh trực tiếp bản PPTX trong PowerPoint.
- Khi nhóm quyết định xuất bản, TV5 chuẩn bị tài khoản GitHub, kho image riêng và tài khoản dịch vụ cloud phù hợp. Kiểm tra quyền chia sẻ dữ liệu dẫn xuất, giới hạn tài nguyên và chi phí trước khi triển khai. Thực hiện [quy trình triển khai](deployment.md) rồi kiểm thử URL từ trình duyệt chưa đăng nhập. Bản local chưa cung cấp URL công khai.
