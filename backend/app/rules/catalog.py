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
NATURES = ["omission", "syntaxe", "reglementaire", "referentiel", "coherence", "local", "temporel"]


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
ASE = "Cahier des charges ASECNA/SOFIA du 09/12/2026"
MANEX = "MANEX AL"
CAT = "Catalogue amendé V1.3 du 09/12/2026"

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
        f"{A2}, Case 15, p. APP 2-9 à 2-11",
        "Vitesse K + 4 chiffres, N + 4 chiffres ou M + 3 chiffres ; niveau F + 3, S + 4, A + 3, M + 4 chiffres ou VFR. "
        "La route est contrôlée séparément (anomalie distincte) : éléments séparés par une espace (DCT, route ATS, point "
        "significatif, point/vitesse-niveau, VFR, IFR, T). Contrôle de forme seulement, jamais de l'autorisation.",
        "agent", "Saisir la vitesse, le niveau ou la route"),
    "FORMAT_CASE16": RuleInfo(
        "16", "syntaxe", "erreur", "Format destination, durée, dégagements",
        f"{A2}, Case 16, p. APP 2-12 et 2-13",
        "Destination (4 lettres ou ZZZZ) suivie, sans espace, de la durée totale HHMM (minutes 00 à 59), puis au plus "
        "deux aérodromes de dégagement (4 lettres ou ZZZZ). Format seul : aucun contrôle métier des dégagements en V1.",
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

    "FORMAT_CASE10A": RuleInfo(
        "10a", "syntaxe", "erreur", "Format de la case 10a",
        f"{A2}, Case 10, p. APP 2-6 à 2-8 ; {CAT}",
        "Champ 10a distinct du 10b : lettres A–Z et chiffres uniquement, chaque code inscrit une seule fois. "
        "Les codes non autorisés, les combinaisons et la règle « N seul » relèvent de CODES_10A_INVALIDES.",
        "agent", "Proposition : retirer les caractères ou répétitions signalés"),
    "FORMAT_CASE10B": RuleInfo(
        "10b", "syntaxe", "erreur", "Format de la case 10b",
        f"{A2}, Case 10, p. APP 2-6 à 2-8 ; {CAT}",
        "Champ 10b distinct du 10a : lettres A–Z et chiffres uniquement, au plus 20 caractères, chaque code inscrit "
        "une seule fois. Les codes non autorisés et la règle « N seul » relèvent de CODES_10B_INVALIDES.",
        "agent", "Proposition : retirer les caractères ou répétitions signalés"),
    "FORMAT_E": RuleInfo(
        "19", "syntaxe", "erreur", "Format et cohérence de l'autonomie E/",
        f"{A2}, Case 19, E/ ; {CAT}",
        "E/ : autonomie HHMM (minutes 00 à 59), strictement supérieure à la durée totale estimée de la case 16. "
        "Aucun autre seuil d'autonomie n'est appliqué. Pas de conclusion si l'une des deux durées est mal formée.",
        "agent", "Saisir l'autonomie HHMM"),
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
        "Les autres combinaisons sont réservées (ex. L2, S3, D5). Chaque code fautif est nommé ; un code répété "
        "est signalé.",
        "agent", "Proposition : retirer le ou les codes signalés"),
    "STS_VALEUR_INVALIDE": RuleInfo(
        "18", "reglementaire", "erreur", "Motif STS/ non autorisé",
        f"{A2}, Case 18, STS/, p. APP 2-13",
        "STS/ n'admet que ALTRV, ATFMX, FFR, FLTCK, HAZMAT, HEAD, HOSP, HUM, MARSA, MEDEVAC, NONRVSM, SAR, STATE. "
        "Les autres motifs de traitement spécial sont indiqués à la rubrique RMK/. Le système ne déplace "
        f"jamais un motif vers RMK/ : la décision revient à l'agent AIM ({ASE}, §4.4).",
        "agent", "Aucun déplacement automatique : l'agent AIM décide"),
    "INDICATEUR_HORS_APPENDICE": RuleInfo(
        "18", "reglementaire", "a_verifier", "Indicateur absent de l'Appendice 2",
        f"{A2}, Case 18, Note 1, p. APP 2-13",
        "L'emploi d'indicateurs ne figurant pas dans la liste de l'Appendice 2 peut entraîner le rejet, le "
        "traitement incorrect ou la perte de données. Il peut être prescrit localement : à vérifier.",
        "agent", "Confirmer l'usage local ou déplacer vers RMK/"),

    # ------------------------------------------------------------------ référentiels
    "EXPLOITANT_INCONNU": RuleInfo(
        "7", "referentiel", "a_verifier", "Exploitant absent de la liste locale (Doc 8585)",
        f"Doc 8585 (indicatifs d'exploitants), extrait de l'exploitation ; {ASE}, §4.2",
        "Les trois premières lettres d'un indicatif d'exploitant figurent normalement dans le Doc 8585. "
        "L'extrait local n'est pas exhaustif : une absence n'est pas un rejet, elle est à vérifier.",
        "candidats", "Exploitants proches ; l'agent AIM peut confirmer l'indicatif"),
    "TYPE_INCONNU": RuleInfo(
        "9/18", "referentiel", "a_verifier", "Type absent de la liste locale (Doc 8643)",
        f"Doc 8643 ; {A2}, Case 9 (ZZZZ + TYP/), p. APP 2-5 ; {ASE}, §4.2",
        "Le type d'aéronef figure dans le Doc 8643 ; à défaut d'indicatif, inscrire ZZZZ et préciser le type "
        "après TYP/. L'extrait local n'est pas exhaustif : une absence est à vérifier, pas rejetée.",
        "candidats", "Types proches, ou ZZZZ + TYP/"),
    "SILLAGE_INCOHERENT": RuleInfo(
        "9", "referentiel", "erreur", "Sillage incohérent avec le type",
        "Doc 8643 (catégorie de turbulence de sillage)",
        "La catégorie de turbulence de sillage doit être celle indiquée pour ce type dans le Doc 8643.",
        "correction / candidats", "Catégorie du Doc 8643 (BE20 : L ou M)"),
    "AERODROME_INCONNU": RuleInfo(
        "13/16", "referentiel", "a_verifier", "Aérodrome absent de la liste locale (Doc 7910)",
        f"Doc 7910 ; {A2}, Cases 13 et 16, p. APP 2-8 et 2-12 ; {ASE}, §4.2",
        "Un aérodrome sans indicateur s'inscrit ZZZZ et se précise en case 18 (DEP/ ou DEST/). La liste locale "
        "n'est pas limitée aux indicateurs français ni exhaustive : une absence est à vérifier, pas rejetée. "
        "Les dégagements ne font l'objet d'aucun contrôle de référentiel en V1.",
        "candidats", "Aérodromes proches, ou ZZZZ + DEP/ ou DEST/"),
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
        "18", "coherence", "bloquant", "Chef d'État à bord sans STS/HEAD",
        f"{A2}, Case 18, STS/HEAD, p. APP 2-13 ; procédure locale à confirmer",
        "Si le statut « Chef d'État » est explicitement établi par une source fiable (case « Chef d'État à bord »), "
        "STS/HEAD figure en case 18. Le statut n'est jamais déduit d'un indicatif non validé.",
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
    "RVSM_W_MANQUANT": RuleInfo(
        "10a/15", "local", "erreur", "Niveau RVSM sans la lettre W",
        f"{MANEX}, IV-3-1-2-2 ; {A2}, Case 10 (W = approuvé RVSM)",
        "Pour un niveau compris entre FL290 et FL410, dans les conditions d'applicabilité RVSM, W figure en case 10a. "
        "Sans W : anomalie signalée et niveau FL280 au plus proposé à l'examen de l'agent, jamais appliqué.",
        "agent", "Piste : FL280 au plus, ou W si l'aéronef est approuvé RVSM"),
    "FL420_HORS_RVSM": RuleInfo(
        "15", "local", "bloquant", "FL420 hors espace RVSM",
        f"{MANEX}, IV-3-1-2-2",
        "FL420 est interdit lorsque l'aéronef opère hors espace aérien RVSM. Le système ne connaît pas l'espace "
        "traversé : l'anomalie suspend l'approbation jusqu'à correction ou arbitrage documenté de l'agent AIM.",
        "agent", "Corriger le niveau, ou arbitrer si le vol reste en espace RVSM"),
    "FPL_DEPOT_FENETRE_MANEX": RuleInfo(
        "13/18", "local", "bloquant", "Réception hors fenêtre 30 min – 120 h",
        f"{MANEX}, IV-3-1-1",
        "Le FPL est reçu au moins 30 min et au plus 120 h avant l'EOBT ; bornes exactes acceptées ; comparaison UTC "
        "sur horodatages complets. Appliquée quand DOF/ est absent (vol le jour même ou date déduite) ; avec DOF/, "
        "DOF_DELAI_INSUFFISANT et DOF_DELAI_DEPASSE s'appliquent.",
        "agent", "Corriger l'EOBT ou renseigner DOF/"),
    "VFR_AU_DESSUS_FL145": RuleInfo(
        "8/15", "local", "erreur", "Vol VFR au-dessus du FL145",
        f"{MANEX}, IV-3-3-2",
        "Un vol VFR planifié au-dessus du FL145 est signalé (règles V, ou partie VFR initiale d'un vol Z).",
        "agent", "Vérifier le niveau ou les règles de vol"),
    "EET_NON_CUMULATIF": RuleInfo(
        "16/18", "coherence", "avertissement", "Durées EET/ non cumulatives",
        f"{A2}, Case 18, EET/ (durées cumulatives), p. APP 2-15",
        "Les durées de EET/ sont cumulatives depuis le départ : elles doivent croître d'un point à l'autre et "
        "ne pas dépasser la durée totale estimée de la case 16. Si la comparaison n'est pas fiable (élément mal "
        "formé, durée totale absente), aucune conclusion n'est tirée.",
        "agent", "Vérifier les durées"),

    # ------------------------------------------------------------------ temporel
    "DOF_DELAI_DEPASSE": RuleInfo(
        "13/18", "temporel", "bloquant", "Vol à plus de 120 h de la réception",
        f"{MANEX}, IV-3-1-1",
        "La date et l'heure du vol (DOF/ + EOBT, en UTC) ne doivent pas dépasser 120 heures après la date et "
        "l'heure de RÉCEPTION du FPL. 120 heures exactement est accepté. La date de dépôt n'intervient pas.",
        "agent", "Corriger DOF/ ou déposer le plan plus tard"),
    "DOF_DELAI_INSUFFISANT": RuleInfo(
        "13/18", "temporel", "bloquant", "Vol à moins de 30 min de la réception",
        f"{MANEX}, IV-3-1-1",
        "La date et l'heure du vol (DOF/ + EOBT, en UTC) doivent être au moins 30 minutes après la date et "
        "l'heure de RÉCEPTION du FPL. 30 minutes exactement est accepté ; un vol dans le passé est refusé.",
        "agent", "Corriger l'EOBT ou DOF/"),
    "JOUR_MEME_INCOHERENT": RuleInfo(
        "18", "temporel", "erreur", "« Vol le jour même » incohérent avec DOF/",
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
        "DOF/ est absent. Convention du système, exposée et non appliquée en silence : la date du vol est la "
        "première occurrence de l'EOBT qui suit la réception (le jour même, sinon le lendemain). Les documents "
        "indexés ne fixent pas cette convention : l'agent AIM confirme la date ou fait ajouter DOF/.",
        "agent", "Ajouter DOF/ pour lever l'ambiguïté"),
}
