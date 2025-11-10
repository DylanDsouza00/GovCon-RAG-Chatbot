from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests


class SamApiError(Exception):
    """Raised when the SAM.gov API returns an error response."""


def _safe_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return _safe_text(value[0]) if value else None
    if isinstance(value, dict):
        for key in ("code", "value", "description", "name", "text", "zipcode"):
            if key in value and value[key]:
                return str(value[key])
        return None
    value = str(value).strip()
    return value or None


@dataclass
class Opportunity:
    notice_id: str
    title: str
    posted_date: str
    response_deadline: Optional[str]
    set_aside: Optional[str]
    naics_code: Optional[str]
    agency: Optional[str]
    place_of_performance: Optional[str]
    url: Optional[str]
    description: Optional[str]

    @classmethod
    def from_api(cls, data: Dict[str, Any]) -> "Opportunity":
        office = _safe_text(data.get("fullParentPathName"))
        pop_raw = data.get("placeOfPerformance") or {}
        if isinstance(pop_raw, list) and pop_raw:
            pop_raw = pop_raw[0]
        if not isinstance(pop_raw, dict):
            pop_raw = {}

        pop_parts = [
            _safe_text(pop_raw.get("city")),
            _safe_text(pop_raw.get("state") or pop_raw.get("stateName")),
            _safe_text(
                pop_raw.get("zip")
                or pop_raw.get("zipcode")
                or pop_raw.get("zipCode")
                or pop_raw.get("zipCode4")
            ),
        ]
        pop_text = ", ".join([p for p in pop_parts if p]) or None

        return cls(
            notice_id=data.get("noticeId", ""),
            title=_safe_text(data.get("title")) or "Untitled Opportunity",
            posted_date=_safe_text(data.get("postedDate")),
            response_deadline=_safe_text(
                data.get("responseDeadLine")
                or data.get("responseDeadline")
                or data.get("responseDeadlineText")
            ),
            set_aside=_safe_text(
                data.get("typeOfSetAsideDescription") or data.get("typeOfSetAside")
            ),
            naics_code=_safe_text(data.get("naicsCode")),
            agency=office,
            place_of_performance=pop_text,
            url=_safe_text(data.get("uiLink") or data.get("landingPage") or data.get("link")),
            description=_safe_text(data.get("description")),
        )

    def to_dict(self) -> Dict[str, Optional[str]]:
        return {
            "noticeId": self.notice_id,
            "title": self.title,
            "postedDate": self.posted_date,
            "responseDeadline": self.response_deadline,
            "setAside": self.set_aside,
            "naicsCode": self.naics_code,
            "agency": self.agency,
            "placeOfPerformance": self.place_of_performance,
            "url": self.url,
            "description": self.description,
        }


class SamOpportunitiesClient:
    BASE_URL = "https://api.sam.gov/opportunities/v2/search"

    def __init__(self, api_key: Optional[str], timeout: int = 15) -> None:
        self.api_key = api_key
        self.session = requests.Session()
        self.timeout = timeout

    @staticmethod
    def _format_date(value: datetime) -> str:
        return value.strftime("%m/%d/%Y")

    def _ensure_key(self) -> None:
        if not self.api_key:
            raise SamApiError("SAM_API_KEY is not configured. Please add it to your environment.")

    def search(self, posted_from: datetime, posted_to: datetime, **filters: Any) -> Dict[str, Any]:
        """
        Query SAM.gov for opportunities. `posted_from` and `posted_to` must be within one year.
        Additional filters may include: limit, offset, title, ncode (NAICS), typeOfSetAside, state, etc.
        """
        self._ensure_key()

        params: Dict[str, Any] = {
            "api_key": self.api_key,
            "postedFrom": self._format_date(posted_from),
            "postedTo": self._format_date(posted_to),
            "limit": filters.get("limit", 20),
            "offset": filters.get("offset", 0),
        }

        # Include optional filters if provided and non-empty
        optional_keys = [
            "title",
            "keyword",
            "ptype",
            "typeOfSetAside",
            "typeOfSetAsideDescription",
            "ncode",
            "state",
            "zip",
            "organizationName",
            "organizationCode",
            "status",
        ]
        for key in optional_keys:
            value = filters.get(key)
            if value:
                params[key] = value

        response = self.session.get(self.BASE_URL, params=params, timeout=self.timeout)
        if response.status_code == 404:
            return {"results": [], "total": 0, "params": params}
        if response.status_code >= 400:
            raise SamApiError(
                f"SAM.gov API error {response.status_code}: {response.text[:200]}"
            )

        data = response.json()
        records = data.get("opportunitiesData", []) or data.get("records", [])
        opportunities: List[Opportunity] = [Opportunity.from_api(rec) for rec in records]

        total = data.get("totalRecords", len(opportunities))
        return {
            "results": opportunities,
            "total": total,
            "params": params,
        }

