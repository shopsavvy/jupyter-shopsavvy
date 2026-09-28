"""Test fixtures: a fake ShopSavvy Data API behind the real SDK.

Nothing here mocks the SDK itself. The real ``shopsavvy.ShopSavvyDataAPI`` client
is used end to end; only its ``httpx.Client`` is given an ``httpx.MockTransport``
that answers with the response shapes documented at
https://shopsavvy.com/data/documentation (and emitted by the API server). That way
the tests catch mismatches between this package and the SDK's real method names,
signatures, and Pydantic models.
"""

from typing import Any, Callable, Dict, List

import httpx
import pytest


PRODUCT = {
    "title": "Keurig K-Mini Single Serve Coffee Maker, Black",
    "category": "Home & Kitchen > Coffee Makers",
    "brand": "Keurig",
    "color": "Black",
    "model": "K-MINI",
    "shopsavvy": "3ONn300xybP3y66ibqc1",
    "barcode": "611247373064",
    "amazon": "B07G14HTBZ",
    "mpn": "5000200237",
    "images": ["https://images.example.com/keurig.jpg"],
}

OFFERS = [
    {
        "id": "offer-amazon",
        "availability": "in",
        "condition": "new",
        "retailer": "Amazon",
        "price": 74.96,
        "seller": "Palm Tree Deals",
        "URL": "https://www.amazon.com/dp/B07G14HTBZ",
        "timestamp": "2026-09-01T22:36:33.236Z",
    },
    {
        "id": "offer-walmart",
        "availability": "in",
        "condition": "new",
        "retailer": "Walmart",
        "price": 58.86,
        "URL": "https://www.walmart.com/ip/389238886",
        "timestamp": "2026-09-02T22:52:06.802Z",
    },
    {
        "id": "offer-refurb",
        "availability": "out",
        "condition": "refurbished",
        "retailer": "Target",
        "price": 60.34,
        "URL": "https://www.target.com/p/-/A-1",
        "timestamp": "2026-09-01T20:38:25.218Z",
    },
]

# Exact wire shape of an offer's `history`: newest point first; `availability`
# is omitted when it was not observed; `currency` is null on an archived point
# with no recorded currency.
HISTORY = [
    {"availability": "out", "price": 58.86, "currency": "USD", "timestamp": "2026-09-01T00:00:00.000Z"},
    {"availability": "in", "price": 64.99, "currency": "USD", "timestamp": "2026-08-15T00:00:00.000Z"},
    {"price": 79.99, "currency": None, "timestamp": "2026-08-01T00:00:00.000Z"},
]

META = {"request_id": "req-7f3c9a", "credits_used": 1, "credits_remaining": 999, "rate_limit_remaining": 59}


def _search(request: httpx.Request) -> Dict[str, Any]:
    limit = int(request.url.params.get("limit", "20"))
    data = [PRODUCT, {**PRODUCT, "title": "Keurig K-Mini Plus", "shopsavvy": "abc", "barcode": "611247380000", "amazon": "B08"}][:limit]
    return {
        "success": True,
        "data": data,
        "pagination": {"total": 2, "limit": limit, "offset": 0, "returned": len(data)},
        "meta": META,
    }


def _offers(request: httpx.Request) -> Dict[str, Any]:
    return {"success": True, "data": [{**PRODUCT, "offers": OFFERS}], "meta": META}


def _history(request: httpx.Request) -> Dict[str, Any]:
    # One entry per product (same fields as /products/offers), each offer
    # carrying its own `history` array; an offer with no recorded points has [].
    offers = [{**OFFERS[1], "currency": "USD", "history": HISTORY}, {**OFFERS[0], "currency": "USD", "history": []}]
    return {"success": True, "data": [{**PRODUCT, "offers": offers}], "meta": META}


def _usage(request: httpx.Request) -> Dict[str, Any]:
    return {
        "success": True,
        "data": {
            "current_period": {
                "start_date": "2026-09-01",
                "end_date": "2026-09-30",
                "credits_used": 250,
                "credits_limit": 1000,
                "credits_remaining": 750,
                "requests_made": 120,
            },
            "usage_percentage": 25,
        },
    }


def _deals(request: httpx.Request) -> Dict[str, Any]:
    deals = [
        {
            "path": "/deals/keurig-k-mini",
            "title": "Keurig K-Mini at its lowest price",
            "grade": {"letter": "A", "suffix": "-", "value": 0.9, "justification": "Lowest in a year"},
            "pricing": {"current": 58.86, "original": 99.99, "currency": "USD"},
            "retailer": {"name": "Walmart"},
            "url": "https://shopsavvy.com/deals/keurig-k-mini",
            "votes": {"upvotes": 12, "downvotes": 2, "score": 10},
            "comment_count": 3,
            "created_at": "2026-09-01T00:00:00.000Z",
        },
        {
            "path": "/deals/airpods",
            "title": "AirPods Pro deal",
            "grade": {"letter": "C", "suffix": None, "value": 0.5},
            "pricing": {"current": 189.0, "original": 249.0, "currency": "USD"},
            "retailer": {"name": "Amazon"},
            "url": "https://shopsavvy.com/deals/airpods",
            "votes": {"upvotes": 0, "downvotes": 3, "score": -3},
            "comment_count": 0,
            "created_at": "2026-09-02T00:00:00.000Z",
        },
    ]
    limit = int(request.url.params.get("limit", "25"))
    return {
        "success": True,
        "deals": deals[:limit],
        "pagination": {"total": 2, "has_more": False, "limit": limit, "offset": 0},
        "meta": META,
    }


ROUTES: Dict[str, Callable[[httpx.Request], Dict[str, Any]]] = {
    "/v1/products/search": _search,
    "/v1/products/offers": _offers,
    "/v1/products/offers/history": _history,
    "/v1/usage": _usage,
    "/v1/deals": _deals,
}


class FakeAPI:
    """Records every request the SDK sends and answers from ROUTES."""

    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        self.overrides: Dict[str, httpx.Response] = {}

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path in self.overrides:
            return self.overrides[request.url.path]
        route = ROUTES.get(request.url.path)
        if route is None:
            return httpx.Response(404, json={"success": False, "error": "Not found"})
        return httpx.Response(200, json=route(request))

    def last(self, path: str) -> httpx.Request:
        matching = [r for r in self.requests if r.url.path == path]
        assert matching, f"no request was sent to {path}"
        return matching[-1]


@pytest.fixture
def fake_api(monkeypatch: pytest.MonkeyPatch) -> FakeAPI:
    """Route every httpx.Client the SDK creates through the fake API."""
    api = FakeAPI()
    real_client = httpx.Client

    def client_with_fake_transport(*args: Any, **kwargs: Any) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(api.handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", client_with_fake_transport)
    monkeypatch.setenv("SHOPSAVVY_API_KEY", "ss_test_fixture_key")
    return api
