"""Provider-aware automatic price lookup and safe value selection."""

from __future__ import annotations

import logging
import math
import re
from typing import Any

from .database import dict_from_row, get_db, get_app_meta
from .services.price.providers.ebay import _ebay_credentials, fetch_ebay_market_price
from .services.price.providers.pricecharting import _fetch_pricecharting_api, _pricecharting_token
from .services.price.utils import _to_eur, get_eur_rate

logger = logging.getLogger("collectabase.price_automation")

PRICECHARTING_SUPPORTED_TYPES = {"game", "console", "controller", "accessory", "funko", "comic"}


def choose_price_provider(pricecharting_configured: bool, pricecharting_supported: bool, ebay_configured: bool):
    if pricecharting_configured and pricecharting_supported:
        return "pricecharting_api"
    if ebay_configured:
        return "ebay_browse"
    return None


def classify_requested_tier(completeness: str | None) -> str:
    value = re.sub(r"\s+", " ", str(completeness or "").strip().lower())
    # Negative phrases must precede the positive "complete"/"box" tokens.
    if (
        re.search(r"\bincomplete\b", value)
        or re.search(r"\bno\s+(?:the\s+)?(?:box|case)\b", value)
        or re.search(r"\bwithout\s+(?:the\s+)?(?:box|case)\b", value)
        or re.search(r"\bbox\s+not\s+included\b", value)
        or re.search(r"\bgame\s+only\b", value)
        or re.search(r"\bloose\b", value)
    ):
        return "loose"
    if re.search(r"\b(?:new|sealed)\b", value):
        return "new"
    if (
        re.search(r"\bcib\b", value)
        or re.search(r"\bcomplete\s+in\s+(?:the\s+)?box\b", value)
        or re.search(r"\bbox\s*(?:\+|&|and)\s*game\b", value)
        or re.search(r"\bcomplete\s+with\s+(?:the\s+)?(?:box|case)\b", value)
    ):
        return "complete"
    return "loose"


