"""Lead normalisation, scoring, and GoHighLevel payload building.

This module is part of a demo build. It never calls a real API by itself.
The webhook server in app.main decides what to do with the payloads, and
dry-run mode is the default there.
"""

from __future__ import annotations

import re
from typing import Any

# Field aliases seen across voice platforms and form tools. The first
# non-empty value wins.
FIELD_ALIASES = {
    "caller_name": ("caller_name", "name", "full_name", "customer_name"),
    "phone": ("phone", "phone_number", "from_number", "caller_number", "from"),
    "email": ("email", "email_address", "caller_email"),
    "service_requested": ("service_requested", "service", "reason", "job_type"),
    "urgency": ("urgency", "priority", "urgency_level"),
    "preferred_time": ("preferred_time", "appointment_time", "preferred_slot"),
    "budget_range": ("budget_range", "budget"),
    "call_summary": ("call_summary", "summary", "notes"),
    "call_id": ("call_id", "callId", "id"),
}

URGENCY_ALIASES = {
    "high": "high",
    "urgent": "high",
    "emergency": "high",
    "today": "high",
    "asap": "high",
    "medium": "medium",
    "this week": "medium",
    "soon": "medium",
    "low": "low",
    "planning": "low",
    "no rush": "low",
}


def _first_value(payload: dict[str, Any], aliases: tuple[str, ...]) -> str:
    for key in aliases:
        value = payload.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def clean_phone(raw: str) -> str:
    """Keep a leading plus and digits, drop spaces and punctuation."""
    raw = raw.strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    return ("+" if raw.startswith("+") else "") + digits


def normalise_urgency(raw: str) -> str:
    return URGENCY_ALIASES.get(raw.strip().lower(), "")


def normalise_payload(payload: dict[str, Any]) -> dict[str, str]:
    """Map a post-call webhook payload onto one clean lead record.

    Raises ValueError if the payload is not a dict or has no phone number,
    because a lead without a way to call back is not actionable.
    """
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")

    # Some platforms nest the extracted fields one level down.
    nested = payload.get("extracted_data") or payload.get("custom_data") or {}
    merged = {**payload, **nested} if isinstance(nested, dict) else payload

    lead = {
        field: _first_value(merged, aliases)
        for field, aliases in FIELD_ALIASES.items()
    }
    lead["phone"] = clean_phone(lead["phone"])
    lead["email"] = lead["email"].lower()
    lead["urgency"] = normalise_urgency(lead["urgency"])

    if not lead["phone"]:
        raise ValueError("Payload is missing a phone number")
    return lead


def score_lead(lead: dict[str, str]) -> dict[str, Any]:
    """Score a normalised lead from 0 to 100 with a simple points table."""
    breakdown = {
        "name": 10 if lead.get("caller_name") else 0,
        "service": 25 if lead.get("service_requested") else 0,
        "preferred_time": 20 if lead.get("preferred_time") else 0,
        "urgency": {"high": 20, "medium": 10}.get(lead.get("urgency", ""), 0),
        "budget": 15 if lead.get("budget_range") else 0,
        "email": 10 if lead.get("email") else 0,
    }
    score = sum(breakdown.values())
    if score >= 70:
        tier = "hot"
    elif score >= 40:
        tier = "warm"
    else:
        tier = "cold"
    return {"score": score, "tier": tier, "breakdown": breakdown}


def split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def build_gohighlevel_payloads(
    lead: dict[str, str],
    scoring: dict[str, Any],
    location_id: str = "YOUR_GHL_LOCATION_ID",
    pipeline_id: str = "YOUR_GHL_PIPELINE_ID",
    pipeline_stage_id: str = "YOUR_GHL_PIPELINE_STAGE_ID",
) -> dict[str, Any]:
    """Build the contact upsert and opportunity payloads for GoHighLevel."""
    first_name, last_name = split_name(lead.get("caller_name", ""))
    service = lead.get("service_requested") or "General enquiry"

    contact = {
        "locationId": location_id,
        "firstName": first_name,
        "lastName": last_name,
        "phone": lead.get("phone", ""),
        "email": lead.get("email", ""),
        "source": "AI voice agent",
        "tags": ["ai-voice-agent", f"lead-{scoring['tier']}"],
        "customFields": [
            {"key": "service_requested", "field_value": service},
            {"key": "preferred_time", "field_value": lead.get("preferred_time", "")},
            {"key": "urgency", "field_value": lead.get("urgency", "")},
            {"key": "budget_range", "field_value": lead.get("budget_range", "")},
            {"key": "lead_score", "field_value": str(scoring["score"])},
            {"key": "call_summary", "field_value": lead.get("call_summary", "")},
            {"key": "call_id", "field_value": lead.get("call_id", "")},
        ],
    }

    opportunity = {
        "locationId": location_id,
        "pipelineId": pipeline_id,
        "pipelineStageId": pipeline_stage_id,
        "name": f"{service} - {lead.get('caller_name') or lead.get('phone', '')}",
        "status": "open",
        "source": "AI voice agent",
        # contactId is filled in after the contact upsert returns an id.
        "contactId": "FILLED_AFTER_CONTACT_UPSERT",
    }

    return {"contact": contact, "opportunity": opportunity}


def process_payload(payload: dict[str, Any], **config: str) -> dict[str, Any]:
    """Full pipeline: normalise, score, and build CRM payloads."""
    lead = normalise_payload(payload)
    scoring = score_lead(lead)
    payloads = build_gohighlevel_payloads(lead, scoring, **config)
    return {"lead": lead, "scoring": scoring, "gohighlevel": payloads}
