# Adversary Dialog — fix-2901-hell-warn-kontrast
Spec: docs/specs/fast/fix-2901-hell-warn-kontrast.md
Datum: 2026-12-18 22:42

## Checkliste
- [ ] **AC-1:** Given der Hellmodus, When eine Pill mit `tone="warn"` auf `--g-paper` oder `--g-card` dargestellt wird, Then hat ihre Schrift mindestens 4,5:1 Kontrast und der Kontrasttest führt keinen Bekannt-Eintrag mehr.
- [ ] **AC-2:** Given Hell- oder Dunkelmodus, When ein Toast mit `kind="warn"` (und jeder andere kind) angezeigt wird, Then hat die Schrift auf der Toast-Fläche mindestens 4,5:1 Kontrast.
- [ ] **AC-3:** Given Hell- oder Dunkelmodus, When der AvatarStack Nutzer ohne eigene Farbe zeigt, Then haben die Initialen auf jeder Standard-Pastellfläche mindestens 4,5:1 Kontrast.
- [ ] **AC-4:** Given der Dunkelmodus, When Pill warn, Toast und AvatarStack dargestellt werden, Then bleiben alle bisherigen Dunkel-Kontrasttests grün (keine Verschlechterung im Dunklen).

## Dialog

### Runde 1
**Adversary:**
**Implementierer:**

### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
