"""Drift-Waechter: das von Hand gepflegte SMS-Kuerzel-Register des
Kanal-Pruefers (``.claude/hooks/_kanal_parser.py``) gegen das Produkt
(``app.metric_catalog``), Issue #3571.

Der Pruefer darf das Register nicht aus dem Produkt importieren (ADR-0127
"Ein Katalog", Fund-Art VALIDATOR_IMPORT); damit seine Handtabelle nicht
unbemerkt vom Produkt abweicht, vergleicht dieser Test beide -- echte
Objekte, ohne Mock. Weicht ein Kuerzel, eine Groesse oder eine fachliche
Reihenfolge ab, ist der Test rot: dann ist entweder das Produkt (bewusst) geaendert und der
Pruefer nachzuziehen, oder der Pruefer falsch.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from app.metric_catalog import (  # noqa: E402
    _METRICS, SMS_MULTI_SYMBOLS_BY_METRIC, SMS_SYMBOL_BY_METRIC,
    STELLEN_ZWEI_FORMEN, standard_form,
)

PARSER = REPO / ".claude" / "hooks" / "_kanal_parser.py"


def _parser():
    spec = importlib.util.spec_from_file_location("_kanal_parser_drift", PARSER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_einzel_kuerzel_gleich_produkt_inklusive_reihenfolge():
    """Ein-Kuerzel-Register: gleiche Groessen, gleiche Kuerzel, gleiche
    Reihenfolge (die Reihenfolge entscheidet den ersten Treffer beim Parsen)."""
    hand = _parser().SMS_KUERZEL_EINZELN
    assert list(hand.items()) == list(SMS_SYMBOL_BY_METRIC.items()), (
        f"Pruefer-Register weicht vom Produkt ab:\n hand    {hand}\n produkt {SMS_SYMBOL_BY_METRIC}")


def test_mehrfach_kuerzel_gleich_produkt_inklusive_kuerzel_reihenfolge_je_eintrag():
    """Mehr-Kuerzel-Register: gleiche Groessen, gleiche Kuerzel, gleiche
    Kuerzel-Reihenfolge JE Eintrag (z. B. thunder ('TH:', 'TH+:')). Die
    Schluessel-Reihenfolge des Dicts ist fachlich bedeutungslos und wird
    bewusst nicht verglichen (sie kippt, wenn ein anderer Test per
    monkeypatch.delitem einen Eintrag entfernt und wieder anhaengt)."""
    hand = _parser().SMS_KUERZEL_MEHRFACH
    produkt = {k: tuple(v) for k, v in SMS_MULTI_SYMBOLS_BY_METRIC.items()}
    assert dict(hand) == produkt, (
        "Pruefer-Mehrfachregister weicht vom Produkt ab (Groessen, Kuerzel oder "
        f"Kuerzel-Reihenfolge je Eintrag):\n hand    {hand}\n produkt {produkt}")


def test_sms_hat_keine_zwei_formen_weder_produkt_noch_pruefer():
    """#3816 (#3260 S5, PO-Entscheidung E2): keine Groesse hat in der SMS zwei
    Formen -- das Produkt fuehrt die SMS an keiner Metrik als Stelle mit zwei
    Formen (``STELLEN_ZWEI_FORMEN``), und der Pruefer kennt keine
    Einfachform-Liste mehr (fruehere Drift-Paarung ``SMS_EINFACHFORM_IDS`` <->
    ``SMS_FORMAT_MODE_METRIC_IDS``, beide entfallen)."""
    produkt = sorted(m for m, stellen in STELLEN_ZWEI_FORMEN.items() if "sms" in stellen)
    assert not produkt, f"Produkt fuehrt eine SMS-Formwahl: {produkt}"
    assert not hasattr(_parser(), "SMS_EINFACHFORM_IDS"), (
        "Pruefer fuehrt noch eine SMS-Einfachform-Liste (SMS_EINFACHFORM_IDS)")


# --- Telegram-Register (#3573, S3 von Epic #3090) ---------------------------------


def test_telegram_kuerzel_gleich_katalog_je_groesse():
    """Handregister der Telegram-Kuerzel (``compact_label``) gegen den Katalog:
    gleiche Groessen, gleiche Kuerzel (Kurzuebersicht und Tabellenkopf)."""
    hand = _parser().TELEGRAM_KUERZEL
    produkt = {m.id: m.compact_label for m in _METRICS}
    assert dict(hand) == produkt, (
        f"Telegram-Register weicht ab:\n hand    {dict(hand)}\n produkt {produkt}")


def test_telegram_zwei_formen_gleich_katalog():
    hand = _parser().TELEGRAM_ZWEI_FORMEN
    produkt = {m for m, stellen in STELLEN_ZWEI_FORMEN.items() if "telegram" in stellen}
    assert set(hand) == produkt, f"hand {sorted(hand)} / produkt {sorted(produkt)}"


def test_telegram_standard_einfach_gleich_katalog_standard_der_zwei_formen():
    """Ohne gespeicherte Wahl gilt der Katalog-Standard; Einfach ist er bei ..."""
    hand = _parser().TELEGRAM_STANDARD_EINFACH
    produkt = {m for m in _parser().TELEGRAM_ZWEI_FORMEN if standard_form(m) == "simplified"}
    assert set(hand) == produkt, f"hand {sorted(hand)} / produkt {sorted(produkt)}"


def test_parser_importiert_kein_produkt():
    """Ohne diesen Strukturwaechter koennte man die Handtabelle wieder durch
    einen Import ersetzen und die Drift-Tests oben waeren trivial gruen.
    # doc-compliance-test (Strukturwaechter, kein Verhaltensnachweis)"""
    from tests.helpers.katalog_verarbeitung_scan import scanne_validatoren
    funde = scanne_validatoren([PARSER], REPO)
    assert funde == [], f"_kanal_parser.py importiert Metrik-Wissen aus dem Produkt: {funde}"


def test_telegram_tabellenspalten_gleich_kanalgrenze_des_produkts():
    """Die Tabelle traegt hoechstens ``max_table_cols - 1`` Zeilen (Slot 0 = Zeit)."""
    from output.renderers.channel_layout import CHANNEL_LIMITS

    assert _parser().TELEGRAM_TABELLEN_SPALTEN == CHANNEL_LIMITS["telegram"]["max_table_cols"] - 1


def test_telegram_wert_symbole_gleich_katalog_je_groesse():
    """#3710: Handregister der Symbole vor den Telegram-Wertzeilen der Orte gegen
    den Katalog (``MetricDefinition.symbol``): gleiche Groessen, gleiche Symbole."""
    hand = _parser().TELEGRAM_WERT_SYMBOLE
    produkt = {m.id: m.symbol for m in _METRICS}
    assert dict(hand) == produkt, (
        f"Symbol-Register weicht ab:\n hand    {dict(hand)}\n produkt {produkt}")


def test_telegram_wert_labels_gleich_katalog_je_groesse_und_sprache():
    """#3712: Handregister der Labels der Trip-Wertzeilen („Symbol Label Wert“ unter
    „Auf einen Blick“) gegen den Katalog (``MetricDefinition.label(lang)``), DE und EN."""
    hand = _parser().TELEGRAM_WERT_LABELS
    produkt = {m.id: (m.label("de"), m.label("en")) for m in _METRICS}
    assert dict(hand) == produkt, (
        f"Label-Register weicht ab:\n hand    {dict(hand)}\n produkt {produkt}")
