"""IPython magic commands for ShopSavvy.

Every command goes through the official ``shopsavvy-sdk`` client, whose methods
return Pydantic models (not dicts). Fields used here are the ones the Data API
actually sends: products carry ``title``/``brand``/``barcode``/``amazon``, and
offers carry ``retailer``/``price``/``currency``/``condition``/``availability``/``URL``.
"""

import html
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from IPython.core.magic import Magics, line_magic, magics_class
from IPython.core.magic_arguments import argument, magic_arguments, parse_argstring
from IPython.display import HTML, display

from shopsavvy import ShopSavvyDataAPI, create_client


_client: Optional[ShopSavvyDataAPI] = None
_client_key: Optional[str] = None


def _get_client() -> ShopSavvyDataAPI:
    """Return a client for the current ``SHOPSAVVY_API_KEY``.

    The client is cached per key, so changing the environment variable inside a
    running notebook takes effect on the next command.
    """
    global _client, _client_key
    api_key = os.environ.get("SHOPSAVVY_API_KEY", "")
    if not api_key:
        raise RuntimeError(
            "Set the SHOPSAVVY_API_KEY environment variable. "
            "Get your key at https://shopsavvy.com/data"
        )
    if _client is None or _client_key != api_key:
        _client = create_client(api_key)
        _client_key = api_key
    return _client


def _field(item: Any, name: str) -> Any:
    """Read a field from an SDK model or a plain dict.

    ``Offer.history`` entries are plain dicts in shopsavvy-sdk 1.1.0 and
    ``PriceHistoryEntry`` models in later releases.
    """
    if isinstance(item, dict):
        return item.get(name)
    return getattr(item, name, None)


def _money(price: Optional[float], currency: Optional[str]) -> str:
    """Format a price in its own currency.

    A missing currency is shown as a bare number rather than assumed to be USD:
    archived history points can legitimately carry no recorded currency.
    """
    if price is None:
        return "—"
    if currency == "USD":
        return f"${price:,.2f}"
    if currency:
        return f"{price:,.2f} {currency}"
    return f"{price:,.2f}"


def _cell(value: Any) -> str:
    return html.escape(str(value)) if value not in (None, "") else "—"


_TH = 'style="text-align:left;padding:8px;"'
_TD = 'style="padding:8px;"'


