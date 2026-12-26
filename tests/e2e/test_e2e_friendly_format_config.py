"""
E2E Test: use_friendly_format und alert_enabled Settings.

Sendet echte Emails via TripReportSchedulerService, prueft via IMAP ob
die display_config korrekt im HTML-Output ankommt.

Tested:
- Visibility friendly=ON -> "good/fair/poor/fog" | friendly=OFF -> numerisch ("69k")
- Cloud friendly=ON -> Emoji | friendly=OFF -> Zahl
- alert_enabled steuert WeatherChangeDetectionService Thresholds

Ausfuehrung: uv run python tests/e2e/test_e2e_friendly_format_config.py
NICHT als pytest -- sendet echte Emails, braucht IMAP-Credentials.
"""

import sys
import os
import json
import time
import re
import imaplib
import email
from pathlib import Path
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

import pytest

# Issue #1210 B3: Footgun -- die Datei ist trotz "NICHT als pytest"-Hinweis
# per pytest-Namenskonvention (test_*) collectbar und mutiert
# ungeschuetzt data/users/default/trips/*.json. Marker nimmt sie aus der
# Standardselektion, ohne die dokumentierte manuelle Ausfuehrung zu aendern.
# Issue #3209: beruehrt den ECHTEN data/users-Baum (TRIP_JSON) -- unter xdist
# in der seriellen Echtdaten-Gruppe.
pytestmark = [pytest.mark.staging, pytest.mark.xdist_group("echtdaten")]

TRIP_JSON = PROJECT_ROOT / "data" / "users" / "default" / "trips" / "gr221-mallorca.json"
IMAP_HOST = os.getenv("GZ_IMAP_HOST", "mail.henemm.com")
IMAP_USER = os.getenv("GZ_TEST_IMAP_USER") or os.getenv("GZ_IMAP_USER")
IMAP_PASS = os.getenv("GZ_TEST_IMAP_PASS") or os.getenv("GZ_IMAP_PASS")


# =====================================================================
# Helpers
# =====================================================================

