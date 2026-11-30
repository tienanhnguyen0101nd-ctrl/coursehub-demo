# Đặc tả tính năng Buổi 7: Lọc danh sách lớp học phần (`GET /sections`)

**Nhánh:** `week07-release-candidate`  
**Endpoint mục tiêu:** `GET /sections` (FastAPI) & Checkbox "Chỉ hiện lớp còn chỗ" / Bộ lọc mã học phần (React)

---

## 1. Yêu cầu nghiệp vụ & Hợp đồng API (API Contract)

Người dùng trên giao diện CourseHub muốn lọc **"Chỉ hiện lớp còn chỗ"** (và lọc theo **mã học phần**) thông qua API thay vì chỉ lọc mảng đã tải về trong React. Về mặt API, lớp còn chỗ là lớp có `remaining > 0`.

Bổ sung/chuẩn hóa các query parameter tùy chọn cho `GET /sections`, giữ nguyên hành vi mặc định khi không truyền tham số để tương thích hoàn toàn với Frontend và các test của Buổi 5–6.

| Request | Kỳ vọng Response & HTTP Status |
|---|---|
| `GET /sections` | Danh sách và thứ tự như trước khi sửa (`ORDER BY class_id ASC`); trả HTTP `200`. |
| `GET /sections?available_only=true` | Chỉ các dòng có `remaining > 0`; trả HTTP `200`, có thể trả `[]` nếu mọi lớp đều hết chỗ. |
| `GET /sections?course_code=INT2204` | Chỉ lớp của học phần `INT2204`; chấp nhận chữ thường và khoảng trắng đầu/cuối (vd: `" int2204 "`). |
| `GET /sections?course_code=INT2204&available_only=true` | Cả hai điều kiện cùng thỏa mãn; giữ nguyên tên trường JSON (`class_id`, `course_code`, `capacity`, `enrolled`, `remaining`). |
| `GET /sections?course_code=INT9999` | Không có lớp phù hợp: trả HTTP `200` và `[]`, không tự đổi thành `404`. |

---

## 2. Acceptance Criteria có thể kiểm chứng (AC1 – AC6)

- **AC1 – Không tham số:** Kết quả cũ, tên trường JSON và thứ tự hiển thị ban đầu phải được giữ nguyên.
- **AC2 – `available_only=true`:** Không còn lớp nào có `remaining = 0` hoặc âm trong kết quả trả về.
- **AC3 – `course_code`:** Lọc đúng mã học phần, không phân biệt chữ hoa/thường và tự động loại bỏ khoảng trắng ở đầu/cuối (`trim` + `upper`). Nếu `course_code` rỗng hoặc chỉ gồm khoảng trắng thì bỏ qua điều kiện lọc mã học phần.
- **AC4 – Kết quả rỗng:** Khi không có lớp thỏa điều kiện, API trả về mảng rỗng `[]` kèm HTTP `200`; không biến thành lỗi `404`.
- **AC5 – Bảo toàn CSDL & nghiệp vụ:** Không thay đổi bảng, view, dữ liệu seed, route `POST /enrollments`, `DELETE /enrollments/{student_id}/{class_section_id}`, cơ chế khóa dòng `SELECT ... FOR UPDATE`, `enrollment_events` hay mã lỗi `409 Conflict`.
- **AC6 – Kết nối React Client:** Bấm checkbox **"Chỉ hiện lớp còn chỗ"** (hoặc đổi bộ lọc mã học phần) ở React tạo request HTTP mới có query parameter (`?available_only=true` / `course_code=...`), nhận dữ liệu mới từ server; không chỉ lọc state cục bộ tại trình duyệt.

---

## 3. Ví dụ dữ liệu dùng cho Unit Test (Input → Expected Output)

Dữ liệu mẫu giả lập (không phụ thuộc PostgreSQL hay seed):

```text
INPUT ROWS:
- WEB-01 (course_code: INT2204, remaining: 0)
- WEB-02 (course_code: INT2204, remaining: 2)
- DM-01  (course_code: INT2205, remaining: 1)
```

| Trường hợp | Input tham số | Expected Output (`class_id`) |
|---|---|---|
| 1. Mặc định (không tham số) | `course_code=None, available_only=False` | `["WEB-01", "WEB-02", "DM-01"]` |
| 2. Chỉ lớp còn chỗ | `available_only=True` | `["WEB-02", "DM-01"]` |
| 3. Mã học phần (chữ thường + khoảng trắng) | `course_code=" int2204 "` | `["WEB-01", "WEB-02"]` |
| 4. Kết hợp 2 bộ lọc | `course_code="INT2204", available_only=True` | `["WEB-02"]` |
| 5. Không có lớp khớp | `course_code="INT9999"` | `[]` (HTTP `200`, không báo `404`) |
| 6. Bất biến dữ liệu nguồn | Gọi `filter_sections(ROWS, available_only=True)` | Danh sách `ROWS` gốc không bị chỉnh sửa (`ROWS == snapshot`) |

---

## 4. Ranh giới phạm vi & Nền tảng CSDL

- **Ranh giới triển khai:**
  - Không đổi route `/sections` thành `/api/sections` trong FastAPI (vì `/api/` là prefix do Nginx reverse proxy cắt trước khi chuyển vào backend).
  - Không sửa `POST /enrollments`, `DELETE /enrollments/{student_id}/{class_section_id}`, `FOR UPDATE` hoặc `enrollment_events`.
  - Không chạy lại schema/seed hay xóa `enrollment_events`.
- **Phân biệt lọc tầng ứng dụng (Python) và lọc tầng CSDL (SQL):**
  - Hàm thuần Python `filter_sections` trong `backend/app/section_filters.py` giúp luyện đặc tả và unit test độc lập không cần DB, giữ nguyên thứ tự nguồn.
  - Tuy nhiên, nếu chỉ lọc bằng Python ở Backend thì PostgreSQL vẫn phải truy vấn và gửi toàn bộ rows qua mạng — **không phải tối ưu truy vấn cho dữ liệu lớn**.
  - Với bảng lớn, cần đẩy điều kiện `WHERE` (dùng **bind parameters / parameterized query**, tuyệt đối không nối chuỗi SQL bằng f-string) kèm sắp xếp ổn định và phân trang (`ORDER BY v.class_id ASC OFFSET :skip LIMIT :limit` hoặc keyset pagination) xuống trực tiếp câu SQL như đã áp dụng trong `GET /sections` của `backend/app/main.py`.
