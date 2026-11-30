# CourseHub Week 07 - Release Candidate

## Spec / Implementation
- **Branch / PR / Reviewer / Commit:**
  - Nhánh: `week07-release-candidate` (tạo từ `main` tại commit `273ef4d` đã có đủ mã Buổi 4–6)
  - PR: *(tạo PR `week07-release-candidate` → `main` trên GitHub sau khi push)*
  - Reviewer: *(chờ thành viên nhóm review và kiểm tra CI)*
- **Feature & Acceptance Criteria (`docs/feature_spec_week07.md`):**
  - **AC1 – Không tham số (`GET /sections`):** **PASS** — giữ nguyên 5 lớp (`['DM-01', 'PY-01', 'RACE-01', 'WEB-01', 'WEB-02']`), thứ tự và cấu trúc JSON cũ.
  - **AC2 – `available_only=true`:** **PASS** — loại bỏ lớp `DM-01` (`remaining = 0`), chỉ giữ các lớp có `remaining > 0` (`['RACE-01', 'WEB-01', 'WEB-02']`; lưu ý `PY-01` lúc kiểm tra có `remaining = 0` do dữ liệu sinh viên `22000004` đã đăng ký từ buổi trước).
  - **AC3 – `course_code` không phân biệt hoa/thường & trim khoảng trắng:** **PASS** — `course_code=INT2204` và `course_code=int2204` (hoặc `" int2204 "`) đều trả đúng các lớp `INT2204` (`['RACE-01', 'WEB-01', 'WEB-02']`).
  - **AC4 – Kết quả rỗng:** **PASS** — `GET /sections?course_code=INT9999` trả HTTP `200` và `[]`, không đổi thành `404`.
  - **AC5 – Bảo toàn CSDL & nghiệp vụ:** **PASS** — không sửa bảng/view/seed, giữ nguyên `POST /enrollments`, `DELETE /enrollments/{student_id}/{class_section_id}`, `SELECT ... FOR UPDATE`, `enrollment_events` và mã `409 Conflict`.
  - **AC6 – Kết nối React Client:** **PASS** — `frontend/src/App.jsx` dựng `URLSearchParams` (`available_only=true`, `course_code`) trong `useEffect`, thêm `[studentId, refresh, onlyAvailable, courseFilter]` vào dependency array, và bỏ điều kiện lọc local `onlyAvailable` / `courseFilter` khỏi mảng `rows` trong JS.
- **Diff quan trọng và cách tự kiểm chứng:**
  - `backend/app/section_filters.py`: hàm thuần Python `filter_sections(...)` không mở kết nối DB, không làm biến đổi danh sách nguồn.
  - `backend/app/main.py`: diff tối thiểu (`+12 / -9` dòng), đăng ký `demo_read_only_guard` và gọi `filter_sections(...)` trước khi trả về từ `@app.get("/sections")`, giữ nguyên lọc SQL parameterized (`WHERE ... ORDER BY v.class_id ASC OFFSET :skip LIMIT :limit`).
  - `backend/app/demo_guard.py`: middleware tùy chọn chặn phương thức ghi với HTTP `403` khi `DEMO_READ_ONLY=1` (mặc định `0` để lab local hoạt động bình thường).
  - `frontend/src/App.jsx`: diff `+11 / -7` dòng, nối checkbox và select mã học phần sang query parameter API.
  - `scripts/smoke_release.py`: script smoke test read-only qua Nginx (`/api/health`, `/api/sections?available_only=true`).

## Testing
- **`pytest backend/tests -q`:** **9 passed** (3 test `test_openapi_contract.py` + 6 unit test mới trong `test_section_filters.py`). Kiểm tra compile `python -m compileall backend` đạt 100%.
- **`npm test` / `npm run build` (trong `frontend/`):**
  - `npm test`: **8/8 pass** (`tests/api.test.mjs`).
  - `npm run build`: **PASS** (`dist/assets/index-*.js` 153.28 kB, `index-*.css` 3.02 kB, 33 modules).
