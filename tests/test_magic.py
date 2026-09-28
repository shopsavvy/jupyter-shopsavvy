"""End-to-end tests for the %shopsavvy_* magics in a real IPython shell."""

import pytest
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

import jupyter_shopsavvy.magic as magic_module

MAGICS = ("shopsavvy_search", "shopsavvy_price", "shopsavvy_history", "shopsavvy_usage")


@pytest.fixture
def shell(fake_api):
    magic_module._client = None
    magic_module._client_key = None
    ip = InteractiveShell.instance()
    ip.run_line_magic("load_ext", "jupyter_shopsavvy")
    yield ip
    ip.run_line_magic("unload_ext", "jupyter_shopsavvy")
    magic_module._client = None
    magic_module._client_key = None


def _html(cap) -> str:
    htmls = [o.data["text/html"] for o in cap.outputs if "text/html" in o.data]
    assert htmls, f"expected HTML output, got stdout={cap.stdout!r}"
    return htmls[-1]


def test_load_ext_registers_every_magic(shell):
    registered = shell.magics_manager.magics["line"]
    for name in MAGICS:
        assert name in registered


def test_unload_ext_removes_every_magic(shell):
    shell.run_line_magic("unload_ext", "jupyter_shopsavvy")
    registered = shell.magics_manager.magics["line"]
    for name in MAGICS:
        assert name not in registered
    shell.run_line_magic("load_ext", "jupyter_shopsavvy")


def test_search_renders_table_and_sends_query(shell, fake_api):
    with capture_output() as cap:
        shell.run_line_magic("shopsavvy_search", "keurig k mini --limit 2")
    html = _html(cap)
    assert "Keurig K-Mini Single Serve Coffee Maker, Black" in html
    assert "611247373064" in html
    assert "B07G14HTBZ" in html
    assert '2 result(s) for "keurig k mini"' in html

    request = fake_api.last("/v1/products/search")
    assert request.url.params["q"] == "keurig k mini"
    assert request.url.params["limit"] == "2"
    assert request.headers["Authorization"] == "Bearer ss_test_fixture_key"


def test_search_json_returns_the_response_as_a_dict(shell):
    result = shell.run_line_magic("shopsavvy_search", "keurig --json --limit 1")
    assert result["success"] is True
    assert result["data"][0]["title"].startswith("Keurig K-Mini")
    assert result["pagination"]["returned"] == 1


def test_price_sorts_offers_lowest_first(shell, fake_api):
    with capture_output() as cap:
        shell.run_line_magic("shopsavvy_price", "611247373064")
    html = _html(cap)
    assert "<h4>Keurig K-Mini Single Serve Coffee Maker, Black</h4>" in html
    assert html.index("$58.86") < html.index("$60.34") < html.index("$74.96")
    assert "font-weight:bold;color:#16a34a;padding:8px;'>$58.86" in html
    assert "3 offer(s)" in html
    assert fake_api.last("/v1/products/offers").url.params["ids"] == "611247373064"


def test_price_json_returns_offers_nested_under_the_product(shell):
    result = shell.run_line_magic("shopsavvy_price", "611247373064 --json")
    assert len(result["data"][0]["offers"]) == 3


def test_price_with_no_offers_says_so(shell, fake_api):
    import httpx

    fake_api.overrides["/v1/products/offers"] = httpx.Response(
        200, json={"success": True, "data": [{"title": "Nothing", "shopsavvy": "x", "offers": []}]}
    )
    with capture_output() as cap:
        shell.run_line_magic("shopsavvy_price", "000")
    assert "No offers found for '000'" in cap.stdout


def test_history_summarizes_every_price_point(shell, fake_api):
    with capture_output() as cap:
        shell.run_line_magic("shopsavvy_history", "611247373064 --days 60")
    html = _html(cap)
    assert "Price History: 611247373064 (60 days)" in html
    assert "$58.86" in html  # low
    assert "$79.99" in html  # high
    assert "$67.95" in html  # average of 79.99, 64.99, 58.86
    assert "<td>3</td>" in html
    assert fake_api.last("/v1/products/offers/history").url.params["ids"] == "611247373064"


def test_usage_prints_credit_meter(shell, capsys):
    with capture_output() as cap:
        shell.run_line_magic("shopsavvy_usage", "")
    assert "25%" in cap.stdout
    assert "250 / 1,000 used, 750 remaining" in cap.stdout


def test_missing_api_key_raises_a_helpful_error(shell, monkeypatch):
    monkeypatch.delenv("SHOPSAVVY_API_KEY")
    magic_module._client = None
    with pytest.raises(RuntimeError, match="SHOPSAVVY_API_KEY"):
        magic_module._get_client()


def test_product_titles_are_html_escaped(shell, fake_api):
    import httpx

    fake_api.overrides["/v1/products/search"] = httpx.Response(200, json={
        "success": True,
        "data": [{"title": "<script>alert(1)</script>", "shopsavvy": "x"}],
        "pagination": {"total": 1, "limit": 5, "offset": 0, "returned": 1},
    })
    with capture_output() as cap:
        shell.run_line_magic("shopsavvy_search", "anything")
    html = _html(cap)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
