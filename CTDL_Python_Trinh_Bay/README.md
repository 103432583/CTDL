# CTDL · Drone Swarm MST bằng Python thuần

Bản chuyển từ CTDL C++/Streamlit sang Python 3.11 trở lên. Python chạy thuật toán, benchmark và máy chủ cục bộ. Trình duyệt dựng giao diện bằng HTML, CSS và JavaScript thuần. Các tệp chạy offline và không cần cài gói qua pip, npm hay bộ biên dịch C++.

## Chạy trên Windows

1. Giải nén ZIP và mở thư mục `CTDL_Python_Trinh_Bay`.
2. Mở `Chay_Trinh_Bay.bat` để trình bày với ba tab. Bạn cũng có thể chạy `py -3 app.py --presentation` trong PowerShell. Khi cần xem lại cả bốn tab, mở `Chay_CTDL.bat`.
3. Mở <http://127.0.0.1:8501> trong Chrome hoặc Edge. Giữ cửa sổ dòng lệnh khi dùng web. Nhấn `Ctrl+C` để dừng.

Nếu cổng 8501 đang dùng, chạy `py -3 app.py --presentation --port 8502` rồi mở <http://127.0.0.1:8502>. Nếu Windows nhận `python` thay cho `py`, dùng `python app.py`.

## Các tab

Chế độ trình bày hiển thị ba tab demo đầu tiên. Tab Thực nghiệm dùng để đọc biểu đồ và CSV khi cần giải thích hiệu năng. Bạn có thể mở lại tab này bằng chế độ đầy đủ.

| Tab | Thao tác |
|---|---|
| Mô phỏng 3D | Chọn đội hình, số drone, thuật toán, trọng số và seed. Chạy rồi xoay, phóng to hoặc rê chuột lên drone để xem thông tin. |
| Từng bước Binomial Heap | Chọn ví dụ chuẩn 6 drone. Bấm **Sinh vết thực thi** và dùng thanh bước. Bước 2 cho thấy cạnh D0–D1 được chọn và các khóa của D3, D4 được cập nhật. |
| Hợp nhất và sự cố | Chạy hai biểu mẫu độc lập. Mô phỏng hợp nhất so sánh hai heap. Mô phỏng sự cố hiển thị drone hỏng, cầu mới, số drone kết nối lại, thời gian và trọng số. |
| Thực nghiệm | Chọn dữ liệu C++ gốc hoặc dữ liệu Python, xem sáu nhóm biểu đồ và tải CSV. |

## Chạy thuật toán và kiểm tra từ PowerShell

```powershell
py -3 -S main.py --mode example6
py -3 -S main.py --mode demo --n 100 --formation sphere --seed 42
py -3 -S main.py --mode merge --n 200 --clusters 6
py -3 -S main.py --mode fault --n 100 --fail_pct 0.03
py -3 -S -m unittest discover -s tests -v
```

Tùy chọn `-S` cho phép kiểm tra chương trình mà không nạp các gói trong `site-packages`. `main.py --help` hiển thị tham số CLI. Chế độ `trace` xuất thêm trạng thái rừng nhị thức. Các mã `prim_binomial`, `prim_binomial_cached`, `prim_binary`, `prim_fibonacci`, `mst_mergeable_binomial`, `mst_mergeable_binary` và `kruskal` có thể dùng với `--mode demo --algo`.

## Chạy benchmark Python

```powershell
py -3 main.py --mode benchmark --quick
```

Lệnh sinh bảy CSV và `summary_metrics.json` trong `results_python/`. Làm mới tab Thực nghiệm rồi chọn **Python · Số liệu chạy lại**. Bỏ `--quick` để dùng các cỡ dữ liệu và số lần lặp của bài gốc, gồm đồ thị thưa tới 10.000 drone và phép đo UNION tới 40.000 phần tử. Dùng `--out` để lưu sang thư mục khác. Số liệu gốc và sáu hình gốc nằm ở `results_goc/`. Bản ZIP có sẵn một bộ Python chạy nhanh để bạn xem ngay. Dùng `py -3 main.py --mode analyze --out .\results_python` để tính lại các chỉ số từ CSV đã có.

## Đọc mã nguồn

1. `main.py` đọc tham số. `app.py` nhận yêu cầu trên web. Cả hai gọi `ctdl/simulation.py`.
2. `ctdl/graph.py` sinh đội hình, dựng cạnh và cài DSU. Bộ sinh ngẫu nhiên tái hiện hành vi của bản C++ được đối chiếu.
3. `ctdl/heaps.py` cài Binomial Heap, Min-Cached, Binary Heap và Fibonacci Heap. `BinomialNode` lưu cha, con đầu và anh em kế tiếp như trong C++.
4. `ctdl/algorithms.py` dùng các heap để chạy Prim, MST hợp nhất, Kruskal và khôi phục sự cố.
5. `web/` xử lý thao tác, vẽ Canvas và đọc JSON. `ctdl/benchmark.py` đo và phân tích số liệu.

Xem [DOI_CHIEU.md](DOI_CHIEU.md) để biết các kết quả đo và giới hạn đối chiếu. Mã tham chiếu là [BuiMinhHieu2811/CTDL, commit 0a23aa52](https://github.com/BuiMinhHieu2811/CTDL/tree/0a23aa520c1510f44c139c15d7eedfc01e612d20).
