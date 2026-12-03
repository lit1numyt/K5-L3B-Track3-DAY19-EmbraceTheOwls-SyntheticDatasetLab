# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `EmbraceTheOwls`
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): thư mục [`solution/`](solution/) trong repo này — xem [`solution/README.md`](solution/README.md)
- Task nhóm chọn: **Countdown numbers puzzle** — ghép `+ − × ÷` và dấu ngoặc từ các số cho trước để đạt một số target (luật Countdown: mỗi số dùng tối đa số lần được liệt kê, phép chia phải chia hết, mọi kết quả trung gian là số nguyên dương)

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Dong Huu Nguyen Khoa | 2A202604000 | Toàn bộ — environment, verifier, dataset và README (nhóm một người) |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## DongHuuNguyenKhoa-2A202604000

### Phần việc phụ trách

Nhóm một người nên phụ trách cả hai phần:
- **Phần 1 — environment + verifier:** [`solution/env/countdown.py`](solution/env/countdown.py), [`solution/env/verifier.py`](solution/env/verifier.py), test [`solution/tests/test_verifier.py`](solution/tests/test_verifier.py).
- **Phần 2 — sinh, chấm, lọc:** [`solution/generate.py`](solution/generate.py), dữ liệu [`solution/dataset/`](solution/dataset/), README [`solution/README.md`](solution/README.md).

### Đóng góp cụ thể

- **Task:** Countdown numbers puzzle — ghép `+ − × ÷` và dấu ngoặc từ các số cho trước để đạt target.
- **Verifier kiểm gì:** phân tích biểu thức bằng AST (không `eval`); chỉ cho số nguyên và `+ − × ÷` + ngoặc; các số dùng phải là **tập con (multiset)** của các số đề cho; chia phải chia hết; mọi kết quả trung gian là số nguyên dương; giá trị cuối đúng bằng target. Trả về PASS/FAIL **kèm lý do**.
- **Ca đã thử lừa:** model lười bỏ qua các số, chỉ viết thẳng target dưới dạng số (ví dụ `"104"`). Verifier ngây thơ kiểu `eval(expr)==target` sẽ **PASS** (dương tính giả). **Cách vá:** bước kiểm multiset ở trên loại nó vì `104` không nằm trong `[1,5,7,7,9]`; biến thể ngụy trang `100 + 4` cũng bị loại. Test `TestFoolTheVerifier` chứng minh cả hai (ngây thơ bị lừa, verifier thật chặn được).
- **Dataset:** 300 task × 4 ứng viên = **1200 lượt sinh**; PASS 720, **giữ (unique) 569**, FAIL 480; pass rate **0.60**. Loại vì: dùng số không có 234, sai giá trị 134, chia không hết 112. Số đầy đủ ở `dataset/stats.json`.
- **AI coding assistant:** có dùng Claude Code (Claude Opus 4.8) để dựng khung, viết verifier AST và phần sinh dữ liệu; mọi quyết định thiết kế, ca thử lừa và số liệu đều do mình xem lại và chạy lại.

### Bằng chứng

- Chạy lại toàn bộ (giống hệt từng byte):
  ```bash
  cd solution
  python3 -m unittest discover -s tests   # 12 test, OK
  python3 generate.py                     # in ra totals + ghi dataset/
  ```
- Kiểm chứng độc lập: mỗi dòng trong `dataset/kept.jsonl` được chấm lại bằng `verify()` → 569/569 PASS, 0 lỗi.
- Commit: `environment:` → `verifier:` → `tests:` → `generate:` → `dataset:` → `README:` (mỗi bước một commit).
