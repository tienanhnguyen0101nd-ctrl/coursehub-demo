# CourseHub Week 07 - Release Candidate

## Spec / Implementation
- Branch / PR / reviewer / commit: nhánh `week07-release-candidate` (tách từ `main` commit `273ef4d`). PR tới `main`, reviewer nhờ bạn trong nhóm kiểm tra.
- Feature, AC1..AC6 (PASS/FAIL):
  - AC1 (không truyền tham số trả đủ 5 lớp và đúng thứ tự cũ): PASS
  - AC2 (`available_only=true` chỉ trả lớp có `remaining > 0`): PASS
  - AC3 (`course_code` lọc không phân biệt hoa/thường và cắt khoảng trắng thừa): PASS
  - AC4 (mã không khớp như `INT9999` trả `[]` và HTTP 200, không báo 404): PASS
  - AC5 (giữ nguyên bảng, view, POST/DELETE, `FOR UPDATE` và lỗi 409): PASS
  - AC6 (tick checkbox ở React gọi API có `?available_only=true` thay vì chỉ lọc mảng ở client): PASS
- Diff quan trọng và cách tự kiểm chứng:
  - Thêm `backend/app/section_filters.py` (hàm `filter_sections` thuần Python) và gọi ở cuối route `GET /sections` trong `backend/app/main.py`.
  - Sửa `frontend/src/App.jsx`: truyền `available_only=true` (và `course_code`) vào URL khi gọi `/sections`, thêm vào dependency của `useEffect` và bỏ điều kiện lọc `onlyAvailable` ở mảng `rows`.
  - Em tự kiểm tra bằng `pytest`, `npm test`, `npm run build`, gọi thử các URL `/sections` và xem tab Network trên trình duyệt.

## Testing
- `pytest backend/tests -q`: 9 passed (3 test OpenAPI cũ của Buổi 6 + 6 unit test mới trong `test_section_filters.py`).
- `npm test` / `npm run build`: `npm test` pass 8/8, `npm run build` thành công.
- Compose / smoke script: đã tạo `scripts/smoke_release.py` kiểm tra `GET /api/health` và `GET /api/sections?available_only=true` qua cổng 8080 (chạy sau khi bật Docker Desktop và `docker compose up --build`).
- Regression 201/204/404/409 và SQL:
  - `POST /enrollments` cho SV `22000004` vào `WEB-01` → 201 Created. Kiểm tra SQL thấy `WEB-01` lên `enrolled = 3, remaining = 0` và `enrollment_events` có thêm dòng `CREATED`.
  - Đăng ký lặp lại `WEB-01` hoặc đăng ký lớp đầy `DM-01` → 409 Conflict.
  - Gọi `/students/99999999/enrollments` → 404 Not Found.
  - `DELETE /enrollments/22000004/WEB-01` → 204 No Content. Kiểm tra lại SQL thấy `WEB-01` về lại `enrolled = 2, remaining = 1` và `enrollment_events` có thêm dòng `CANCELLED`.
- Bài tập tự luyện:
  - Bài 1 & 2: đã viết đủ 6 unit test cho `course_code` và `available_only`. Em thử đổi `> 0` thành `>= 0` trong `section_filters.py` thì `pytest` báo fail đúng 2 test (`test_available_only_excludes_full_sections` và `test_combined_filters` vì lọt lớp `WEB-01` có `remaining = 0`), sau đó em sửa lại `> 0` thì pass 9/9.
  - Bài 4: trong `GET /sections` em giữ cả điều kiện `WHERE` với bind parameters (`:course_code`, `v.remaining > 0`) và `ORDER BY v.class_id ASC OFFSET :skip LIMIT :limit` để nếu bảng lớn thì CSDL lọc ngay từ đầu, không phải tải hết về Python.

## AI / Security
- 1 đề xuất AI đã sử dụng và test xác minh: nhờ AI viết khung hàm `filter_sections` dùng `(course_code or "").strip().upper()` và 6 unit test với dữ liệu mẫu `ROWS`. Em tự chạy `pytest` và thử sửa sai điều kiện `>= 0` để chắc chắn test bắt được lỗi.
- 1 đề xuất AI đã từ chối và vì sao: không đổi route ở FastAPI thành `/api/sections` và không tự trừ số chỗ `remaining` ngay trên state của React sau khi bấm Đăng ký, vì `/api` là do Nginx cắt đi còn số chỗ thật phải do PostgreSQL (`FOR UPDATE`) quyết định rồi tải lại từ API.
- Demo có auth? read-only? dữ liệu có phải giả không?: chưa có đăng nhập/phân quyền (ô mã SV chỉ để chọn dữ liệu demo). Em có thêm `backend/app/demo_guard.py` để khi bật `DEMO_READ_ONLY=1` thì chặn hết POST/DELETE bằng lỗi 403. Dữ liệu trong bài chỉ là dữ liệu giả để học, không public dữ liệu sinh viên thật.

## Release / Demo
- URL local: `http://127.0.0.1:8080` (khi chạy Docker Compose) hoặc `http://127.0.0.1:5173` (Vite) + `http://127.0.0.1:8000` (FastAPI).
- Public URL (nếu có): chưa deploy public (chỉ làm bản release candidate local `v0.7.0-rc1`).
- Known issues / giới hạn / lệnh dựng lại:
  - Giới hạn: PostgreSQL vẫn chạy trên máy host; hệ thống chưa có xác thực người dùng.
  - Lệnh dựng lại:
    - `python -m pytest backend/tests -q`
    - `cd frontend && npm test && npm run build`
    - `docker compose up --build` rồi chạy `python scripts/smoke_release.py`
