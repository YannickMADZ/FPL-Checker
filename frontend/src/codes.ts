// Listes fermées de l'Appendice 2 du Doc 4444 (libellés de l'édition française en vigueur).
// Les cases à cocher ne sont qu'une aide à la saisie : la valeur texte reste la référence
// et tout code saisi hors liste est conservé tel quel pour être contrôlé.

export type Code = [code: string, label: string];

export const CODES_10A: Code[] = [
  ["N", "Aucun équipement COM/NAV/d'approche pour la route, ou équipement hors de fonctionnement"],
  ["S", "Équipement type COM/NAV/d'approche pour la route, à bord et en état de fonctionner"],
  ["A", "Système d'atterrissage GBAS"], ["B", "LPV (APV avec SBAS)"], ["C", "LORAN C"], ["D", "DME"],
  ["E1", "FMC WPR ACARS"], ["E2", "D-FIS ACARS"], ["E3", "PDC ACARS"], ["F", "ADF"], ["G", "GNSS"],
  ["H", "HF RTF"], ["I", "Navigation par inertie"], ["J1", "CPDLC ATN VDL mode 2"],
  ["J2", "CPDLC FANS 1/A HFDL"], ["J3", "CPDLC FANS 1/A VDL mode A"], ["J4", "CPDLC FANS 1/A VDL mode 2"],
  ["J5", "CPDLC FANS 1/A SATCOM (INMARSAT)"], ["J6", "CPDLC FANS 1/A SATCOM (MTSAT)"],
  ["J7", "CPDLC FANS 1/A SATCOM (Iridium)"], ["K", "MLS"], ["L", "ILS"],
  ["M1", "ATC SATVOICE (INMARSAT)"], ["M2", "ATC SATVOICE (MTSAT)"], ["M3", "ATC SATVOICE (Iridium)"],
  ["O", "VOR"], ["P1", "CPDLC RCP 400"], ["P2", "CPDLC RCP 240"], ["P3", "SATVOICE RCP 400"],
  ["R", "Approuvé PBN (préciser PBN/ en case 18)"], ["T", "TACAN"], ["U", "UHF RTF"], ["V", "VHF RTF"],
  ["W", "Approuvé RVSM"], ["X", "Approuvé MNPS"], ["Y", "VHF avec espacement 8,33 kHz entre les canaux"],
  ["Z", "Autre équipement ou possibilités (préciser COM/, NAV/ ou DAT/ en case 18)"],
];

export const CODES_10B: Code[] = [
  ["N", "Aucun équipement de surveillance pour la route, ou équipement hors de fonctionnement"],
  ["A", "Transpondeur mode A (4 chiffres, 4 096 codes)"],
  ["C", "Transpondeur modes A et C"],
  ["E", "Mode S : identification, altitude-pression et squitters longs (ADS-B)"],
  ["H", "Mode S : identification, altitude-pression et surveillance enrichie"],
  ["I", "Mode S : identification, sans altitude-pression"],
  ["L", "Mode S : identification, altitude-pression, squitters longs (ADS-B) et surveillance enrichie"],
  ["P", "Mode S : altitude-pression, sans identification"],
  ["S", "Mode S : identification et altitude-pression"],
  ["X", "Mode S : sans identification ni altitude-pression"],
  ["B1", "ADS-B « out » 1 090 MHz"], ["B2", "ADS-B « out » et « in » 1 090 MHz"],
  ["U1", "ADS-B « out » UAT"], ["U2", "ADS-B « out » et « in » UAT"],
  ["V1", "ADS-B « out » VDL mode 4"], ["V2", "ADS-B « out » et « in » VDL mode 4"],
  ["D1", "ADS-C, possibilités FANS 1/A"], ["G1", "ADS-C, possibilités ATN"],
];

export const PBN: Code[] = [
  ["A1", "RNAV 10 (RNP 10)"], ["B1", "RNAV 5 tous capteurs"], ["B2", "RNAV 5 GNSS"], ["B3", "RNAV 5 DME/DME"],
  ["B4", "RNAV 5 VOR/DME"], ["B5", "RNAV 5 INS ou IRS"], ["B6", "RNAV 5 LORAN C"],
  ["C1", "RNAV 2 tous capteurs"], ["C2", "RNAV 2 GNSS"], ["C3", "RNAV 2 DME/DME"], ["C4", "RNAV 2 DME/DME/IRU"],
  ["D1", "RNAV 1 tous capteurs"], ["D2", "RNAV 1 GNSS"], ["D3", "RNAV 1 DME/DME"], ["D4", "RNAV 1 DME/DME/IRU"],
  ["L1", "RNP 4"], ["O1", "RNP 1 de base tous capteurs"], ["O2", "RNP 1 de base GNSS"],
  ["O3", "RNP 1 de base DME/DME"], ["O4", "RNP 1 de base DME/DME/IRU"],
  ["S1", "RNP APCH"], ["S2", "RNP APCH avec BARO-VNAV"],
  ["T1", "RNP AR APCH avec RF"], ["T2", "RNP AR APCH sans RF"],
];

export const STS: Code[] = [
  ["ALTRV", "Réservation d'altitude"], ["ATFMX", "Exempté des mesures ATFM"], ["FFR", "Lutte incendie"],
  ["FLTCK", "Étalonnage d'aides de navigation"], ["HAZMAT", "Marchandises dangereuses"],
  ["HEAD", "Statut « Chef d'État »"], ["HOSP", "Vol sanitaire (autorités médicales)"],
  ["HUM", "Mission humanitaire"], ["MARSA", "Séparation assurée par un organisme militaire"],
  ["MEDEVAC", "Évacuation sanitaire (urgence vitale)"], ["NONRVSM", "Sans possibilité RVSM, en espace RVSM"],
  ["SAR", "Recherche et sauvetage"], ["STATE", "Militaire, douane ou police"],
];

export const RULES8: Code[] = [["I", "IFR"], ["V", "VFR"], ["Y", "IFR puis VFR"], ["Z", "VFR puis IFR"]];
export const TYPE8: Code[] = [["S", "Régulier"], ["N", "Non régulier"], ["G", "Aviation générale"],
  ["M", "Militaire"], ["X", "Autre"]];
export const WAKE: Code[] = [["L", "Léger"], ["M", "Moyen"], ["H", "Lourd"], ["J", "Super"]];
export const SPEED_UNITS: Code[] = [["N", "Nœuds"], ["K", "km/h"], ["M", "Mach"]];
export const LEVEL_UNITS: Code[] = [["VFR", "VFR"], ["F", "Niveau de vol"], ["S", "Niveau métrique"],
  ["A", "Altitude"], ["M", "Altitude métrique"]];
export const PER = ["A", "B", "C", "D", "E", "H"];
export const RADIO19: Code[] = [["U", "UHF 243,0 MHz"], ["V", "VHF 121,5 MHz"], ["E", "ELT"]];
export const SURVIVAL19: Code[] = [["P", "Polaire"], ["D", "Désert"], ["M", "Maritime"], ["J", "Jungle"]];
export const JACKETS19: Code[] = [["L", "Lampes"], ["F", "Fluorescéine"], ["U", "UHF"], ["V", "VHF"]];

/** Découpe une valeur 10a/10b en codes (lettre + chiffre éventuel), sans rien corriger. */
export const tokens = (v: string) => v.match(/[A-Z]\d?/g) ?? [];
