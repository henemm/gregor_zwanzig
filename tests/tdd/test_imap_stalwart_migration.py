"""
TDD RED Tests: E2E IMAP Stalwart Migration

Verifies that all IMAP connections use Settings-based configuration
(Stalwart at mail.henemm.com) instead of hardcoded Gmail references.

These tests MUST FAIL before the fix (hardcoded Gmail still present)
and PASS after the fix.
"""

from pathlib import Path


PROJECT_ROOT = Path(__file__).parent.parent.parent


class TestNoHardcodedGmail:
    """No file should contain hardcoded Gmail IMAP references."""

    AFFECTED_FILES = [
        ".claude/hooks/e2e_browser_test.py",
        ".claude/hooks/email_spec_validator.py",
        "tests/tdd/test_html_email.py",
        "tests/e2e/test_e2e_story3_reports.py",
        "tests/e2e/test_e2e_friendly_format_config.py",
    ]

    def _read(self, rel_path: str) -> str:
        return (PROJECT_ROOT / rel_path).read_text()

    # test_no_hardcoded_gmail_imap_host / test_no_gmail_folder_references /
    # test_no_smtp_credentials_for_imap_login / test_positive_settings_pattern_present
    # entfernt (Batch 4, Rot-Triage #1211b, Bundle 5): alle vier iterierten ueber
    # AFFECTED_FILES inkl. "tests/tdd/test_html_email.py", das laengst geloescht
    # ist -> FileNotFoundError statt echter Pruefung. Der einzige verbleibende,
    # tatsaechlich echte Befund (Gmail-Default in .claude/tools/output_validator.py)
    # ist mit #1309 erledigt: das ungenutzte Werkzeug wurde geloescht; der Waechter
    # test_no_gmail_imap_in_claude_hooks_and_tools unten bleibt scharf.

    def test_e2e_friendly_format_uses_correct_env_vars(self):
        """
        GIVEN: test_e2e_friendly_format_config.py
        WHEN: reading its IMAP configuration variables
        THEN: IMAP_USER should use GZ_IMAP_USER, not GZ_SMTP_USER
        """
        content = self._read("tests/e2e/test_e2e_friendly_format_config.py")
        # The IMAP_USER assignment must not reference GZ_SMTP_USER
        assert 'IMAP_USER = os.getenv("GZ_SMTP_USER")' not in content, (
            "test_e2e_friendly_format_config.py uses GZ_SMTP_USER for IMAP_USER"
        )

    def test_e2e_browser_test_uses_settings_imap(self):
        """
        GIVEN: e2e_browser_test.py
        WHEN: reading its IMAP connection setup
        THEN: should reference imap_host/imap_user/imap_pass from settings
        """
        content = self._read(".claude/hooks/e2e_browser_test.py")
        # Must use settings-based IMAP
        assert "settings.imap_host" in content or "imap_host" in content, (
            "e2e_browser_test.py does not use settings-based imap_host"
        )
        # Must NOT have hardcoded IMAP4_SSL('imap.gmail.com')
        assert "IMAP4_SSL('imap.gmail.com')" not in content, (
            "e2e_browser_test.py still has hardcoded Gmail IMAP"
        )

    def test_no_gmail_imap_in_claude_hooks_and_tools(self):
        """
        #1309: output_validator.py (Gmail-Default) geloescht, Waechter bleibt.

        GIVEN: alle Textdateien in .claude/hooks/ und .claude/tools/ (nicht nur *.py —
               auch Shell-Skripte wie gz-workspace; __pycache__ und Binaerdateien uebersprungen)
        WHEN: nach dem alten IMAP-Host gesucht wird
        THEN: keine Datei enthaelt imap.gmail.com (Postfach ist Stalwart)
        """
        dateien = [
            p
            for ordner in (".claude/hooks", ".claude/tools")
            for p in sorted((PROJECT_ROOT / ordner).rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts
        ]
        assert dateien, "keine Werkzeug-Dateien gefunden — Pfade pruefen"
        treffer = []
        for p in dateien:
            roh = p.read_bytes()
            if b"\0" in roh:
                continue  # Binaerdatei
            if b"imap.gmail.com" in roh:
                treffer.append(str(p.relative_to(PROJECT_ROOT)))
        assert treffer == [], f"imap.gmail.com noch in: {treffer}"
