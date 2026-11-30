from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .database import engine
from .demo_guard import demo_read_only_guard
from .schemas import CapacityUpdate, EnrollmentCreate
from .section_filters import filter_sections

logger = logging.getLogger(__name__)

app = FastAPI(
    title="CourseHub API",
    version="0.4.0",
    description="API thuc hanh Buoi 4 - transaction, locking va hieu nang",
)

# Buoi 5: chi cho phep frontend local goi API qua trinh duyet.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)
app.middleware("http")(demo_read_only_guard)


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "CourseHub API dang hoat dong"}


@app.get("/health")
def health_check() -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.exception("Khong ket noi duoc co so du lieu")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Khong ket noi duoc co so du lieu",
        ) from exc
    return {"status": "ok", "database": "connected"}


@app.get("/courses")
def list_courses(
    q: str | None = Query(default=None, min_length=1),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
) -> list[dict[str, object]]:
    sql = """
    SELECT code, name, credits
    FROM courses
    """
    parameters: dict[str, object] = {
        "skip": skip,
        "limit": limit,
    }

    if q is not None:
        keyword = q.strip().lower()
        if not keyword:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tu khoa tim kiem khong duoc rong",
            )
        sql += """
        WHERE LOWER(code) LIKE :keyword
           OR LOWER(name) LIKE :keyword
        """
        parameters["keyword"] = f"%{keyword}%"

    sql += " ORDER BY code OFFSET :skip LIMIT :limit"

    with engine.connect() as connection:
        rows = connection.execute(text(sql), parameters).mappings().all()

    return [dict(row) for row in rows]


@app.get("/courses/{course_code}")
def get_course(course_code: str) -> dict[str, object]:
    sql = """
    SELECT code, name, credits
    FROM courses
    WHERE code = :course_code
    """
    with engine.connect() as connection:
        row = connection.execute(
            text(sql),
            {"course_code": course_code.upper()},
        ).mappings().first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay hoc phan",
        )
    return dict(row)


@app.get("/lecturers")
def list_lecturers() -> list[dict[str, object]]:
    sql = """
    SELECT id, name
    FROM lecturers
    ORDER BY id
    """
    with engine.connect() as connection:
        rows = connection.execute(text(sql)).mappings().all()
    return [dict(row) for row in rows]


@app.get("/sections")
def list_sections(
    q: str | None = Query(default=None, min_length=1),
    course_code: str | None = None,
    available_only: bool = False,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
) -> list[dict[str, object]]:
    sql = """
    SELECT v.class_id, v.course_code, v.capacity, v.enrolled, v.remaining
    FROM v_section_summary AS v
    JOIN courses AS c ON c.code = v.course_code
    WHERE 1 = 1
    """
    parameters: dict[str, object] = {
        "skip": skip,
        "limit": limit,
    }

    if q is not None:
        keyword = q.strip().lower()
        if not keyword:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tu khoa tim kiem khong duoc rong",
            )
        sql += """
          AND (
               LOWER(v.class_id) LIKE :keyword
            OR LOWER(v.course_code) LIKE :keyword
            OR LOWER(c.name) LIKE :keyword
          )
        """
        parameters["keyword"] = f"%{keyword}%"

    if course_code is not None:
        code_clean = course_code.strip().upper()
        if code_clean:
            sql += " AND v.course_code = :course_code"
            parameters["course_code"] = code_clean

    if available_only:
        sql += " AND v.remaining > 0"

    sql += " ORDER BY v.class_id ASC OFFSET :skip LIMIT :limit"

    with engine.connect() as connection:
        rows = connection.execute(text(sql), parameters).mappings().all()

    return filter_sections(
        [dict(row) for row in rows],
        course_code=course_code,
        available_only=available_only,
    )


@app.get("/sections/{section_id}")
def get_section_detail(section_id: str) -> dict[str, object]:
    sql = """
    SELECT cs.id AS class_id,
           c.code AS course_code,
           c.name AS course_name,
           cs.semester_code,
           cs.lecturer_id,
           l.name AS lecturer_name,
           v.capacity,
           v.enrolled,
           v.remaining
    FROM class_sections AS cs
    JOIN courses AS c ON c.code = cs.course_code
    JOIN lecturers AS l ON l.id = cs.lecturer_id
    JOIN v_section_summary AS v ON v.class_id = cs.id
    WHERE cs.id = :section_id
    """
    with engine.connect() as connection:
        row = connection.execute(
            text(sql),
            {"section_id": section_id.upper()},
        ).mappings().first()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay lop hoc phan",
        )
    return dict(row)


@app.patch("/sections/{section_id}/capacity")
def update_section_capacity(
    section_id: str,
    payload: CapacityUpdate,
) -> dict[str, object]:
    check_sql = """
    SELECT class_id, course_code, capacity, enrolled, remaining
    FROM v_section_summary
    WHERE class_id = :section_id
    """
    update_sql = """
    UPDATE class_sections
    SET capacity = :capacity
    WHERE id = :section_id
    """
    normalized_id = section_id.upper()

    with engine.begin() as connection:
        section = connection.execute(
            text(check_sql),
            {"section_id": normalized_id},
        ).mappings().first()

        if section is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay lop hoc phan",
            )

        if payload.capacity < int(section["enrolled"]):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Suc chua moi khong duoc nho hon so da dang ky",
            )

        connection.execute(
            text(update_sql),
            {"capacity": payload.capacity, "section_id": normalized_id},
        )

        updated = connection.execute(
            text(check_sql),
            {"section_id": normalized_id},
        ).mappings().first()

    return dict(updated)


