# Nền tảng cần chuẩn bị

Chỉ cần một máy để chạy lần lượt 5 vai trò. Mở worktree BA và chọn `role/ba-main` để chạy bản tích hợp. Xem [phân công](TEAM.md) khi sửa theo từng vai trò.

| Ai | Công cụ và quyền truy cập | Kiểm tra |
|---|---|---|
| Cả nhóm | Git, [uv](https://docs.astral.sh/uv/), Python 3.12. Dùng VS Code với Python và Jupyter hoặc JupyterLab để mở notebook | Đồng bộ `uv.lock`, chọn kernel trong `.venv` và chạy 00 |
| TV1 | Quyền đọc [Rossmann Store Sales](https://www.kaggle.com/competitions/rossmann-store-sales/data) cho nghiên cứu. Demo dùng bộ sinh `fmcg.demo_source` | 02 xác minh nguồn, 03 và 06 đối soát dữ liệu, 13 và 18 kiểm tra tồn kho và thời điểm quan sát |
| TV2 | Jupyter, Matplotlib, Seaborn, statsmodels, trình đọc PDF và PowerPoint hoặc phần mềm tương thích | Kiểm tra STL, 40 chuỗi, điểm hòa vốn ở 22, số liệu PDF và ghi chú slide |
| TV3 | LightGBM chạy trên CPU, scikit-learn và bộ biến đổi đặc trưng | 09–10 xuất dự báo và cấu hình, 19 lưu mô hình ứng viên riêng |
| TV4 | SciPy với `scipy.optimize.milp`, pytest và dự báo đã khóa từ TV3 | Kiểm tra 08 trước khi huấn luyện, 11–12 và 20 cho sai số và khoảng dự báo, 14 và 21 cho chính sách |
| TV5 | FastAPI, Uvicorn, Streamlit và trình duyệt. Dùng Docker với Linux containers khi kiểm tra Nginx và image | 16, 17 và 23 kiểm tra API và giám sát. Chạy thử 8 màn hình từ từng gói riêng |

Các thư viện Python nằm trong môi trường chung do `uv` quản lý. Máy chạy notebook và bản ứng dụng nội bộ có thể hoạt động độc lập với GitHub, Render và Docker sau khi cài đủ gói và chuẩn bị đầu vào.

## 1. Chuẩn bị máy

Mở PowerShell tại thư mục gốc bản BA.

```powershell
git status --short --branch
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.cache/uv'
uv sync --frozen
uv run python --version
uv run python tools/check_role.py TV1 --list
```

Thay TV1 bằng mã phù hợp. Bỏ `--list` để chạy kiểm thử riêng. Chọn một trong hai nguồn bên dưới. Dùng cửa sổ PowerShell mới khi chuyển nguồn để tránh dùng lại biến môi trường của lần chạy trước.

## 2. Bản nghiên cứu

Đặt `train.csv` và `store.csv` tại `data/raw` hoặc trỏ `FMCG_RAW` đến thư mục có hai tệp. Máy đã có `local.yaml` với khóa `raw` có thể dùng đường dẫn đó. Dữ liệu gốc, kết quả notebook và gói đóng riêng được lưu tại máy.

```powershell
uv run python tools/run_notebooks.py 0 23
uv run pytest -q
uv run python deploy/prepare.py
uv run python tools/demo.py --check --bundle
```

Mặc định, bản notebook đã chạy nằm ở `artifacts/executed`. Muốn tách lần chạy mới, đặt `FMCG_ARTIFACTS` thành đường dẫn tuyệt đối riêng trước bước đầu và giữ nguyên đến khi đóng gói. Sau khi thay cách sinh dữ liệu ở 03, chạy lại `uv run python tools/run_notebooks.py 3 23` và đóng gói lại.

## 3. Bản demo mô phỏng

Bộ sinh tạo dữ liệu riêng cho cửa hàng 9001–9020. Chạy lại toàn bộ quy trình để có mô hình và kết quả riêng. Mở PowerShell mới ở cùng thư mục dự án.

```powershell
uv run python -m fmcg.demo_source
$env:FMCG_RAW = Join-Path (Get-Location) '.cache/demo-source'
$env:FMCG_ARTIFACTS = Join-Path (Get-Location) 'artifacts/public'
uv run python tools/run_notebooks.py 0 23
uv run python deploy/prepare.py --demo
uv run python tools/demo.py --check --demo
```

Khi triển khai, dùng `uv run python -m deploy.export_demo .release/demo-export` với tên thư mục đích chưa tồn tại. TV5 cần quyền truy cập kho riêng tư `daevt/fmcg` và Render trong Dat's workspace. Chỉ dùng nội dung thư mục xuất cho nhánh `role/demo`. Lưu nghiên cứu trên nhánh `role/ba-main` trong cùng kho riêng tư. Xem [triển khai](deployment.md) để kiểm tra Docker, đường dẫn bên ngoài và khả năng truy cập từ trình duyệt chưa đăng nhập.

## 4. Trước buổi trình bày

- Chạy `uv run python tools/demo.py --bundle` cho nghiên cứu hoặc `uv run python tools/demo.py --demo` cho mô phỏng. Mở [dashboard](http://127.0.0.1:8501) và [API](http://127.0.0.1:8000/api/docs). Nếu trùng cổng, thêm `--api 18049 --ui 18549`. Dừng bằng Ctrl+C.
- Đối chiếu phiên bản mô hình với [hướng dẫn V2](V2.md) và chọn đúng số liệu cho [kịch bản demo](DEMO.md). Mở [Beamer](../reports/FMCG_Beamer.pdf) khi trình bày và dùng [bản có ghi chú](../reports/FMCG_Presenter.pdf) khi diễn tập. Giữ PDF báo cáo và PPTX trong `reports` để nộp. Để dựng lại hai bản Beamer, dùng TeX Live và `latexmk` theo README. Khi cần dựng lại tài liệu, xem [README](../README.md) để chuẩn bị Tectonic cho PDF, Node.js và `@oai/artifact-tool` cho slide.
