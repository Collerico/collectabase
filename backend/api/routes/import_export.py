import csv
import io
import logging
import os
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from ...database import get_db
from ...services.duplicates import find_duplicate_game
from ...services.play_status import DEFAULT_PLAY_STATUS, PLAY_STATUSES

logger = logging.getLogger(__name__)

router = APIRouter()


def safe_csv_cell(value):
    """Prevent spreadsheet software from evaluating exported text as a formula."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r", "\n"):
        return "'" + value
    return value

DEFAULT_UPLOADS_DIR = "/app/uploads" if Path("/app").exists() else str(Path(__file__).resolve().parents[3] / "uploads")
UPLOADS_DIR = os.getenv("UPLOADS_DIR", DEFAULT_UPLOADS_DIR)
os.makedirs(UPLOADS_DIR, exist_ok=True)


@router.post("/api/upload/cover")
async def upload_cover(file: UploadFile = File(...)):
    import mimetypes
    import uuid

    max_size = 5 * 1024 * 1024
    allowed = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    content_type = file.content_type or ""
    if content_type not in allowed:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Only JPEG, PNG, WebP and GIF images are allowed."},
        )

    data = await file.read()
    if len(data) > max_size:
        raise HTTPException(
            status_code=413,
            detail={"code": "payload_too_large", "message": "File exceeds 5 MB limit."},
        )

    ext = mimetypes.guess_extension(content_type) or ".jpg"
    if ext == ".jpe":
        ext = ".jpg"
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(UPLOADS_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(data)
    return {"url": f"/uploads/{filename}"}


@router.post("/api/import/csv")
async def import_csv(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail={"code": "bad_request", "message": "File must be a CSV"})

    content = await file.read()
    try:
        # utf-8-sig accepts plain UTF-8 and strips the BOM Excel adds on export.
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Legacy Excel exports in Western locales may not be UTF-8.
        decoded = content.decode("latin-1")
    reader = csv.DictReader(io.StringIO(decoded))

    def safe_float(val):
        if not val or str(val).strip() == "":
            return None
        try:
            return float(str(val).replace(",", ".").strip()) or None
        except (ValueError, TypeError):
            return None

    imported = 0
    skipped_duplicates = 0
    errors = []
    with get_db() as db:
        for row_num, row in enumerate(reader, start=2):
            try:
                record = {
                    str(key).strip().lower(): value
                    for key, value in row.items()
                    if key is not None
                }
                raw_play_status = str(
                    record.get("play status", record.get("play_status", "")) or ""
                ).strip().lower()
                if raw_play_status and raw_play_status not in PLAY_STATUSES:
                    errors.append(f"Row {row_num}: Invalid play status")
                    continue

                raw_rating = str(
                    record.get("personal rating", record.get("personal_rating", "")) or ""
                ).strip()
                rating_val = None
                if raw_rating:
                    try:
                        rating_val = int(raw_rating)
                    except (ValueError, TypeError):
                        errors.append(f"Row {row_num}: Invalid personal rating")
                        continue
                    if rating_val < 1 or rating_val > 10:
                        errors.append(f"Row {row_num}: Invalid personal rating")
                        continue

                raw_community = str(
                    record.get("community rating", record.get("community_rating", "")) or ""
                ).strip()
                community_rating_val = None
                if raw_community:
                    try:
                        community_rating_val = int(raw_community)
                    except (ValueError, TypeError):
                        errors.append(f"Row {row_num}: Invalid community rating")
                        continue
                    if community_rating_val < 0 or community_rating_val > 100:
                        errors.append(f"Row {row_num}: Invalid community rating")
                        continue

                platform_name = str(record.get("platform", "") or "").strip()
                if not platform_name:
                    errors.append(f"Row {row_num}: Missing platform name")
                    continue
                platform_row = db.execute(
                    "SELECT id FROM platforms WHERE name = ?",
                    (platform_name,),
                ).fetchone()
                if platform_row:
                    platform_id = platform_row[0]
                else:
                    platform_type = (
                        "Console"
                        if any(
                            k in platform_name.lower()
                            for k in [
                                "playstation",
                                "xbox",
                                "nintendo",
                                "wii",
                                "gameboy",
                                "game boy",
                                "sega",
                                "dreamcast",
                                "saturn",
                                "genesis",
                                "3ds",
                                "ds",
                                "psp",
                                "vita",
                            ]
                        )
                        else "Other"
                    )
                    cursor = db.execute(
                        "INSERT INTO platforms (name, type) VALUES (?, ?)",
                        (platform_name, platform_type),
                    )
                    platform_id = cursor.lastrowid

                title_val = str(record.get("title", "") or "").strip()
                if not title_val:
                    errors.append(f"Row {row_num}: Missing title")
                    continue
                item_type = str(record.get("type", record.get("item_type", "")) or "").lower().strip()
                if not item_type:
                    title_lower = title_val.lower()
                    if any(
                        k in title_lower
                        for k in [
                            "gameboy",
                            "game boy",
                            "nintendo",
                            "playstation",
                            "xbox",
                            "dreamcast",
                            "console",
                            "system",
                        ]
                    ):
                        item_type = "console"
                    else:
                        item_type = "game"

                barcode_val = record.get("barcode") or None
                region_val = record.get("region") or None
                condition_val = record.get("condition") or None
                completeness_val = record.get("completeness") or None

                if find_duplicate_game(
                    db,
                    title=title_val,
                    platform_id=platform_id,
                    item_type=item_type,
                    region=region_val,
                    condition=condition_val,
                    completeness=completeness_val,
                ):
                    skipped_duplicates += 1
                    continue

                db.execute(
                    """
                    INSERT INTO games (
                        title, platform_id, item_type, barcode, region, condition,
                        completeness, location, purchase_price, current_value,
                        notes, play_status, personal_rating, play_notes, community_rating, is_wishlist
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        title_val,
                        platform_id,
                        item_type,
                        barcode_val,
                        region_val,
                        condition_val,
                        completeness_val,
                        record.get("location") or None,
                        safe_float(record.get("purchase price", record.get("purchase_price"))),
                        safe_float(record.get("value", record.get("current_value"))),
                        record.get("notes") or None,
                        raw_play_status or DEFAULT_PLAY_STATUS,
                        rating_val,
                        record.get("play notes", record.get("play_notes")) or None,
                        community_rating_val,
                        1
                        if str(record.get("wishlist", record.get("is_wishlist", ""))).lower()
                        in ("yes", "true", "1")
                        else 0,
                    ),
                )
                imported += 1
            except Exception:
                logger.exception("Could not import CSV item at row %s", row_num)
                errors.append(f"Row {row_num}: Could not import item")
        db.commit()
    return {"imported": imported, "skipped_duplicates": skipped_duplicates, "errors": errors or None}


