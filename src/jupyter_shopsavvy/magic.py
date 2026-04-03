"""IPython magic commands for ShopSavvy."""

import json
import os
from typing import Optional

from IPython.core.magic import Magics, magics_class, line_magic, cell_magic
from IPython.core.magic_arguments import argument, magic_arguments, parse_argstring
from IPython.display import display, HTML, JSON

from shopsavvy import ShopSavvyDataAPI


_client: Optional[ShopSavvyDataAPI] = None


def _get_client() -> ShopSavvyDataAPI:
    global _client
    if _client is None:
        api_key = os.environ.get("SHOPSAVVY_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "Set SHOPSAVVY_API_KEY environment variable. "
                "Get your key at https://shopsavvy.com/data"
            )
        _client = ShopSavvyDataAPI(api_key=api_key)
    return _client


@magics_class
class ShopSavvyMagics(Magics):
    """ShopSavvy magic commands for Jupyter notebooks."""

    @line_magic
    @magic_arguments()
    @argument("query", nargs="+", help="Search query")
    @argument("--limit", "-l", type=int, default=5, help="Max results")
    @argument("--json", action="store_true", help="Output raw JSON")
    def shopsavvy_search(self, line: str):
        """Search for products: %shopsavvy_search AirPods Pro"""
        args = parse_argstring(self.shopsavvy_search, line)
        query = " ".join(args.query)
        client = _get_client()
        result = client.search_products(query, limit=args.limit)

        if args.json:
            display(JSON(result))
            return

        products = result.get("data", [])
        if not products:
            print(f"No products found for '{query}'")
            return

        rows = []
        for p in products:
            name = p.get("name") or p.get("title") or "—"
            brand = p.get("brand") or "—"
            price = p.get("lowest_price") or p.get("price")
            price_str = f"${float(price):.2f}" if price else "—"
            asin = p.get("asin") or "—"
            rows.append(f"<tr><td>{name[:60]}</td><td>{brand}</td><td>{price_str}</td><td>{asin}</td></tr>")

        html = f"""
        <table style="border-collapse: collapse; width: 100%;">
        <tr style="background: #f0f0f0;"><th style="text-align:left;padding:8px;">Product</th><th style="text-align:left;padding:8px;">Brand</th><th style="text-align:left;padding:8px;">Price</th><th style="text-align:left;padding:8px;">ASIN</th></tr>
        {"".join(rows)}
        </table>
        <p style="color:#888;font-size:12px;">{len(products)} result(s) for "{query}"</p>
        """
        display(HTML(html))

    @line_magic
    @magic_arguments()
    @argument("identifier", help="ASIN, barcode, or URL")
    @argument("--json", action="store_true", help="Output raw JSON")
    def shopsavvy_price(self, line: str):
        """Get current prices: %shopsavvy_price B0D1XD1ZV3"""
        args = parse_argstring(self.shopsavvy_price, line)
        client = _get_client()
        result = client.get_current_offers(args.identifier)

        if args.json:
            display(JSON(result))
            return

        product = result.get("data", [{}])
        if isinstance(product, list):
            product = product[0] if product else {}
        offers = product.get("offers") or product.get("data") or []

        if not offers:
            print(f"No offers found for '{args.identifier}'")
            return

        sorted_offers = sorted(offers, key=lambda o: float(o.get("price") or o.get("price_retailer") or 999999))
        rows = []
        for i, o in enumerate(sorted_offers):
            price = float(o.get("price") or o.get("price_retailer") or 0)
            retailer = o.get("retailer") or o.get("store") or "—"
            condition = o.get("condition") or "—"
            style = "font-weight:bold;color:#16a34a;" if i == 0 else ""
            rows.append(f"<tr><td style='{style}padding:8px;'>${price:.2f}</td><td style='padding:8px;'>{retailer}</td><td style='padding:8px;'>{condition}</td></tr>")

        name = product.get("name") or product.get("title") or args.identifier
        html = f"""
        <h4>{name}</h4>
        <table style="border-collapse: collapse; width: 100%;">
        <tr style="background: #f0f0f0;"><th style="text-align:left;padding:8px;">Price</th><th style="text-align:left;padding:8px;">Retailer</th><th style="text-align:left;padding:8px;">Condition</th></tr>
        {"".join(rows)}
        </table>
        <p style="color:#888;font-size:12px;">{len(sorted_offers)} offer(s)</p>
        """
        display(HTML(html))

    @line_magic
    @magic_arguments()
    @argument("identifier", help="ASIN, barcode, or URL")
    @argument("--days", "-d", type=int, default=30, help="Days of history")
    @argument("--json", action="store_true", help="Output raw JSON")
    def shopsavvy_history(self, line: str):
        """Get price history: %shopsavvy_history B0D1XD1ZV3 --days 90"""
        args = parse_argstring(self.shopsavvy_history, line)
        client = _get_client()

        from datetime import datetime, timedelta
        end = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=args.days)).strftime("%Y-%m-%d")

        result = client.get_price_history(args.identifier, start, end)

        if args.json:
            display(JSON(result))
            return

        product = result.get("data", [{}])
        if isinstance(product, list):
            product = product[0] if product else {}
        history = product.get("history") or product.get("price_history") or product.get("data") or []

        if not history:
            print(f"No price history for '{args.identifier}'")
            return

        prices = [float(h.get("price") or h.get("price_retailer") or h.get("min_price") or 0) for h in history if float(h.get("price") or h.get("price_retailer") or h.get("min_price") or 0) > 0]
        if prices:
            html = f"""
            <h4>Price History: {args.identifier} ({args.days} days)</h4>
            <table style="border-collapse: collapse;">
            <tr><td style="padding:4px 12px;"><b>Low</b></td><td style="color:#16a34a;">${min(prices):.2f}</td></tr>
            <tr><td style="padding:4px 12px;"><b>High</b></td><td style="color:#dc2626;">${max(prices):.2f}</td></tr>
            <tr><td style="padding:4px 12px;"><b>Average</b></td><td>${sum(prices)/len(prices):.2f}</td></tr>
            <tr><td style="padding:4px 12px;"><b>Data Points</b></td><td>{len(history)}</td></tr>
            </table>
            """
            display(HTML(html))
        else:
            print(f"{len(history)} data points, but no valid prices found")

    @line_magic
    def shopsavvy_usage(self, line: str):
        """Check API usage: %shopsavvy_usage"""
        client = _get_client()
        result = client.get_usage()
        period = result.get("data", {}).get("current_period", result.get("data", {}))
        used = period.get("credits_used", 0)
        limit = period.get("credits_limit", 0)
        remaining = max(0, limit - used)
        pct = round((used / limit) * 100) if limit > 0 else 0

        bar_filled = round((pct / 100) * 20)
        bar = "█" * bar_filled + "░" * (20 - bar_filled)
        print(f"API Usage: {bar} {pct}%")
        print(f"  {used:,} / {limit:,} used, {remaining:,} remaining")


def load_ipython_extension(ipython):
    """Load the ShopSavvy magic extension: %load_ext jupyter_shopsavvy"""
    ipython.register_magics(ShopSavvyMagics)


def unload_ipython_extension(ipython):
    """Unload the extension."""
    pass