@magics_class
class ShopSavvyMagics(Magics):
    """ShopSavvy magic commands for Jupyter notebooks."""

    @line_magic
    @magic_arguments()
    @argument("query", nargs="+", help="Search query")
    @argument("--limit", "-l", type=int, default=5, help="Max results")
    @argument("--json", action="store_true", help="Return the raw API response as a dict")
    def shopsavvy_search(self, line: str):
        """Search for products: %shopsavvy_search AirPods Pro"""
        args = parse_argstring(self.shopsavvy_search, line)
        query = " ".join(args.query)
        result = _get_client().search_products(query, limit=args.limit)

        if args.json:
            return result.model_dump(mode="json")

        products = result.data
        if not products:
            print(f"No products found for '{query}'")
            return None

        rows = "".join(
            f"<tr><td {_TD}>{_cell(p.title[:80])}</td><td {_TD}>{_cell(p.brand)}</td>"
            f"<td {_TD}>{_cell(p.barcode)}</td><td {_TD}>{_cell(p.amazon)}</td></tr>"
            for p in products
        )
        display(HTML(
            f'<table style="border-collapse:collapse;width:100%;">'
            f"<tr><th {_TH}>Product</th><th {_TH}>Brand</th><th {_TH}>Barcode</th><th {_TH}>ASIN</th></tr>"
            f"{rows}</table>"
            f'<p style="color:#888;font-size:12px;">{len(products)} result(s) for "{html.escape(query)}"</p>'
        ))
        return None

    @line_magic
    @magic_arguments()
    @argument("identifier", help="Barcode, ASIN, URL, model number, or ShopSavvy product ID")
    @argument("--json", action="store_true", help="Return the raw API response as a dict")
    def shopsavvy_price(self, line: str):
        """Compare current prices: %shopsavvy_price B0D1XD1ZV3"""
        args = parse_argstring(self.shopsavvy_price, line)
        result = _get_client().get_current_offers(args.identifier)

        if args.json:
            return result.model_dump(mode="json")

        product = result.data[0] if result.data else None
        offers = [o for o in (product.offers if product else []) if o.price is not None]
        if not offers:
            print(f"No offers found for '{args.identifier}'")
            return None

        # The offers endpoint returns USD-denominated offers only (see the Data API
        # docs), so an offer without an explicit currency is a USD offer.
        offers.sort(key=lambda o: o.price)
        rows = []
        for i, o in enumerate(offers):
            style = "font-weight:bold;color:#16a34a;" if i == 0 else ""
            retailer = _cell(o.retailer)
            if o.URL:
                retailer = f'<a href="{html.escape(o.URL)}" target="_blank">{retailer}</a>'
            rows.append(
                f"<tr><td style='{style}padding:8px;'>{_money(o.price, o.currency or 'USD')}</td>"
                f"<td {_TD}>{retailer}</td><td {_TD}>{_cell(o.condition)}</td>"
                f"<td {_TD}>{_cell(o.availability)}</td></tr>"
            )

        display(HTML(
            f"<h4>{_cell(product.title)}</h4>"
            f'<table style="border-collapse:collapse;width:100%;">'
            f"<tr><th {_TH}>Price</th><th {_TH}>Retailer</th><th {_TH}>Condition</th><th {_TH}>Availability</th></tr>"
            f"{''.join(rows)}</table>"
            f'<p style="color:#888;font-size:12px;">{len(offers)} offer(s)</p>'
        ))
        return None

    @line_magic
    @magic_arguments()
    @argument("identifier", help="Barcode, ASIN, URL, model number, or ShopSavvy product ID")
    @argument("--days", "-d", type=int, default=30, help="Days of history")
    @argument("--json", action="store_true", help="Return the raw API response as a dict")
    def shopsavvy_history(self, line: str):
        """Summarize price history: %shopsavvy_history B0D1XD1ZV3 --days 90"""
        args = parse_argstring(self.shopsavvy_history, line)
        end = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=args.days)).strftime("%Y-%m-%d")
        result = _get_client().get_price_history(args.identifier, start, end)

        if args.json:
            return result.model_dump(mode="json")

        # The response is a list of products, each with offers, each offer
        # carrying its own `history` of {timestamp, price, currency, availability}.
        points: List[Dict[str, Any]] = []
        for product in result.data:
            for offer in _field(product, "offers") or []:
                for h in _field(offer, "history") or []:
                    price = _field(h, "price")
                    if price is not None:
                        points.append({"price": float(price), "currency": _field(h, "currency")})

        if not points:
            print(f"No price history for '{args.identifier}'")
            return None

        prices = [p["price"] for p in points]
        currencies = {p["currency"] for p in points if p["currency"]}
        currency = currencies.pop() if len(currencies) == 1 else None
        display(HTML(
            f"<h4>Price History: {_cell(args.identifier)} ({args.days} days)</h4>"
            f'<table style="border-collapse:collapse;">'
            f'<tr><td style="padding:4px 12px;"><b>Low</b></td><td style="color:#16a34a;">{_money(min(prices), currency)}</td></tr>'
            f'<tr><td style="padding:4px 12px;"><b>High</b></td><td style="color:#dc2626;">{_money(max(prices), currency)}</td></tr>'
            f'<tr><td style="padding:4px 12px;"><b>Average</b></td><td>{_money(sum(prices) / len(prices), currency)}</td></tr>'
            f'<tr><td style="padding:4px 12px;"><b>Data Points</b></td><td>{len(points)}</td></tr>'
            f"</table>"
        ))
        return None

    @line_magic
    def shopsavvy_usage(self, line: str):
        """Check API usage: %shopsavvy_usage"""
        usage = _get_client().get_usage().data
        used = usage.credits_used
        total = usage.credits_total
        pct = usage.usage_percentage
        filled = max(0, min(20, round(pct / 5)))
        print(f"API Usage: {'█' * filled}{'░' * (20 - filled)} {pct}%")
        print(f"  {used:,} / {total:,} used, {usage.credits_remaining:,} remaining")
        return None


def load_ipython_extension(ipython):
    """Load the ShopSavvy magic extension: %load_ext jupyter_shopsavvy"""
    ipython.register_magics(ShopSavvyMagics)


def unload_ipython_extension(ipython):
    """Unload the extension: %unload_ext jupyter_shopsavvy"""
    for name in ("shopsavvy_search", "shopsavvy_price", "shopsavvy_history", "shopsavvy_usage"):
        ipython.magics_manager.magics["line"].pop(name, None)