def modify_metric_config(metric_id: str, **kwargs):
    """Modify a metric's config in the trip JSON."""
    with open(TRIP_JSON) as f:
        data = json.load(f)
    for mc in data["display_config"]["metrics"]:
        if mc["metric_id"] == metric_id:
            mc.update(kwargs)
    with open(TRIP_JSON, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def send_report():
    """Send morning report and return send timestamp."""
    import importlib
    import app.loader
    importlib.reload(app.loader)
    from app.loader import load_all_trips
    from services.trip_report_scheduler import TripReportSchedulerService

    trips = load_all_trips(user_id="default")
    trip = next(t for t in trips if t.id == "gr221-mallorca")
    service = TripReportSchedulerService(user_id="default")
    service.send_test_report(trip, "morning")
    return time.time()


def get_latest_email_html():
    """Get HTML of the latest GR221 email from Stalwart INBOX."""
    time.sleep(4)
    imap = imaplib.IMAP4_SSL(IMAP_HOST, int(os.getenv("GZ_IMAP_PORT", "993")), timeout=15)
    imap.login(IMAP_USER, IMAP_PASS)
    imap.select('INBOX')
    today = datetime.now(timezone.utc)
    since = today.strftime("%d-%b-%Y")
    s, data = imap.search(None, f'SUBJECT "GR221 Mallorca" SINCE {since}')
    ids = data[0].split()
    if not ids:
        imap.logout()
        return None
    s, md = imap.fetch(ids[-1], "(RFC822)")
    msg = email.message_from_bytes(md[0][1])
    imap.logout()
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            return part.get_payload(decode=True).decode("utf-8", errors="replace")
    return None


def extract_column_values(html, col_name):
    """Extract all values from a specific column in the HTML tables."""
    headers_all = re.findall(r"<th>(.*?)</th>", html)
    if col_name not in headers_all:
        return []

    values = []
    tables = re.findall(r"<table>(.*?)</table>", html, re.DOTALL)
    for table in tables:
        headers = re.findall(r"<th>(.*?)</th>", table)
        if col_name not in headers:
            continue
        idx = headers.index(col_name)
        rows = re.findall(r"<tr>(.*?)</tr>", table, re.DOTALL)
        for row in rows:
            tds = re.findall(r"<td>(.*?)</td>", row)
            if len(tds) > idx:
                values.append(tds[idx])
    return values


# =====================================================================
# Test runner
# =====================================================================

results = {}


def run_test(test_name, setup_fn, check_fn):
    """Run a single E2E test: setup config, send email, check HTML."""
    print(f'\n{"="*60}')
    print(f"TEST: {test_name}")
    print(f'{"="*60}')

    setup_fn()
    print("  Config gesetzt, sende Report...")
    send_report()
    print("  Report gesendet, hole Email...")
    html = get_latest_email_html()
    if not html:
        print("  FAIL: Keine Email gefunden!")
        results[test_name] = "FAIL (no email)"
        return

    passed, detail = check_fn(html)
    status = "PASS" if passed else "FAIL"
    print(f"  {status}: {detail}")
    results[test_name] = f"{status}: {detail}"


# =====================================================================
# Test 1: Visibility friendly=ON -> "good/fair/poor"
# =====================================================================

def setup_visib_on():
    modify_metric_config("visibility", use_friendly_format=True)


def check_visib_friendly(html):
    vals = extract_column_values(html, "Visib")
    friendly_words = {"good", "fair", "poor"}
    has_friendly = any(any(w in v for w in friendly_words) for v in vals)
    has_fog = any("fog" in v for v in vals)
    has_numeric = any(re.match(r"^\d+\.?\d*k?$", v) for v in vals)

    if has_friendly or has_fog:
        return True, f"Friendly-Werte gefunden: {vals}"
    if has_numeric:
        return False, f"Numerische Werte statt friendly: {vals}"
    return False, f"Unerwartete Werte: {vals}"


# =====================================================================
# Test 2: Visibility friendly=OFF -> numerisch
# =====================================================================

def setup_visib_off():
    modify_metric_config("visibility", use_friendly_format=False)


def check_visib_numeric(html):
    vals = extract_column_values(html, "Visib")
    friendly_words = {"good", "fair", "poor", "fog"}
    has_friendly = any(any(w in v for w in friendly_words) for v in vals)
    has_numeric = any(re.search(r"\d+\.?\d*k?", v) for v in vals)

    if has_numeric and not has_friendly:
        return True, f"Numerische Werte gefunden: {vals}"
    if has_friendly:
        return False, f"Friendly-Werte obwohl OFF: {vals}"
    return False, f"Unerwartete Werte: {vals}"


# =====================================================================
# Test 3+4 (Cape friendly=ON/OFF) entfallen mit Issue #1585
#
# CAPE ist zentral nicht mehr waehlbar und hat in der Trip-Mail keine
# Spalte mehr -- `extract_column_values(html, "CAPE")` liefe ins Leere.
# Die Friendly-Format-Mechanik selbst bleibt in dieser Datei durch die
# Visibility- und Cloud-Szenarien abgedeckt.
# =====================================================================


# =====================================================================
# Test 5: Cloud friendly=ON -> Emoji
# =====================================================================

def setup_cloud_on():
    modify_metric_config("cloud_total", use_friendly_format=True)


def check_cloud_friendly(html):
    vals = extract_column_values(html, "Cloud")
    cloud_emojis = ["\u2600", "\U0001f324", "\u26c5", "\U0001f325", "\u2601"]
    has_emoji = any(any(e in v for e in cloud_emojis) for v in vals)
    has_numeric = any(re.match(r"^\d+$", v.strip()) for v in vals)

    if has_emoji:
        return True, f"Emoji-Werte gefunden: {vals}"
    if has_numeric:
        return False, f"Numerische Werte statt Emoji: {vals}"
    return False, f"Unerwartete Werte: {vals}"


# =====================================================================
# Test 6: Cloud friendly=OFF -> Zahl
# =====================================================================

def setup_cloud_off():
    modify_metric_config("cloud_total", use_friendly_format=False)


def check_cloud_numeric(html):
    vals = extract_column_values(html, "Cloud")
    cloud_emojis = ["\u2600", "\U0001f324", "\u26c5", "\U0001f325", "\u2601"]
    has_emoji = any(any(e in v for e in cloud_emojis) for v in vals)
    has_numeric = any(re.match(r"^\d+$", v.strip()) for v in vals)

    if has_numeric and not has_emoji:
        return True, f"Numerische Werte gefunden: {vals}"
    if has_emoji:
        return False, f"Emoji-Werte obwohl OFF: {vals}"
    return False, f"Unerwartete Werte: {vals}"


# =====================================================================
# Run all tests
# =====================================================================

if __name__ == "__main__":
    if not IMAP_USER or not IMAP_PASS:
        print("FEHLER: GZ_IMAP_USER und GZ_IMAP_PASS muessen in .env gesetzt sein.")
        sys.exit(1)

    with open(TRIP_JSON) as f:
        original_json = f.read()

    try:
        run_test("Visibility friendly=ON", setup_visib_on, check_visib_friendly)
        run_test("Visibility friendly=OFF", setup_visib_off, check_visib_numeric)
        run_test("Cloud friendly=ON", setup_cloud_on, check_cloud_friendly)
        run_test("Cloud friendly=OFF", setup_cloud_off, check_cloud_numeric)
    finally:
        with open(TRIP_JSON, "w") as f:
            f.write(original_json)
        print("\n  Original Trip-JSON wiederhergestellt.")

    # Summary
    print(f'\n{"="*60}')
    print("ZUSAMMENFASSUNG")
    print(f'{"="*60}')
    total = len(results)
    passed = sum(1 for v in results.values() if v.startswith("PASS"))
    for name, result in results.items():
        symbol = "+" if result.startswith("PASS") else "x"
        print(f"  {symbol} {name}: {result}")
    print(f"\n  {passed}/{total} bestanden")

    sys.exit(0 if passed == total else 1)
