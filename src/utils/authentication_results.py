"""RFC-8601-Auswertung des ``Authentication-Results``-Kopfs (#2252, #2961, #4016).

Neutrales Modul (Vorbild ``utils/mail_tls.py``): der Produktions-Eingang
(``services.inbound_email_reader``) und die Mail-Validatoren
(``.claude/hooks/_mail_trust.py``) nutzen dieselbe Auswertung -- eine Kopie,
ein Parser (Entscheidung #2961). Der Code ist mit #4016 unveraendert aus
``services.inbound_email_reader`` hierher gezogen; dort bleiben alle Namen
erreichbar. Spec: docs/specs/modules/authentication_results.md.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthResultSegment:
    """Ein Ergebnis-Segment eines Authentication-Results-Headers (RFC 8601)."""

    method: str
    result: str
    props: dict[str, str]


def _tokenize_auth_results(text: str) -> list[list[str]] | None:
    """Zustandsautomat (#2252, Spec 5a): zerlegt den Header in Abschnitte
    (``;`` nur auf oberster Ebene) aus Woertern (Leerraum-getrennt).
    quoted-strings werden entpackt (``\\``-Escapes aufgeloest), Kommentare
    (verschachtelt) entfernt. Unbalancierte Quotes/Klammern ⇒ ``None``."""
    sections: list[list[str]] = [[]]
    word: list[str] = []
    depth, in_quote, i = 0, False, 0

    def flush() -> None:
        if word:
            sections[-1].append("".join(word))
            word.clear()

    while i < len(text):
        ch = text[i]
        if (in_quote or depth) and ch == "\\":
            if i + 1 >= len(text):
                return None
            if in_quote:
                word.append(text[i + 1])
            i += 2
            continue
        if in_quote:
            in_quote = ch != '"'
            if in_quote:
                word.append(ch)
        elif depth:
            depth += {"(": 1, ")": -1}.get(ch, 0)
        elif ch == '"':
            in_quote = True
        elif ch == "(":
            flush()
            depth = 1
        elif ch == ")":
            return None
        elif ch == ";" or ch.isspace():
            flush()
            if ch == ";":
                sections.append([])
        else:
            word.append(ch)
        i += 1
    if in_quote or depth:
        return None
    flush()
    return sections


def _segment_from_words(words: list[str]) -> AuthResultSegment | None:
    """Erstes Wort ``method=result``, danach Properties ``ptype.property=value``
    (Trennung am ERSTEN ``=``). Ohne ``method=result`` ⇒ ``None``."""
    if not words or "=" not in words[0]:
        return None
    method, result = words[0].split("=", 1)
    if not method or not result:
        return None
    props: dict[str, str] = {}
    for word in words[1:]:
        if "=" in word:
            key, value = word.split("=", 1)
            props.setdefault(key.lower(), value)
    return AuthResultSegment(method.lower(), result.lower(), props)


def _has_duplicate_property(words: list[str]) -> bool:
    """F002 (#2252): derselbe ``ptype.property``-Schluessel zweimal in einem
    Abschnitt ist mehrdeutig ⇒ der ganze Header gilt als unlesbar (fail-closed,
    nie "erster/letzter gewinnt")."""
    keys = [w.split("=", 1)[0].lower() for w in words[1:] if "=" in w]
    return len(keys) != len(set(keys))


def parse_authentication_results_segments(
    header_value: str,
) -> tuple[str | None, list[AuthResultSegment]] | None:
    """RFC-8601-Parsing (#2252): ``(authserv-id, [Segment, ...])`` oder
    ``None`` bei Parse-Fehler (fail-closed beim Aufrufer)."""
    sections = _tokenize_auth_results(header_value)
    if sections is None or any(_has_duplicate_property(w) for w in sections[1:]):
        return None
    authserv_id = " ".join(sections[0]) or None
    segments = [seg for words in sections[1:] if (seg := _segment_from_words(words))]
    return authserv_id, segments


def parse_authentication_results(header_value: str) -> tuple[str | None, dict[str, str]]:
    """Duenner Wrapper: liefert (authserv-id, {method: result, ...}).

    Mehrere Segmente einer Methode mit GLEICHEM Ergebnis ⇒ dieses Ergebnis;
    widerspruechliche Ergebnisse ⇒ kein Eintrag (nie "das letzte gewinnt").
    Parse-Fehler ⇒ ``(None, {})``. Trifft keine Annahme-Entscheidung.
    """
    parsed = parse_authentication_results_segments(header_value)
    if parsed is None:
        return None, {}
    authserv_id, segments = parsed
    by_method: dict[str, set[str]] = {}
    for seg in segments:
        by_method.setdefault(seg.method, set()).add(seg.result)
    results = {m: next(iter(r)) for m, r in by_method.items() if len(r) == 1}
    return authserv_id, results


def _norm_domain(domain: str) -> str:
    """Kleinschreibung, abschliessender Punkt entfernt."""
    domain = domain.strip().lower()
    return domain[:-1] if domain.endswith(".") else domain


def _domain_aligned(domain: str, from_domain: str) -> bool:
    """``domain`` ist ``from_domain`` oder eine Subdomain davon (nie umgekehrt)."""
    domain = _norm_domain(domain)
    return domain == from_domain or domain.endswith("." + from_domain)


def _alignment_accepts(segments: list[AuthResultSegment], from_domain: str) -> bool:
    """Annahmeregel V3 (Spec 5a): (a) genau ein dmarc-Segment, pass,
    ``header.from == from_domain``; (b) genau ein spf-Segment mit
    ``smtp.mailfrom``, pass, ausgerichtet; (c) irgendein ausgerichtetes dkim=pass."""
    dmarcs = [s for s in segments if s.method == "dmarc"]
    if (len(dmarcs) == 1 and dmarcs[0].result == "pass"
            and "header.from" in dmarcs[0].props
            and _norm_domain(dmarcs[0].props["header.from"]) == from_domain):
        return True
    mailfroms = [s for s in segments if s.method == "spf" and "smtp.mailfrom" in s.props]
    if (len(mailfroms) == 1 and mailfroms[0].result == "pass"
            and _domain_aligned(mailfroms[0].props["smtp.mailfrom"].rpartition("@")[2], from_domain)):
        return True
    return any(
        s.method == "dkim" and s.result == "pass" and "header.d" in s.props
        and _domain_aligned(s.props["header.d"], from_domain)
        for s in segments
    )