def _positive_price(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return round(number, 2)


def select_automated_price(tiers: dict[str, Any], requested_tier: str, generic_price: Any):
    """Prefer the requested tier; fall back only to the same provider's generic value."""
    tier = requested_tier if requested_tier in {"loose", "complete", "new"} else "loose"
    specific = _positive_price((tiers or {}).get(tier))
    if specific is not None:
        return specific, tier, False
    generic = _positive_price(generic_price)
    if generic is not None:
        return generic, "generic", True
    return None, None, False


def _history_row(source: str, loose=None, complete=None, new=None, eur_rate=None, pricecharting_id=None):
    return {
        "source": source,
        "loose_price": _positive_price(loose),
        "complete_price": _positive_price(complete),
        "new_price": _positive_price(new),
        "eur_rate": eur_rate,
        "pricecharting_id": pricecharting_id,
    }


async def fetch_automated_price(game: dict, *, eur_rate: float | None = None) -> dict:
    """Look up a price using configured official APIs only; never catalog/scrape fallback."""
    item_type = str(game.get("item_type") or "game").strip().lower()
    token = _pricecharting_token()
    ebay_credentials = _ebay_credentials()
    provider = choose_price_provider(bool(token), item_type in PRICECHARTING_SUPPORTED_TYPES, all(ebay_credentials))
    if provider is None:
        return {"status": "no_provider", "provider": None}

    requested_tier = classify_requested_tier(game.get("completeness"))
    title = str(game.get("title") or "").strip()
    platform_name = str(game.get("platform_name") or "").strip()
    if not title:
        return {"status": "no_result", "provider": provider}

    try:
        if provider == "pricecharting_api":
            raw = await _fetch_pricecharting_api(title, platform_name, token)
            if not isinstance(raw, dict):
                return {"status": "no_result", "provider": provider}
            rate = float(eur_rate) if eur_rate is not None else await get_eur_rate()
            tiers = {
                "loose": _to_eur(_positive_price(raw.get("loose_usd")), rate),
                "complete": _to_eur(_positive_price(raw.get("cib_usd")), rate),
                "new": _to_eur(_positive_price(raw.get("new_usd")), rate),
            }
            price, used_tier, used_fallback = select_automated_price(tiers, requested_tier, tiers["loose"])
            history = [_history_row(
                "pricecharting_api",
                tiers["loose"], tiers["complete"], tiers["new"], rate,
                str(raw.get("pricecharting_id") or "") or None,
            )]
        else:
            raw = await fetch_ebay_market_price(title, platform_name, item_type)
            if isinstance(raw, dict) and raw.get("quota_exhausted"):
                return {"status": "quota_exhausted", "provider": provider}
            if not isinstance(raw, dict) or raw.get("error"):
                return {"status": "provider_error" if isinstance(raw, dict) and raw.get("error") else "no_result", "provider": provider}
            tiers = {
                "loose": _positive_price(raw.get("loose_price")),
                "complete": _positive_price(raw.get("complete_price")),
                "new": _positive_price(raw.get("new_price")),
            }
            market = _positive_price(raw.get("market_price"))
            price, used_tier, used_fallback = select_automated_price(tiers, requested_tier, market)
            history = []
            if market is not None:
                history.append(_history_row("ebay_market", loose=market))
            if any(value is not None for value in tiers.values()):
                history.append(_history_row(
                    "ebay_condition_tiers", tiers["loose"], tiers["complete"], tiers["new"], 1.0
                ))

        if price is None:
            return {"status": "no_result", "provider": provider}
        return {
            "status": "priced",
            "provider": provider,
            "source": provider,
            "requested_tier": requested_tier,
            "used_tier": used_tier,
            "used_fallback": used_fallback,
            "price": price,
            "eur_rate": rate if provider == "pricecharting_api" else None,
            "history": history,
        }
    except Exception as exc:
        logger.warning("Automatic price lookup failed provider=%s error_type=%s", provider, type(exc).__name__)
        return {"status": "provider_error", "provider": provider}


def insert_price_history(db, game_id: int, result: dict) -> None:
    for item in result.get("history", []):
        db.execute(
            """
            INSERT INTO price_history
                (game_id, source, loose_price, complete_price, new_price, eur_rate, pricecharting_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                game_id, item["source"], item.get("loose_price"), item.get("complete_price"),
                item.get("new_price"), item.get("eur_rate"), item.get("pricecharting_id"),
            ),
        )


async def update_game_price(game_id: int, *, only_if_missing: bool = True) -> dict:
    """Apply a price on add after commit; concurrent user edits are never overwritten."""
    with get_db() as db:
        row = db.execute(
            """SELECT g.*, p.name AS platform_name FROM games g
               LEFT JOIN platforms p ON p.id = g.platform_id WHERE g.id = ?""",
            (game_id,),
        ).fetchone()
        game = dict_from_row(row)
    if not game or game.get("is_wishlist"):
        return {"status": "skipped"}
    if only_if_missing and game.get("current_value") is not None:
        return {"status": "skipped"}

    result = await fetch_automated_price(game)
    if result.get("status") != "priced":
        return result

    with get_db() as db:
        query = "UPDATE games SET current_value = ? WHERE id = ? AND is_wishlist = 0"
        params: list[Any] = [result["price"], game_id]
        if only_if_missing:
            query += " AND current_value IS NULL"
        updated = db.execute(query + " RETURNING id", tuple(params)).fetchone()
        if not updated:
            return {"status": "skipped", "reason": "value_changed"}
        insert_price_history(db, game_id, result)
        db.commit()
    return result


async def run_auto_price_on_add(game_id: int) -> dict:
    """Background-task boundary: pricing failures must not undo item creation."""
    try:
        return await update_game_price(game_id, only_if_missing=True)
    except Exception as exc:
        logger.warning("Automatic add-price update failed error_type=%s", type(exc).__name__)
        return {"status": "provider_error"}
