"""Workshop profitability, break-even, and occupancy financial engine."""

from __future__ import annotations

import math
from typing import Any


def default_finance_for_workshop(workshop: dict[str, Any]) -> dict[str, Any]:
    price = int(workshop.get("suggested_price_try") or 1200)
    return {
        "material_cost_per_person_try": max(150, int(round(price * 0.22 / 10.0) * 10)),
        "cafe_pairing_cost_per_person_try": 130,
        "instructor_fee_total_try": 2500,
        "instructor_share_pct": 0,
        "other_fixed_cost_try": 350,
    }


def compute_workshop_finance(workshop: dict[str, Any], finance: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute break-even headcount, 60%/100% occupancy net profit, and margin health."""
    cfg = {**default_finance_for_workshop(workshop), **(finance or {})}
    price = max(0, int(workshop.get("suggested_price_try") or 0))
    cap_max = max(1, int(workshop.get("capacity_max") or 12))
    cap_min = max(1, int(workshop.get("capacity_min") or 6))

    mat_pp = max(0, int(cfg.get("material_cost_per_person_try") or 0))
    cafe_pp = max(0, int(cfg.get("cafe_pairing_cost_per_person_try") or 0))
    inst_fixed = max(0, int(cfg.get("instructor_fee_total_try") or 0))
    inst_share = max(0.0, min(80.0, float(cfg.get("instructor_share_pct") or 0)))
    other_fixed = max(0, int(cfg.get("other_fixed_cost_try") or 0))

    variable_per_person = mat_pp + cafe_pp + int(round(price * (inst_share / 100.0)))
    contribution_per_person = price - variable_per_person
    fixed_total = inst_fixed + other_fixed

    if contribution_per_person <= 0:
        break_even = None
    else:
        break_even = int(math.ceil(fixed_total / contribution_per_person))

    def _scenario(attendees: int) -> dict[str, Any]:
        revenue = price * attendees
        total_cost = fixed_total + variable_per_person * attendees
        net_profit = revenue - total_cost
        margin_pct = round((net_profit / revenue) * 100, 1) if revenue > 0 else 0.0
        return {
            "attendees": attendees,
            "revenue_try": revenue,
            "total_cost_try": total_cost,
            "net_profit_try": net_profit,
            "margin_pct": margin_pct,
        }

    occ_60_n = max(1, int(round(cap_max * 0.6)))
    sc_min = _scenario(cap_min)
    sc_60 = _scenario(occ_60_n)
    sc_100 = _scenario(cap_max)

    if contribution_per_person <= 0 or sc_100["net_profit_try"] <= 0:
        health = "Fiyatı Artır"
        health_code = "risk"
    elif sc_60["net_profit_try"] > 0 and sc_100["margin_pct"] >= 35:
        health = "Yüksek Kâr"
        health_code = "high"
    else:
        health = "Dengeli"
        health_code = "balanced"

    return {
        "inputs": {
            "material_cost_per_person_try": mat_pp,
            "cafe_pairing_cost_per_person_try": cafe_pp,
            "instructor_fee_total_try": inst_fixed,
            "instructor_share_pct": inst_share,
            "other_fixed_cost_try": other_fixed,
        },
        "ticket_price_try": price,
        "capacity_min": cap_min,
        "capacity_max": cap_max,
        "variable_cost_per_person_try": variable_per_person,
        "contribution_per_person_try": contribution_per_person,
        "fixed_cost_total_try": fixed_total,
        "break_even_attendees": break_even,
        "scenarios": {
            "min_capacity": sc_min,
            "occ_60": sc_60,
            "occ_100": sc_100,
        },
        "health_label": health,
        "health_code": health_code,
    }
