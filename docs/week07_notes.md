# CourseHub Week 07 - Release Candidate

## Spec / Implementation
- Branch / PR / reviewer / commit: nhánh `week07-release-candidate` (tạo từ `main` commit `273ef4d`), tạo PR về `main`, nhờ bạn trong nhóm review.
- Feature, AC1..AC6 (PASS/FAIL): lọc `GET /sections` theo `available_only` và `course_code`. Cả 6 tiêu chí AC1..AC6 đều PASS (không truyền param giữ nguyên 5 lớp cũ; `available_only=true` bỏ lớp hết chỗ; `course_code` không phân biệt hoa thường; mã không có như `INT9999` trả `[]` và 200; không đụng tới POST/DELETE/FOR UPDATE; tick checkbox ở React gọi lại API có query param).
- Diff quan trọng và cách tự kiểm chứng: thêm `backend/app/section_filters.py`, gọi `filter_sections` trong `GET /sections` ở `backend/app/main.py`, sửa `frontend/src/App.jsx` để truyền `available_only=true` lên API thay vì lọc mảng ở client. Em tự kiểm tra bằng `pytest`, `npm test`, `npm run build` và mở F12 Network xem request.

## Testing
- pytest backend/tests -q: 9 passed (3 test OpenAPI cũ + 6 unit test mới trong `test_section_filters.py`).
- npm test / npm run build: `npm test` pass 8/8, `npm run build` build thành công.
- Compose / smoke script: chạy `docker compose up --build` rồi chạy `python scripts/smoke_release.py` kiểm tra `/api/health` và `/api/sections?available_only=true` qua cổng 8080.
- Regression 201/204/404/409 và SQL: thử POST SV `22000004` vào `WEB-01` ra 201, đăng ký lại ra 409, đăng ký lớp hết chỗ `DM-01` ra 409, mã SV `99999999` ra 404, DELETE `22000004/WEB-01` ra 204. Kiểm tra SQL thấy `v_section_summary` của `WEB-01` về lại 3/2/1 và `enrollment_events` có đủ 2 dòng `CREATED`, `CANCELLED`.

## AI / Security
- 1 đề xuất AI đã sử dụng và test xác minh: dùng AI gợi ý hàm `filter_sections` xử lý `(course_code or "").strip().upper()` và 6 unit test mẫu. Em chạy `pytest` và thử sửa `> 0` thành `>= 0` (Bài 2) thì thấy 2 test báo đỏ ngay, sửa lại `> 0` thì pass.
- 1 đề xuất AI đã từ chối và vì sao: không đổi route ở FastAPI thành `/api/sections` (vì `/api` do Nginx xử lý) và không tự trừ số chỗ `remaining` trên React state vì dễ lệch dữ liệu khi nhiều người cùng đăng ký.
- Demo có auth? read-only? dữ liệu có phải giả không?: chưa có đăng nhập/phân quyền, dữ liệu chỉ là dữ liệu giả để học. Em có thêm `backend/app/demo_guard.py` để khi đặt `DEMO_READ_ONLY=1` thì chặn các request POST/DELETE bằng lỗi 403.

## Release / Demo
- URL local: `http://127.0.0.1:8080` (Docker Compose) hoặc `http://127.0.0.1:5173` (Vite) + `http://127.0.0.1:8000` (FastAPI).
- Public URL (nếu có): không có (chỉ làm bản local `v0.7.0-rc1`).
- Known issues / giới hạn / lệnh dựng lại: PostgreSQL vẫn nằm trên máy host và chưa có auth nên không public dữ liệu thật. Lệnh chạy lại: `python -m pytest backend/tests -q`, `cd frontend && npm test && npm run build`, `docker compose up --build`, `python scripts/smoke_release.py`.