- **Compose / smoke script (`scripts/smoke_release.py`):**
  - Đã kiểm tra cú pháp `python -m py_compile scripts/smoke_release.py` (**PASS**).
  - Trong phiên làm việc này Docker Desktop daemon trên máy chưa khởi động (`//./pipe/dockerDesktopLinuxEngine` không khả dụng), nên chưa chạy live `docker compose up --build` và `scripts/smoke_release.py` qua cổng `8080`. Khi dựng lại bằng Docker Desktop hoặc trên GitHub Actions CI (`docker` job), chạy `docker compose up --build` rồi `python scripts/smoke_release.py` để xác nhận cổng `8080`.
- **Regression 200/201/204/404/409 và đối chiếu SQL (chạy trực tiếp trên Uvicorn + PostgreSQL host):**
  - `GET /health` → `200 {"status": "ok", "database": "connected"}`.
  - `GET /sections` → `200` (5 lớp); `?available_only=true` → `200` (`RACE-01`, `WEB-01`, `WEB-02`); `?course_code=INT2204` → `200` (`RACE-01`, `WEB-01`, `WEB-02`); `?course_code=int2204&available_only=true` → `200`; `?course_code=INT9999` → `200 []`.
  - `POST /enrollments` (`22000004` → `WEB-01`) → `201 Created`; kiểm tra SQL: `enrollments` có `('22000004', 'WEB-01')`, `v_section_summary` cập nhật `WEB-01` thành `(capacity=3, enrolled=3, remaining=0)`, bảng `enrollment_events` thêm sự kiện `CREATED` (`id=200017`, `dataset='demo'`).
  - `POST /enrollments` trùng (`22000004` → `WEB-01`) → `409 Conflict` (`"Sinh vien da dang ky lop nay"`).
  - `POST /enrollments` lớp đầy (`22000004` → `DM-01`) → `409 Conflict` (`"Lop hoc phan da het cho"`).
  - `GET /students/99999999/enrollments` → `404 Not Found` (`"Khong tim thay sinh vien"`).
  - `DELETE /enrollments/22000004/WEB-01` → `204 No Content` (body rỗng); kiểm tra SQL: `WEB-01` hoàn về `(capacity=3, enrolled=2, remaining=1)`, `enrollment_events` ghi thêm `CANCELLED` (`id=200018`, `dataset='demo'`).
  - Kiểm tra `DEMO_READ_ONLY=1`: `GET /sections?available_only=true` → `200`; `POST /enrollments` → `403 {"detail": "Public demo: read-only mode"}`.

## Bài tập tự luyện (Mục XV.2)
1. **Bài 1 (bắt buộc):** Đã thêm `course_code` vào `filter_sections` và `GET /sections`, viết đầy đủ test cho `INT2204`, `" int2204 "`, `INT9999` (`[]`) và kết hợp `course_code + available_only` trong `backend/tests/test_section_filters.py`.
2. **Bài 2 (bắt buộc):** Đã thử sửa tạm `int(row["remaining"]) > 0` thành `>= 0` trong `backend/app/section_filters.py`, chạy `pytest backend/tests/test_section_filters.py -v` ghi nhận đúng 2 test đỏ (`test_available_only_excludes_full_sections` và `test_combined_filters` đều giữ nhầm `'WEB-01'` có `remaining=0`), sau đó khôi phục ngay về `> 0` và chạy lại `pytest` đạt `9 passed`.
3. **Bài 3 (bắt buộc) — Một luồng HTTP → log → SQL → UI:**
   - **UI:** Tick checkbox "Chỉ hiện lớp còn chỗ" → `useEffect` gọi `GET /sections?available_only=true` (khi chạy Docker qua Nginx là `/api/sections?available_only=true`); sau đó bấm "Đăng ký" ở `WEB-01`.
   - **HTTP:** `POST /enrollments` gửi `{"student_id": "22000004", "class_section_id": "WEB-01"}` trả `201 Created`, React tăng `refresh` và gọi lại `GET /sections?available_only=true`.
   - **Log & SQL:** Backend thực hiện `SELECT ... FOR UPDATE` trên `class_sections`, ghi `enrollments` và `enrollment_events (CREATED, id=200017)`; `v_section_summary` giảm `remaining` của `WEB-01` từ `1` xuống `0`. Ở lần tải lại với `available_only=true`, `WEB-01` biến mất khỏi danh sách còn chỗ nhưng vẫn hiển thị ở vùng "3. Lớp đã đăng ký".
