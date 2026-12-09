"""Catalogue des règles : case, nature, gravité, référence précise, explication et amendement.

Gravités (du plus grave au moins grave) :
- bloquant      : empêche l'APPROBATION par l'agent AIM tant qu'il n'est pas corrigé
                  (le plan est quand même soumis à l'agent AIM) ;
- erreur        : non-conformité ; l'agent AIM peut la corriger ou la conserver avec un motif ;
- avertissement : incohérence probable, à examiner ;
- a_verifier    : les documents disponibles ne permettent pas de conclure : vérification humaine.

Natures (à ne pas confondre) :
- omission      : case obligatoire non renseignée ;
- syntaxe       : forme de la donnée (longueur, chiffres, séparateurs) ;
- reglementaire : valeur non autorisée par l'Appendice 2 (code réservé, inconnu de la liste officielle) ;
- referentiel   : donnée absente des Doc 8643, 7910, 8585 ou des fichiers de l'exploitation ;
- coherence     : désaccord entre plusieurs cases ;
- temporel      : contraintes de date et d'heure (DOF/, EOBT, réception).

Aucune règle n'est inventée : la colonne `source` donne le document, l'appendice, la case et la
page. Les règles propres à l'exploitation sont signalées comme telles.
"""
from dataclasses import dataclass

SEVERITY_ORDER = {"bloquant": 0, "erreur": 1, "avertissement": 2, "a_verifier": 3}
NATURES = ["omission", "syntaxe", "reglementaire", "referentiel", "coherence", "temporel"]


@dataclass(frozen=True)
class RuleInfo:
    case: str
    nature: str
    severity: str
    title: str
    source: str
    explanation: str
    amendment_kind: str
    amendment: str


A2 = "Doc 4444 (PANS-ATM), Appendice 2, §2.2"
EXPL = "Exigence de l'exploitation (cahier des charges AIM du 07/12/2026)"

