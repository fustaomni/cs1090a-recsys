"""The site prints numbers only through its shared formatters, so zero has no sign (A.382)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "site" / "src" / "App.jsx"
BIND = ROOT / "site" / "src" / "bind.js"


def test_the_results_page_formats_numbers_only_through_the_shared_formatters() -> None:
    text = APP.read_text(encoding="utf-8")
    assert "Intl.NumberFormat" not in text, "App.jsx builds its own number format"
    assert ".toFixed(" not in text, "App.jsx rounds a number outside fixed()"
    assert 'import { bind, formatted } from "./bind.js";' in text
    assert 'import { fixed } from "./mechanisms/lib/format.js";' in text


def test_the_shared_number_format_hides_the_sign_of_zero() -> None:
    text = BIND.read_text(encoding="utf-8")
    assert text.count("Intl.NumberFormat(") == 1, "bind.js holds more than one number format"
    assert 'new Intl.NumberFormat("en-US", { signDisplay: "negative" })' in text
    assert "export function formatted(value) {" in text