4. **Bài 4 (mở rộng CSDL):** Route `GET /sections` trong `backend/app/main.py` đã lọc trực tiếp bằng `WHERE` trong SQL với bind parameters (`:keyword`, `:course_code`, `v.remaining > 0`) và sắp xếp ổn định `ORDER BY v.class_id ASC OFFSET :skip LIMIT :limit` (giới hạn `1 <= limit <= 100`). Việc đẩy `WHERE` xuống PostgreSQL giúp tránh đọc/truyền toàn bộ bảng khi dữ liệu có hàng trăm nghìn dòng; với trang sâu trên bảng lớn nên chuyển sang keyset pagination (`WHERE v.class_id > :last_id ORDER BY v.class_id ASC LIMIT :limit`) để tránh chi phí quét `OFFSET`.

## AI / Security
- **1 đề xuất AI đã sử dụng và test xác minh:** Đề xuất tách hàm thuần Python `filter_sections` ra `backend/app/section_filters.py` nhận `list[Mapping[str, Any]]` và chuẩn hóa `(course_code or "").strip().upper()`. Đã xác minh bằng 6 unit test độc lập không cần DB, kiểm chứng cả bất biến dữ liệu nguồn và test đỏ khi đổi `> 0` → `>= 0`.
- **1 đề xuất AI từ chối và vì sao:** Từ chối mọi cách lọc chỉ ở React state hoặc tự trừ `remaining` ở Frontend sau khi `POST`, và không sửa route Backend thành `/api/sections` (vì `/api` là prefix do Nginx xử lý). Nếu chỉ lọc ở client hoặc tự cập nhật state, giao diện sẽ lệch trạng thái thực tế trong PostgreSQL khi có request đồng thời (`409 Conflict`).
- **Bảo mật demo:** Hệ thống chưa có authentication/authorization (ô mã sinh viên chỉ để chọn dữ liệu demo), do đó không được đưa nguyên trạng với dữ liệu thật lên Internet. Đã bổ sung `backend/app/demo_guard.py` (`DEMO_READ_ONLY=1` trả `403` cho mọi method khác `GET/HEAD/OPTIONS`) cho trường hợp public demo trên dữ liệu giả lập; không commit `.env`, `.env.docker`, `.env.local` (đã kiểm tra bằng `git check-ignore -v`).

## Release / Demo & Release Notes (`v0.7.0-rc1`)
- **URL local:** `http://127.0.0.1:8080` (Docker Compose + Nginx) hoặc `http://127.0.0.1:5173` (Vite dev) + `http://127.0.0.1:8000` (FastAPI).
- **Public URL:** Không triển khai (làm bản Release Candidate local theo phạm vi bắt buộc).
- **Lệnh dựng lại:**
  ```powershell
  python -m pytest backend/tests -q
  cd frontend; npm test; npm run build; cd ..
  docker compose up --build
  python scripts/smoke_release.py
  ```

```markdown
# CourseHub v0.7.0-rc1

## New
- Optional filtering (`available_only`, `course_code`) for `GET /sections` with `filter_sections` helper and SQL bind parameters.
- React checkbox and course code filter now send query parameters to `GET /sections` instead of filtering only in local state.
- Optional `DEMO_READ_ONLY=1` write-guard middleware (`backend/app/demo_guard.py`) and read-only smoke test (`scripts/smoke_release.py`).

## Verified
- Backend unit & contract tests (`pytest backend/tests -q`): 9 passed (3 OpenAPI contract + 6 filter unit tests).
- Frontend test/build (`npm test` / `npm run build`): 8/8 passed, Vite build succeeded.
- Regression HTTP 200/201/204/404/409 + SQL (`v_section_summary`, `enrollments`, `enrollment_events`) & `DEMO_READ_ONLY=1` (HTTP 403): PASS against local Uvicorn + PostgreSQL host.
- Docker Compose live smoke (`scripts/smoke_release.py` on `:8080`): Pending Docker Desktop daemon startup / validated via GitHub Actions `docker` build job.

## Limitations
- PostgreSQL for classroom demo remains on host in local mode.
- No authentication/authorization: do not publish real student data.
- Free public deployment, if added later, must use an isolated fake database with `DEMO_READ_ONLY=1`.
```