CATALOG: dict[str, RuleInfo] = {
    # ------------------------------------------------------------------ omissions (bloquantes)
    "CASE_OBLIGATOIRE_VIDE": RuleInfo(
        "7–16", "omission", "bloquant", "Case obligatoire non renseignée",
        f"{A2} : « Remplir les cases 7 à 18 » (p. APP 2-3) ; {EXPL}, §4.1",
        "Les cases 7, 8, 9, 10a, 10b, 13, 15 et 16 doivent être renseignées. La case 18 vaut 0 si aucun "
        "renseignement n'est donné ; ses indicateurs conditionnels sont contrôlés par les autres règles.",
        "agent", "Saisir la valeur manquante"),

    # ------------------------------------------------------------------ syntaxe
    "FORMAT_CASE7": RuleInfo(
        "7", "syntaxe", "erreur", "Format de l'identification",
        f"{A2}, Case 7 (maximum 7 caractères), p. APP 2-3",
        "L'identification de l'aéronef compte au plus 7 caractères alphanumériques, sans tiret ni espace.",
        "correction / agent", "Majuscules et suppression des caractères interdits ; sinon saisie"),
    "FORMAT_CASE8": RuleInfo(
        "8", "syntaxe", "erreur", "Règles et type de vol",
        f"{A2}, Case 8, p. APP 2-4",
        "Règles de vol : I, V, Y ou Z. Type de vol : S, N, G, M ou X.",
        "agent", "Choisir une valeur autorisée"),
    "FORMAT_CASE9": RuleInfo(
        "9", "syntaxe", "erreur", "Format du type, du sillage, du nombre",
        f"{A2}, Case 9, p. APP 2-5",
        "Le type d'aéronef compte 2 à 4 caractères (ou ZZZZ) ; la catégorie de sillage est L, M, H ou J.",
        "candidats / agent", "Catégories admises pour le type (Doc 8643)"),
    "FORMAT_CASE13": RuleInfo(
        "13", "syntaxe", "erreur", "Format départ et heure",
        f"{A2}, Case 13 (8 caractères), p. APP 2-8 et 2-9 ; §2.1 : heures UTC sur 4 chiffres, p. APP 2-3",
        "Indicateur d'emplacement de 4 lettres (ou ZZZZ, AFIL) suivi, sans espace, de l'EOBT en 4 chiffres UTC.",
        "correction / agent", "Heure HHMM nettoyée ; sinon saisie"),
    "FORMAT_CASE15": RuleInfo(
        "15", "syntaxe", "erreur", "Format vitesse, niveau, route",
        f"{A2}, Case 15, p. APP 2-9 et 2-10",
        "Vitesse K + 4 chiffres, N + 4 chiffres ou M + 3 chiffres ; niveau F + 3, S + 4, A + 3, M + 4 chiffres ou VFR.",
        "agent", "Saisir la vitesse, le niveau ou la route"),
    "FORMAT_CASE16": RuleInfo(
        "16", "syntaxe", "erreur", "Format destination, durée, dégagements",
        f"{A2}, Case 16, p. APP 2-12 et 2-13",
        "Destination de 4 lettres suivie, sans espace, de la durée totale HHMM, puis au plus deux aérodromes "
        "de dégagement séparés par un espace.",
        "correction / agent", "« FCOD 0040 FCBB » → « FCOD0040 FCBB »"),
    "FORMAT_DOF": RuleInfo(
        "18", "syntaxe", "erreur", "Format de DOF/",
        f"{A2}, Case 18, DOF/, p. APP 2-15",
        "DOF/ : 6 chiffres indiquant la date de départ du vol, sous la forme YYMMDD.",
        "agent", "Choisir la date dans le calendrier"),
    "FORMAT_EET": RuleInfo(
        "18", "syntaxe", "erreur", "Format de EET/",
        f"{A2}, Case 18, EET/, p. APP 2-15 ; §2.1 : durées sur 4 chiffres, p. APP 2-3",
        "EET/ : point significatif ou limite de FIR suivi, sans espace, de la durée cumulative en 4 chiffres "
        "(heures et minutes). Ex. EET/FZZA0035 FCCC0110.",
        "agent", "Corriger l'élément mal formé"),
    "FORMAT_DLE": RuleInfo(
        "18", "syntaxe", "erreur", "Format de DLE/",
        f"{A2}, Case 18, DLE/, p. APP 2-16",
        "DLE/ : point significatif suivi de 4 chiffres (hhmm) de durée du retard. Ex. DLE/MDG0030.",
        "agent", "Corriger l'élément mal formé"),
    "FORMAT_CODE": RuleInfo(
        "18", "syntaxe", "erreur", "Format de CODE/",
        f"{A2}, Case 18, CODE/, p. APP 2-16",
        "CODE/ : adresse de l'aéronef en six caractères hexadécimaux (0–9, A–F). Ex. F00001.",
        "agent", "Saisir l'adresse 24 bits"),
    "FORMAT_PER": RuleInfo(
        "18", "syntaxe", "erreur", "Format de PER/",
        f"{A2}, Case 18, PER/, p. APP 2-16",
        "PER/ : une lettre unique de catégorie de performances (Doc 8168, PANS-OPS, Volume I).",
        "agent", "Saisir une seule lettre"),

    # ------------------------------------------------------------------ valeurs réglementaires
    "CODES_10A_INVALIDES": RuleInfo(
        "10a", "reglementaire", "erreur", "Codes non autorisés en case 10a",
        f"{A2}, Case 10, équipement COM/NAV/approche, p. APP 2-6",
        "Case 10a : N seul, ou S et/ou les codes A, B, C, D, E1–E3, F, G, H, I, J1–J7, K, L, M1–M3, O, P1–P3, "
        "R, T, U, V, W, X, Y, Z. Les autres caractères sont réservés (P4–P9 : réservés aux RCP).",
        "agent", "Retirer ou corriger le code signalé"),
    "CODES_10B_INVALIDES": RuleInfo(
        "10b", "reglementaire", "erreur", "Codes non autorisés en case 10b",
        f"{A2}, Case 10, équipement de surveillance, p. APP 2-7 et 2-8",
        "Case 10b : N seul, ou jusqu'à 20 caractères parmi A, C, E, H, I, L, P, S, X, B1, B2, U1, U2, V1, V2, "
        "D1, G1. Les autres caractères sont réservés.",
        "agent", "Retirer ou corriger le code signalé"),
    "PBN_CODE_INVALIDE": RuleInfo(
        "18", "reglementaire", "erreur", "Code PBN/ non autorisé",
        f"{A2}, Case 18, PBN/, p. APP 2-13 et 2-14",
        "PBN/ : au plus 8 descripteurs (16 caractères) parmi A1, B1–B6, C1–C4, D1–D4, L1, O1–O4, S1, S2, T1, T2. "
        "Les autres combinaisons sont réservées (ex. L2, S3, D5).",
        "correction", "Retirer le ou les codes non autorisés"),
    "STS_VALEUR_INVALIDE": RuleInfo(
        "18", "reglementaire", "erreur", "Motif STS/ non autorisé",
        f"{A2}, Case 18, STS/, p. APP 2-13",
        "STS/ n'admet que ALTRV, ATFMX, FFR, FLTCK, HAZMAT, HEAD, HOSP, HUM, MARSA, MEDEVAC, NONRVSM, SAR, STATE. "
        "Les autres motifs de traitement spécial sont indiqués à la rubrique RMK/.",
        "correction", "Déplacer le motif vers RMK/"),
    "INDICATEUR_HORS_APPENDICE": RuleInfo(
        "18", "reglementaire", "a_verifier", "Indicateur absent de l'Appendice 2",
        f"{A2}, Case 18, Note 1, p. APP 2-13",
        "L'emploi d'indicateurs ne figurant pas dans la liste de l'Appendice 2 peut entraîner le rejet, le "
        "traitement incorrect ou la perte de données. Il peut être prescrit localement : à vérifier.",
        "agent", "Confirmer l'usage local ou déplacer vers RMK/"),

    # ------------------------------------------------------------------ référentiels
    "EXPLOITANT_INCONNU": RuleInfo(
        "7", "referentiel", "erreur", "Exploitant absent du Doc 8585",
        "Doc 8585 (indicatifs d'exploitants), extrait de l'exploitation",
        "Les trois premières lettres d'un indicatif d'exploitant doivent figurer dans le Doc 8585.",
        "candidats", "Exploitants proches ; l'agent AIM peut confirmer l'indicatif"),
    "TYPE_INCONNU": RuleInfo(
        "9", "referentiel", "erreur", "Type absent du Doc 8643",
        f"Doc 8643 ; {A2}, Case 9 (ZZZZ + TYP/), p. APP 2-5",
        "Le type d'aéronef doit figurer dans le Doc 8643 ; sinon inscrire ZZZZ et préciser le type après TYP/.",
        "candidats", "Types proches, ou ZZZZ + TYP/"),
    "SILLAGE_INCOHERENT": RuleInfo(
        "9", "referentiel", "erreur", "Sillage incohérent avec le type",
        "Doc 8643 (catégorie de turbulence de sillage)",
        "La catégorie de turbulence de sillage doit être celle indiquée pour ce type dans le Doc 8643.",
        "correction / candidats", "Catégorie du Doc 8643 (BE20 : L ou M)"),
    "AERODROME_INCONNU": RuleInfo(
        "13/16", "referentiel", "erreur", "Aérodrome absent du Doc 7910",
        f"Doc 7910 ; {A2}, Cases 13 et 16, p. APP 2-8 et 2-12",
        "L'aérodrome doit figurer dans le Doc 7910 ; sinon inscrire ZZZZ et le préciser en case 18 "
        "(DEP/, DEST/ ou ALTN/ selon le rôle de l'aérodrome).",
        "candidats", "Aérodromes proches, ou ZZZZ + DEP/, DEST/ ou ALTN/"),
    "AERODROME_FERME": RuleInfo(
        "13/16", "referentiel", "erreur", "Aérodrome fermé ou impraticable",
        f"{EXPL} : fichier aerodromes_statut.csv",
        "Cet aérodrome est déclaré fermé ou impraticable par l'exploitation.",
        "agent", "Aucun : motif affiché, décision de l'agent AIM"),
    "RALT_TALT_A_VERIFIER": RuleInfo(
        "18", "referentiel", "a_verifier", "RALT/ ou TALT/ hors Doc 7910",
        f"{A2}, Case 18, RALT/ et TALT/, p. APP 2-16",
        "RALT/ (dégagement en route) et TALT/ (dégagement au décollage) contiennent un indicateur du Doc 7910 "
        "ou le NOM de l'aérodrome s'il n'a pas d'indicateur. ZZZZ n'y est pas prévu. Un indicateur absent du "
        "référentiel local n'est pas forcément faux : à vérifier.",
        "agent", "Confirmer l'aérodrome ou écrire son nom"),
    "EET_FIR_HORS_LISTE": RuleInfo(
        "18", "referentiel", "a_verifier", "FIR de EET/ hors liste locale",
        f"{A2}, Case 18, EET/, p. APP 2-15 ; {EXPL}, §3.7",
        "La liste des FIR de l'exploitation n'est pas exhaustive : un indicateur absent n'est pas rejeté, "
        "il est à vérifier dans le Doc 7910 ou l'AIP.",
        "agent", "Confirmer la FIR ou le point significatif"),

    # ------------------------------------------------------------------ cohérence
    "STS_HEAD_MANQUANT": RuleInfo(
        "18", "coherence", "bloquant", "Vol présidentiel sans STS/HEAD",
        f"{A2}, Case 18, STS/HEAD, p. APP 2-13 ; {EXPL}, §4.4",
        "Un vol avec statut « Chef d'État » porte STS/HEAD en case 18. Le statut est établi par la case "
        "« Chef d'État à bord » ou par l'indicatif présidentiel (préfixe pays + n° 1), jamais supposé.",
        "correction", "Ajouter STS/HEAD en case 18"),
    "ZZZZ_TYP_MANQUANT": RuleInfo(
        "9/18", "coherence", "erreur", "Type ZZZZ sans TYP/",
        f"{A2}, Case 9 et Case 18 TYP/, p. APP 2-5 et 2-15",
        "Si ZZZZ figure en case 9, préciser le type d'aéronef après TYP/ en case 18.",
        "agent", "Saisir le type après TYP/"),
    "ZZZZ_DEP_MANQUANT": RuleInfo(
        "13/18", "coherence", "bloquant", "Départ ZZZZ sans DEP/",
        f"{A2}, Case 13 et Case 18 DEP/, p. APP 2-8 et 2-15",
        "Si ZZZZ figure en case 13, préciser le nom et l'emplacement de l'aérodrome de départ après DEP/.",
        "agent", "Saisir l'aérodrome après DEP/"),
    "AFIL_DEP_MANQUANT": RuleInfo(
        "13/18", "coherence", "erreur", "AFIL sans DEP/",
        f"{A2}, Case 13 et Case 18 DEP/, p. APP 2-9 et 2-15",
        "Si AFIL figure en case 13, préciser après DEP/ l'indicateur de l'organisme ATS auprès duquel les "
        "données complémentaires peuvent être obtenues.",
        "agent", "Saisir l'organisme ATS après DEP/"),
    "ZZZZ_DEST_MANQUANT": RuleInfo(
        "16/18", "coherence", "bloquant", "Destination ZZZZ sans DEST/",
        f"{A2}, Case 16 et Case 18 DEST/, p. APP 2-12 et 2-15",
        "Si ZZZZ figure comme aérodrome de DESTINATION en case 16, préciser son nom et son emplacement après DEST/.",
        "agent", "Saisir l'aérodrome après DEST/"),
    "ZZZZ_ALTN_MANQUANT": RuleInfo(
        "16/18", "coherence", "bloquant", "Dégagement ZZZZ sans ALTN/",
        f"{A2}, Case 16 (dégagements) et Case 18 ALTN/, p. APP 2-13 et 2-16",
        "Si ZZZZ figure comme aérodrome de DÉGAGEMENT À DESTINATION en case 16, préciser son nom après ALTN/. "
        "Cette règle ne s'applique pas à RALT/ ni à TALT/.",
        "agent", "Saisir l'aérodrome après ALTN/"),
    "PBN_MANQUANT": RuleInfo(
        "10a/18", "coherence", "bloquant", "Lettre R sans PBN/",
        f"{A2}, Case 10, Note 4, p. APP 2-7",
        "Si la lettre R figure en case 10a, préciser les niveaux PBN après PBN/ en case 18.",
        "agent", "Saisir PBN/, ou retirer R de la case 10a"),
    "EQUIP_Z_SANS_PRECISION": RuleInfo(
        "10a/18", "coherence", "bloquant", "Lettre Z sans COM/, NAV/ ou DAT/",
        f"{A2}, Case 10, Note 5, p. APP 2-7",
        "Si la lettre Z figure en case 10a, préciser l'autre équipement après COM/, NAV/ et/ou DAT/ en case 18.",
        "agent", "Préciser l'équipement en case 18"),
    "TRANSITION_MANQUANTE": RuleInfo(
        "8/15", "coherence", "erreur", "Règles Y ou Z sans transition",
        f"{A2}, Case 8 et Case 15, p. APP 2-4 et 2-10",
        "Règles Y : la route indique le passage en VFR. Règles Z : la route indique le passage en IFR.",
        "agent", "Ajouter la transition, ou changer de règles"),
    "TRANSITION_INCOHERENTE": RuleInfo(
        "8/15", "coherence", "erreur", "Règles I ou V avec une transition",
        f"{A2}, Case 8 et Case 15, p. APP 2-4 et 2-10",
        "Un vol entièrement IFR (I) ou VFR (V) ne contient pas de changement de règles de vol dans la route.",
        "agent", "Passer en Y (si I) ou en Z (si V)"),
    "EET_NON_CUMULATIF": RuleInfo(
        "18", "coherence", "avertissement", "Durées EET/ non cumulatives",
        f"{A2}, Case 18, EET/ (durées cumulatives), p. APP 2-15",
        "Les durées de EET/ sont cumulatives depuis le départ : elles doivent croître d'un point à l'autre et "
        "ne pas dépasser la durée totale estimée de la case 16.",
        "agent", "Vérifier les durées"),
    "DEGAGEMENT_EGAL_DEST": RuleInfo(
        "16", "coherence", "avertissement", "Dégagement identique à la destination",
        "À confirmer par l'exploitation",
        "L'aérodrome de dégagement est normalement différent de la destination.",
        "agent", "Retirer ce dégagement"),
    "AUTONOMIE_INSUFFISANTE": RuleInfo(
        "16/19", "coherence", "avertissement", "Autonomie inférieure à la durée",
        "À confirmer par l'exploitation",
        "L'autonomie (E/) devrait dépasser la durée totale estimée.",
        "agent", "Vérifier E/ et la durée totale"),

    # ------------------------------------------------------------------ temporel
    "DOF_DELAI_DEPASSE": RuleInfo(
        "13/18", "temporel", "bloquant", "Vol à plus de 5 jours du dépôt",
        f"{EXPL}, §3.5 et §4.5",
        "La date et l'heure du vol (DOF/ + EOBT, en UTC) ne doivent pas dépasser 5 jours (120 heures) après la "
        "date et l'heure de DÉPÔT du FPL. 120 heures exactement est accepté.",
        "agent", "Corriger DOF/ ou déposer le plan plus tard"),
    "DOF_DELAI_INSUFFISANT": RuleInfo(
        "13/18", "temporel", "bloquant", "Vol à moins de 30 min de la réception",
        f"{EXPL}, §3.5 et §4.5",
        "La date et l'heure du vol (DOF/ + EOBT, en UTC) doivent être au moins 30 minutes après la date et "
        "l'heure de RÉCEPTION du FPL. 30 minutes exactement est accepté ; un vol dans le passé est refusé.",
        "agent", "Corriger l'EOBT ou DOF/"),
    "JOUR_MEME_INCOHERENT": RuleInfo(
        "18", "temporel", "bloquant", "« Vol le jour même » incohérent avec DOF/",
        f"{EXPL}, §3.6",
        "La case « Vol le jour même » est cochée, mais DOF/ indique une autre date que la date UTC de réception.",
        "correction", "Aligner DOF/ sur la date de réception, ou décocher"),
    "JOUR_MEME_NON_SIGNALE": RuleInfo(
        "18", "temporel", "avertissement", "Vol le jour même non signalé",
        f"{EXPL}, §3.6",
        "La date du vol est la date UTC de réception, mais la case « Vol le jour même » n'est pas cochée.",
        "correction", "Cocher « Vol le jour même »"),
    "DOF_ABSENT_DEDUIT": RuleInfo(
        "18", "temporel", "a_verifier", "DOF/ absent : date du vol déduite",
        f"{A2}, Case 18, DOF/, p. APP 2-15 ; convention du système",
        "DOF/ est absent : le système retient la première occurrence de l'EOBT qui suit la réception (le jour "
        "même, sinon le lendemain). Les documents indexés ne fixent pas cette convention : vérification humaine.",
        "agent", "Ajouter DOF/ pour lever l'ambiguïté"),
}
