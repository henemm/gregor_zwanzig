// Typen zum unveraenderten Baustein frisch.js (PWA-05); die Kopie selbst bleibt unangetastet.
export interface FrischDaten {
	stand: number;
}
export interface FrischOptionen<T extends FrischDaten> {
	holen: (stand: number) => Promise<T | null>;
	uebernehmen: (daten: T) => void;
	stoert?: () => boolean;
	stand?: number;
	takt?: number;
}
export function frischHalten<T extends FrischDaten>(
	optionen: FrischOptionen<T>
): { frisch: () => Promise<void>; geaendert: (stand: number) => Promise<void> };
