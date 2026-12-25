# Kết quả đối chiếu CTDL Python và CTDL C++

## Ví dụ chuẩn 6 drone

Bản C++ tham chiếu được biên dịch từ commit `0a23aa520c1510f44c139c15d7eedfc01e612d20` bằng GCC 14 trên Linux. Bản Python chạy dưới Python 3.12. Các trường thời gian và tỉ số tính từ thời gian được bỏ qua khi so sánh tính đúng của thuật toán.

| Đại lượng | C++ | Python |
|---|---:|---:|
| Số drone | 6 | 6 |
| Cạnh đầu vào | 11 | 11 |
| Số cạnh MST | 5 | 5 |
| Tổng trọng số | 31.2094 | 31.2094 |
| Số chặng lớn nhất | 4 | 4 |
| Lần gọi DECREASE-KEY | 9 | 9 |
| Lần liên kết cây nhị thức | 6 | 6 |
| Số so sánh của heap | 27 | 27 |

Thứ tự lấy drone khỏi heap là `D0, D1, D4, D3, D2, D5`. Thứ tự cạnh là `D0–D1`, `D1–D4`, `D4–D3`, `D3–D2`, `D3–D5`. Cả 7 ảnh chụp trạng thái heap, từ bước khởi tạo đến khi heap rỗng, khớp về danh sách gốc, bậc cây, khóa và thứ tự cây con. Tệp `tests/reference_example6.json` lưu đầu ra C++ để chạy lại phép đối chiếu.

## Phạm vi đã chạy

- Đã so sánh **77 kịch bản** C++ và Python. **76 ca khớp mọi trường phi thời gian**. Một ca Kruskal có hai cạnh đồng trọng số đổi thứ tự trong danh sách. Tập cạnh và tổng trọng số của ca đó bằng nhau.
- Các ca đối chiếu gồm 5 đội hình, 3 mô hình trọng số, hai seed, hai cỡ 100 và 1.000 drone, một ca 5.000 drone, các thuật toán đối chứng, hợp nhất, sự cố, đồ thị mất liên thông và vết từng bước.
- Đã chạy **8 kiểm thử tự động** với Python tắt `site-packages`. Hai bản Binomial Heap thường và Min-Cached được kiểm tra mỗi bản 6.000 lượt thao tác ngẫu nhiên. Có test hợp nhất 1.237 phần tử và đối chiếu 7 thuật toán trên 5 đội hình.
- Đã mở và thao tác **4 tab trong Chromium**. Bài thử chạy mô phỏng 100 drone, kéo các bước Prim, chạy hợp nhất và sự cố, đổi giữa bộ biểu đồ gốc và bộ Python, tải CSV và kiểm tra chiều rộng giao diện di động. Các yêu cầu mạng của bài thử đều tới máy chủ localhost.
- Đã chạy **benchmark Python rút gọn** và tạo đủ bảy CSV, kèm số liệu tổng hợp. Tab Thực nghiệm ghi rõ nguồn của từng bộ dữ liệu.

## Cách đọc giới hạn

- Phép đối chiếu là với GCC 14 và các kịch bản đã chạy. Khi đổi bộ biên dịch hoặc nền tảng, thứ tự duyệt bảng băm hay cách xử lý cạnh đồng trọng số của bản C++ có thể khác. Các ca Binomial Heap được đối chiếu ở mức vết chạy, danh sách cạnh và bộ đếm khi có dữ liệu tương ứng.
- Thời gian chạy và tỉ số tăng tốc được đo lại cho Python. Cột `est_heap_bytes` trong CSV Python là ước lượng kích thước nông của các phần tử heap, theo cách lưu đối tượng của Python.
- Mục khôi phục giữ cách tính của bản gốc. Nếu đồ thị sau sự cố tách thành nhiều thành phần, sửa cục bộ có thể trả về cả rừng trong khi Prim từ gốc chỉ tính phần nối được với gốc. Khi đó hai trọng số đo hai phạm vi khác nhau.