@app.get("/students/{student_id}/enrollments")
def list_student_enrollments(student_id: str) -> list[dict[str, object]]:
    student_sql = "SELECT id FROM students WHERE id = :student_id"
    enrollment_sql = """
    SELECT e.student_id,
           s.name AS student_name,
           cs.id AS class_section_id,
           c.code AS course_code,
           c.name AS course_name,
           e.registered_at
    FROM enrollments AS e
    JOIN students AS s ON s.id = e.student_id
    JOIN class_sections AS cs ON cs.id = e.class_section_id
    JOIN courses AS c ON c.code = cs.course_code
    WHERE e.student_id = :student_id
    ORDER BY cs.id
    """
    with engine.connect() as connection:
        student = connection.execute(
            text(student_sql),
            {"student_id": student_id},
        ).first()
        if student is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay sinh vien",
            )

        rows = connection.execute(
            text(enrollment_sql),
            {"student_id": student_id},
        ).mappings().all()

    return [dict(row) for row in rows]


@app.post(
    "/enrollments",
    status_code=status.HTTP_201_CREATED,
)
def create_enrollment(payload: EnrollmentCreate) -> dict[str, str]:
    student_sql = "SELECT id FROM students WHERE id = :student_id"
    lock_section_sql = """
        SELECT id, capacity
        FROM class_sections
        WHERE id = :class_section_id
        FOR UPDATE
    """
    duplicate_sql = """
        SELECT 1
        FROM enrollments
        WHERE student_id = :student_id
          AND class_section_id = :class_section_id
    """
    count_sql = """
        SELECT COUNT(*)
        FROM enrollments
        WHERE class_section_id = :class_section_id
    """
    insert_sql = """
        INSERT INTO enrollments (student_id, class_section_id)
        VALUES (:student_id, :class_section_id)
    """
    event_sql = """
        INSERT INTO enrollment_events
            (student_id, class_section_id, event_type, source, dataset)
        VALUES
            (:student_id, :class_section_id, 'CREATED', 'api', 'demo')
    """
    parameters = {
        "student_id": payload.student_id,
        "class_section_id": payload.class_section_id,
    }
    try:
        with engine.begin() as connection:
            student = connection.execute(
                text(student_sql),
                {"student_id": payload.student_id},
            ).first()
            if student is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Khong tim thay sinh vien",
                )
            section = connection.execute(
                text(lock_section_sql),
                {"class_section_id": payload.class_section_id},
            ).mappings().first()
            if section is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Khong tim thay lop hoc phan",
                )
            duplicated = connection.execute(
                text(duplicate_sql), parameters
            ).first()
            if duplicated is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Sinh vien da dang ky lop nay",
                )
            enrolled = connection.execute(
                text(count_sql),
                {"class_section_id": payload.class_section_id},
            ).scalar_one()
            if int(enrolled) >= int(section["capacity"]):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Lop hoc phan da het cho",
                )
            connection.execute(text(insert_sql), parameters)
            connection.execute(text(event_sql), parameters)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Dang ky xung dot voi du lieu hien tai",
        ) from exc
    return {
        "message": "Dang ky thanh cong",
        "student_id": payload.student_id,
        "class_section_id": payload.class_section_id,
    }


@app.delete(
    "/enrollments/{student_id}/{class_section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_enrollment(student_id: str, class_section_id: str) -> Response:
    lock_section_sql = """
        SELECT id
        FROM class_sections
        WHERE id = :class_section_id
        FOR UPDATE
    """
    delete_sql = """
        DELETE FROM enrollments
        WHERE student_id = :student_id
          AND class_section_id = :class_section_id
        RETURNING student_id
    """
    event_sql = """
        INSERT INTO enrollment_events
            (student_id, class_section_id, event_type, source, dataset)
        VALUES
            (:student_id, :class_section_id, 'CANCELLED', 'api', 'demo')
    """
    parameters = {
        "student_id": student_id,
        "class_section_id": class_section_id,
    }
    with engine.begin() as connection:
        section = connection.execute(
            text(lock_section_sql),
            {"class_section_id": class_section_id},
        ).first()
        if section is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay lop hoc phan",
            )
        deleted = connection.execute(
            text(delete_sql), parameters
        ).first()
        if deleted is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay dang ky can huy",
            )
        connection.execute(text(event_sql), parameters)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/enrollment-events")
def list_enrollment_events(
    student_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    dataset: str = Query(default="demo"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
) -> list[dict[str, object]]:

    if student_id is not None and not student_id.strip():
        raise HTTPException(
            status_code=400,
            detail="student_id khong duoc rong",
        )

    dataset = dataset.strip().lower()
    if dataset not in ("demo", "performance"):
        raise HTTPException(
            status_code=400,
            detail="dataset phai la demo hoac performance",
        )

    if event_type is not None:
        event_type = event_type.strip().upper()
        if event_type not in ("CREATED", "CANCELLED"):
            raise HTTPException(
                status_code=400,
                detail="event_type phai la CREATED hoac CANCELLED",
            )

    sql = """
        SELECT
            id,
            student_id,
            class_section_id,
            event_type,
            source,
            dataset,
            occurred_at
        FROM enrollment_events
        WHERE dataset = :dataset
    """

    params: dict[str, object] = {
        "dataset": dataset,
        "skip": skip,
        "limit": limit,
    }

    if student_id is not None:
        sql += " AND student_id = :student_id"
        params["student_id"] = student_id.strip()

    if event_type is not None:
        sql += " AND event_type = :event_type"
        params["event_type"] = event_type

    sql += """
        ORDER BY occurred_at DESC, id DESC
        OFFSET :skip
        LIMIT :limit
    """

    with engine.connect() as connection:
        rows = connection.execute(
            text(sql), params
        ).mappings().all()

    return [dict(row) for row in rows]
