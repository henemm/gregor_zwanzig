# Mini-Spec: fix-2916-btn-disabled-test

Issue #2916 (Nebenbefund aus #1831 AC-6, Refs #2371). Reine Test-Anpassung, kein Produktionscode.

## Was ändert sich
- Der Oberflächentest `frontend/e2e/btn-feature-parity.spec.ts` (Fall „AC-7 + AC-8“) prüft den
  gesperrten Knopf `btn-showcase-state-disabled` (Seite `/_design`) nicht mehr auf Abblendung
  (`opacity < 1`), sondern auf die seit #2371 geltende Zusicherung:
  - natives `disabled` (Knopf ist gesperrt),
  - keine Abblendung mehr (`opacity` = 1),
  - Schriftfarbe = aufgelöster Wert von `--g-ink-3`,
  - Kontrast Schrift zu tatsächlichem Hintergrund (erster nicht-transparenter Vorfahr) ≥ 4,5:1.
- Testtitel wird entsprechend umbenannt.
- Nach 3 grünen Läufen gegen Staging kommen `btn-feature-parity.spec.ts` und `theme-bridge.spec.ts`
  in die CI-Positivliste `.github/ci_e2e_specs.txt` (wie in #1831 AC-6 vorgesehen).

## Was darf sich nicht ändern
- Kein Produktionscode, keine CSS-Änderung: das Aussehen gesperrter Knöpfe bleibt wie seit #2371.
- Übrige Fälle beider Specs bleiben unverändert.
- Positivliste wächst nur (Ratsche), kein Eintrag wird entfernt.

## Acceptance Criteria
- **AC-1:** Given die Design-Seite mit dem gesperrten Knopf, When der Test „AC-7 + AC-8“ gegen Staging läuft, Then ist er grün, weil der Knopf gesperrt, nicht abgeblendet, in `--g-ink-3` und mit Kontrast ≥ 4,5:1 dargestellt ist.
- **AC-2:** Given die Mutation, dass gesperrte Knöpfe wieder `opacity: 0.5` bekommen (oder die Schriftfarbe von `--g-ink-3` abweicht), When der Test läuft, Then wird er rot (Mutations-Gegenprobe).
- **AC-3:** Given beide Specs `btn-feature-parity` und `theme-bridge`, When sie dreimal hintereinander gegen Staging laufen, Then sind alle Fälle grün und beide Dateien stehen danach in `.github/ci_e2e_specs.txt`.

## Manuelle Test-Schritte
1. Beide Specs 3× gegen Staging ausführen → alle grün.
2. Mutation im CSS (Sicherungskopie, String-Ersetzung) lokal → Fall rot; zurücksetzen.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] `frontend/e2e/btn-feature-parity.spec.ts` Fall „AC-7 + AC-8“ umgestellt
