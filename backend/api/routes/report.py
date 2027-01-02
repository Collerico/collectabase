"""Collection report endpoints with privacy-safe fields only."""
import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from ...database import dict_from_row, get_db
from .import_export import safe_csv_cell

router = APIRouter()

REPORT_COLUMNS = (
    "Title",
    "Platform",
    "Type",
    "Region",
    "Condition",
    "Completeness",
    "Quantity",
    "Estimated Value (EUR)",
    "Image",
)


def _report_rows() -> list[dict]:
    with get_db() as db:
        cursor = db.execute(
            """
            SELECT g.id, g.title, p.name AS platform, g.item_type, g.region,
                   g.condition, g.completeness, g.quantity, g.current_value,
                   g.cover_url
            FROM games g
            LEFT JOIN platforms p ON g.platform_id = p.id
            WHERE COALESCE(g.is_wishlist, 0) = 0
            ORDER BY COALESCE(p.name, ''), g.title
            """
        )
        rows = []
        for raw in cursor.fetchall():
            row = dict_from_row(raw)
            quantity = max(1, int(row.get("quantity") or 1))
            value = row.get("current_value")
            estimated_value = round(float(value) * quantity, 2) if value is not None else None
            cover_url = str(row.get("cover_url") or "")
            image = cover_url if cover_url.startswith("/uploads/") else None
            rows.append(
                {
                    "title": row.get("title") or "",
                    "platform": row.get("platform") or "",
                    "type": row.get("item_type") or "",
                    "region": row.get("region") or "",
                    "condition": row.get("condition") or "",
                    "completeness": row.get("completeness") or "",
                    "quantity": quantity,
                    "estimated_value": estimated_value,
                    "image": image,
                }
            )
        return rows


@router.get("/api/report/collection")
async def collection_report():
    rows = _report_rows()
    valued = [row for row in rows if row["estimated_value"] is not None]
    return {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "items": rows,
        "summary": {
            "distinct_items": len(rows),
            "total_quantity": sum(row["quantity"] for row in rows),
            "valued_items": len(valued),
            "estimated_total_value": round(sum(row["estimated_value"] for row in valued), 2) if valued else None,
        },
        "value_note": "Estimated market value based on stored current values, not an insurance appraisal.",
    }


@router.get("/api/report/collection.csv")
async def collection_report_csv():
    rows = _report_rows()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(REPORT_COLUMNS)
    for row in rows:
        writer.writerow([
            safe_csv_cell(row["title"]),
            safe_csv_cell(row["platform"]),
            safe_csv_cell(row["type"]),
            safe_csv_cell(row["region"]),
            safe_csv_cell(row["condition"]),
            safe_csv_cell(row["completeness"]),
            row["quantity"],
            "" if row["estimated_value"] is None else f"{row['estimated_value']:.2f}",
            safe_csv_cell(row["image"] or ""),
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=collectabase-collection-report.csv"},
    )