@router.get("/api/export/csv")
async def export_csv():
    with get_db() as db:
        cursor = db.execute(
            """
            SELECT g.title, p.name as platform, g.item_type, g.region, g.condition,
                   g.completeness, g.barcode, g.purchase_price, g.current_value,
                   g.purchase_date, g.location, g.notes, g.developer, g.publisher,
                   g.genre, g.is_wishlist, g.play_status, g.personal_rating, g.play_notes,
                   g.community_rating
            FROM games g
            LEFT JOIN platforms p ON g.platform_id = p.id
            ORDER BY p.name, g.title
            """
        )
        rows = cursor.fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Title",
            "Platform",
            "Type",
            "Region",
            "Condition",
            "Completeness",
            "Barcode",
            "Purchase Price",
            "Current Value",
            "Purchase Date",
            "Location",
            "Notes",
            "Developer",
            "Publisher",
            "Genre",
            "Wishlist",
            "Play Status",
            "Personal Rating",
            "Play Notes",
            "Community Rating",
        ]
    )
    for row in rows:
        writer.writerow([safe_csv_cell(value) for value in row])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=collectabase_export.csv"},
    )


SAMPLE_CSV_HEADERS = [
    "Title",
    "Platform",
    "Type",
    "Region",
    "Condition",
    "Completeness",
    "Barcode",
    "Purchase Price",
    "Value",
    "Location",
    "Notes",
]


@router.get("/api/import/csv/sample")
async def sample_import_csv():
    """Download an example CSV in the format the importer accepts."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(SAMPLE_CSV_HEADERS)
    writer.writerows(
        [
            [
                "ゼルダの伝説 時のオカリナ",
                "Nintendo 64",
                "game",
                "JP",
                "Good",
                "CIB (Complete In Box)",
                "4988602031234",
                "49.90",
                "",
                "Shelf A",
                "Japanese title example / 日本語の例",
            ],
            [
                "Gran Turismo",
                "PlayStation",
                "game",
                "PAL",
                "Mint",
                "Loose",
                "",
                "12.50",
                "18.00",
                "Shelf B",
                "Accents and commas work: àèìòù, café",
            ],
            [
                "Super Mario Bros. 3",
                "NES",
                "game",
                "US",
                "Fair",
                "Loose",
                "",
                "",
                "",
                "",
                "Empty optional fields are allowed",
            ],
        ]
    )
    # Excel on Windows needs the UTF-8 BOM to detect the encoding.
    payload = "\ufeff" + output.getvalue()
    return StreamingResponse(
        iter([payload.encode("utf-8")]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=collectabase_import_sample.csv"},
    )

