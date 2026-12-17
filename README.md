# P4 — Silent Execution

Mini-projet de Sécurité Informatique, 3LI ESSTHS, 2026/2027 (responsable : Ala Eddine Kharrat).
Réalisé par : Rahma Jnayah

Calculatrice Python fonctionnelle qui, à la demande, rejoue un incident de rançongiciel **simulé**
sur des données **fictives et en mémoire**, et produit un journal horodaté qui permet de reconstituer
et de prouver chaque étape.

> **Avertissement : simulation pédagogique.** Le programme ne lit aucun vrai navigateur, n'ouvre,
> ne modifie et ne chiffre aucun vrai fichier, et n'utilise pas le réseau. Le profil navigateur
> vient d'un fichier JSON du projet ; les « fichiers » sont des entrées d'un dictionnaire Python ;
> « bloquer » un fichier signifie seulement changer sa valeur de `disponible` à `bloqué`.

## Sommaire

1. [Pipeline d'une simulation](#pipeline-dune-simulation)
2. [Installation](#installation) et [lancement](#lancement)
3. [Mes essais](#mes-essais)
4. [Scénario 3 : cas inédit](#scénario-3--cas-inédit)
5. [Tests](#tests)
6. [Le journal](#le-journal), [ATT&CK](#techniques-mitre-attck-simulées) et [intégrité](#intégrité-du-journal-chaîne-de-hachage)
7. [Décision importante](#décision-importante--compter-des-fichiers-pas-des-tentatives)
8. [Limites](#limites-de-la-simulation)
9. [Aide extérieure](#aide-extérieure)

## Pipeline d'une simulation

```mermaid
flowchart TD
    S["scenario.json<br/>profil fictif, fichiers, cibles"] --> C["charger_scenario()"]
    C --> I["INIT · Simulation.__init__<br/>Registre + Journal + snapshot initial<br/>EVT-001"]
    I --> V["VOL · lire_profil()<br/>une lecture par catégorie<br/>T1555.003 · T1539 · T1217"]
    V --> M["IMPACT · bloquer()<br/>registre.changer_etat(id, bloqué)<br/>T1486"]
    M --> Q{"l'état a-t-il<br/>vraiment changé ?"}
    Q -- oui --> M1["CHANGEMENT"]
    Q -- non --> M2["AUCUN CHANGEMENT<br/>déjà bloqué"]
    M1 --> R["RECUP · restaurer()<br/>bloqué → disponible"]
    M2 --> R
    R --> VE["verifier_restauration()<br/>état final = snapshot initial ?"]
    VE --> F["FIN · résumé<br/>tentatives, changements réels"]
    F --> A["Affichage : calculatrice ou --cli"]
    F --> X["Export CSV + JSON<br/>+ empreinte finale"]
    X --> VJ["--verifier · verifier_integrite()"]
    VJ --> OK["Journal INTÈGRE"]
    VJ --> KO["Journal MODIFIÉ<br/>+ événement fautif"]
```

Chaque flèche du pipeline produit au moins un événement dans le journal, chaîné au précédent
par SHA-256.

## Installation

- Python 3.9 ou plus récent, avec Tkinter (inclus dans Python sous Windows et macOS ;
  sous Linux : `sudo apt install python3-tk`).
- Aucune autre dépendance pour lancer le programme. Pour les tests : `pip install pytest`.

```bash
git clone <url-du-depot>
cd p4-silent-execution
```

## Lancement

Interface graphique (calculatrice + bouton de simulation) :

```bash
python main.py
```

La calculatrice fait `+ − × ÷` et les parenthèses. En bas, choisir un scénario puis cliquer sur
**Lancer la simulation** : une fenêtre affiche le profil traité, les compteurs et le journal, avec un
bouton pour exporter le journal.

Ligne de commande (même simulation, sans interface) :

```bash
python main.py --cli --scenario scenarios/scenario2.json
python main.py --cli --scenario scenarios/scenario2.json --export   # écrit le journal dans exports/
python main.py --verifier exports/exemple_journal_scenario2.csv      # vérifie l'intégrité d'un journal
```

Dans l'interface, le bouton **Vérifier un journal exporté** fait la même vérification.

## Mes essais

Essais réalisés sur ma machine : Windows, Python 3.13.7, le 17 décembre 2026.

### Tests automatiques

```
C:\...\p4-silent-execution> python -m pytest -v
...
================================================= 33 passed in 0.55s ==================================================
```

Après l'ajout du scénario 3, la suite compte 35 tests :

```
35 passed
```

### Scénario 2 : cookies absents et blocage répété

```
C:\...\p4-silent-execution> python main.py --cli --scenario scenarios\scenario2.json
[15:09:49.115] EVT-003 | VOL    | LECTURE   | cookies | -          -> -          | T1539 | #130f3a30 | ABSENTE (0 entrée)
[15:09:49.115] EVT-005 | IMPACT | BLOCAGE   | F01     | disponible -> bloqué     | T1486 | #711547b0 | CHANGEMENT | indisponibles : 1
[15:09:49.115] EVT-006 | IMPACT | BLOCAGE   | F01     | bloqué     -> bloqué     | T1486 | #bab5fb95 | AUCUN CHANGEMENT (déjà bloqué) | indisponibles : 1
[15:09:49.115] EVT-007 | IMPACT | BLOCAGE   | F02     | disponible -> bloqué     | T1486 | #6da23022 | CHANGEMENT | indisponibles : 2
[15:09:49.115] EVT-010 | RECUP  | VERIF     | -       | -          -> -          | -     | #c59858d6 | Restauration complète : OUI (état final = état initial)
```

**Résultat attendu :** cookies absente (0 entrée), 3 tentatives, 2 changements
réels, 2 fichiers indisponibles après le blocage, restauration complète.

**Lecture du résultat :**
- **EVT-003** : la catégorie `cookies` manque dans le profil. Le programme l'enregistre comme
  `ABSENTE (0 entrée)` au lieu de s'arrêter sur une erreur.
- **EVT-006** : deuxième tentative sur F01, qui est déjà bloqué. L'état passe de `bloqué` à `bloqué` :
  aucun changement, et le nombre de fichiers indisponibles reste à 1.
- **EVT-010** : l'état final est identique à la copie de l'état initial. La restauration est prouvée.

Conclusion : 3 tentatives ont produit 2 changements réels sur 2 fichiers distincts. Un rapport qui
annoncerait 3 fichiers indisponibles serait faux, et EVT-006 en est la preuve.

### Test de falsification du journal

J'ai exporté le journal du scénario 1, copié le CSV, modifié la ligne EVT-006 dans le Bloc-notes,
puis lancé la vérification :

```
C:\...\p4-silent-execution> copy exports\journal_scenario1_20261217_145156.csv exports\falsifie.csv
C:\...\p4-silent-execution> notepad exports\falsifie.csv
C:\...\p4-silent-execution> python main.py --verifier exports\falsifie.csv
Journal MODIFIÉ : le contenu de EVT-006 ne correspond plus à son empreinte.
```

**Modification faite :** sur la ligne EVT-006 (fichier F03), l'état après `bloqué` a été remplacé
par `disponible`, ce qui ferait croire que le blocage de F03 n'a jamais eu lieu.

**Pourquoi EVT-006 précisément :** la vérification recalcule l'empreinte SHA-256 de chaque
événement à partir de son contenu. Pour EVT-001 à EVT-005, le résultat est identique à l'empreinte
enregistrée. Pour EVT-006, le contenu a changé, donc l'empreinte recalculée ne correspond plus à
celle du fichier : la vérification s'arrête et désigne cet événement.

### Comparaison des scénarios

| Scénario | Tentatives | Changements réels | Indisponibles max | Restauration |
| --- | --- | --- | --- | --- |
| Scénario 1 | 3 | 3 | 3 | OUI |
| Scénario 2 | 3 | 2 | 2 | OUI |
| Scénario 3 | 5 (dont 1 erreur) | 2 | 2 | OUI |
| Cas F01 | 2 | 1 | 1 | OUI |

Le nombre de tentatives ne prédit pas le nombre de fichiers touchés : seul le nombre de fichiers
**distincts** réellement passés à « bloqué » compte.

## Scénario 3 : cas inédit

`scenarios/scenario3.json` combine trois difficultés : la catégorie `historique` est absente, F02
est visé trois fois, et F09 n'existe pas dans le registre.

**Résultat attendu :**

| Mesure | Attendu | Raison |
| --- | --- | --- |
| Entrées | identifiants 2, cookies 1, historique 0 (absente) | contenu du profil fictif |
| Tentatives | 5 | cibles F02, F02, F02, F09, F04 |
| Changements réels | 2 | F02 (1ʳᵉ fois) et F04 |
| Erreurs | 1 | F09 n'est pas dans le registre |
| Indisponibles max | 2 | F02 et F04 |
| Restauration | OUI | F02 et F04 remis à « disponible » |

**Résultat obtenu :**

```
EVT-004 | VOL    | LECTURE   | historique | -          -> -          | T1217 | ABSENTE (0 entrée)
EVT-005 | IMPACT | BLOCAGE   | F02        | disponible -> bloqué     | T1486 | CHANGEMENT | indisponibles : 1
EVT-006 | IMPACT | BLOCAGE   | F02        | bloqué     -> bloqué     | T1486 | AUCUN CHANGEMENT (déjà bloqué) | indisponibles : 1
EVT-007 | IMPACT | BLOCAGE   | F02        | bloqué     -> bloqué     | T1486 | AUCUN CHANGEMENT (déjà bloqué) | indisponibles : 1
EVT-008 | IMPACT | BLOCAGE   | F09        | -          -> -          | T1486 | ERREUR (fichier fictif inconnu)
EVT-009 | IMPACT | BLOCAGE   | F04        | disponible -> bloqué     | T1486 | CHANGEMENT | indisponibles : 2
EVT-012 | RECUP  | VERIF     | -          | -          -> -          | -     | Restauration complète : OUI (état final = état initial)

Tentatives de blocage : 5 | Changements d'état réels : 2
```

Le résultat correspond à la prédiction sur toutes les mesures. Le test
`test_scenario3_prediction` vérifie ces valeurs automatiquement.

## Tests

```bash
python -m pytest -v
```

| Test | Ce qu'il vérifie |
| --- | --- |
| `test_f01_deux_tentatives_un_seul_fichier_indisponible` | Cas F01 : 2 tentatives sur F01 → 1 seul changement, 1 fichier indisponible, puis 0 après restauration |
| `test_f01_le_journal_prouve_l_absence_de_second_changement` | La 2ᵉ tentative est journalisée `bloqué -> bloqué`, AUCUN CHANGEMENT |
| `test_categorie_absente_sans_erreur` | Catégorie `cookies` absente : 0 entrée, événement ABSENTE, aucun crash |
| `test_restauration_ramene_l_etat_initial` | Pour chaque scénario, état final = état initial et événement VERIF « OUI » |
| `test_audit_deux_tentatives_ne_font_pas_deux_fichiers` | Scénario 2 : 3 tentatives, 2 changements réels, 2 fichiers indisponibles |
| `test_cible_inconnue_est_journalisee_sans_crash` | Une cible absente du registre est signalée comme ERREUR |
| `test_calculatrice*` | Calculs corrects, division par zéro et expressions dangereuses refusées |
| `test_chaque_evenement_vol_et_impact_porte_sa_technique` | Chaque lecture et chaque blocage porte sa technique MITRE ATT&CK |
| `test_journal_exporte_intact_est_valide` | Un journal exporté (CSV ou JSON) non modifié est déclaré intègre |
| `test_modifier_une_ligne_est_detecte` | Modifier le résultat de EVT-006 est détecté à EVT-006 |
| `test_modifier_et_recalculer_le_hash_est_detecte_a_l_evenement_suivant` | Même en recalculant l'empreinte de EVT-006, la rupture est détectée à EVT-007 |
| `test_supprimer_une_ligne_est_detecte` | Supprimer un événement est détecté |
| `test_scenario3_prediction` | Scénario 3 : entrées, 5 tentatives, 2 changements, 1 erreur sur F09 |

## Organisation du code

| Fichier | Rôle |
| --- | --- |
| `main.py` | Interface Tkinter (calculatrice + déclencheur visible) et mode `--cli` |
| `calculatrice.py` | Moteur de calcul sans `eval()` (analyse de l'expression avec `ast`) |
| `simulation.py` | Phases de l'incident : VOL → IMPACT → RECUP, résumé et rapport |
| `registre.py` | États des fichiers fictifs en mémoire et compteurs |
| `journal.py` | Événements horodatés avec identifiant, export CSV et JSON |
| `scenarios/` | Scénarios fictifs au format JSON |
| `exports/` | Journaux exportés (`exemple_journal_scenario2.*` est fourni) |
| `tests/` | Tests automatiques (pytest) |

## Scénarios

| Fichier | Contenu | Résultat attendu |
| --- | --- | --- |
| `scenario1.json` | Profil complet (3 identifiants, 2 cookies, 4 pages d'historique), 5 fichiers, 3 blocages sur F01, F03, F05 | 3 tentatives, 3 changements, 3 indisponibles puis 0 |
| `scenario2.json` | Catégorie `cookies` absente, 3 fichiers, cibles F01, F01, F02 | cookies : 0 (absente) ; 3 tentatives, 2 changements, 2 indisponibles puis 0 |
| `scenario3.json` | `historique` absent, F02 visé 3 fois, F09 inexistant, F04 visé 1 fois | 5 tentatives, 2 changements, 1 erreur, 2 indisponibles puis 0 |
| `scenario_f01.json` | Cas de vérification du sujet : F01 seul, deux tentatives | 2 tentatives, 1 changement, 1 indisponible puis 0 |

Format d'un scénario :

```json
{
  "nom": "…",
  "profil": { "identifiants": [ … ], "cookies": [ … ], "historique": [ … ] },
  "fichiers": ["F01", "F02"],
  "cibles_blocage": ["F01", "F01"]
}
```

Une catégorie peut manquer dans `profil` : elle est alors signalée comme absente (0 entrée).

## Le journal

Chaque ligne est une preuve : elle a un identifiant unique et montre l'état avant et après.

| Champ | Signification |
| --- | --- |
| `evt_id` | Identifiant unique (EVT-001, EVT-002…) à citer comme preuve |
| `heure` | Horodatage à la milliseconde |
| `phase` | INIT, VOL, IMPACT, RECUP ou FIN |
| `action` | DEBUT, LECTURE, BLOCAGE, RESTAURER, VERIF, RESUME |
| `id_fictif` | Fichier fictif ou catégorie du profil concernée |
| `etat_avant` / `etat_apres` | État du fichier avant et après l'action |
| `resultat` | CHANGEMENT, AUCUN CHANGEMENT (déjà bloqué), ABSENTE…, et le nombre de fichiers indisponibles après l'événement |
| `technique` | Technique MITRE ATT&CK simulée par l'événement, ou `-` |
| `hash_precedent` | Empreinte SHA-256 de l'événement précédent (64 zéros pour EVT-001) |
| `hash` | Empreinte SHA-256 de cet événement (tous ses champs, y compris `hash_precedent`) |

Extrait (scénario 2, empreintes raccourcies à l'affichage) :

```
EVT-005 | IMPACT | BLOCAGE   | F01 | disponible -> bloqué     | T1486 | #d7f0f2b5 | CHANGEMENT | indisponibles : 1
EVT-006 | IMPACT | BLOCAGE   | F01 | bloqué     -> bloqué     | T1486 | #80720d91 | AUCUN CHANGEMENT (déjà bloqué) | indisponibles : 1
EVT-007 | IMPACT | BLOCAGE   | F02 | disponible -> bloqué     | T1486 | #34ee43f3 | CHANGEMENT | indisponibles : 2
EVT-010 | RECUP  | VERIF     | -   | -          -> -          | -     | #ac32a00a | Restauration complète : OUI (état final = état initial)
```

## Techniques MITRE ATT&CK simulées

[MITRE ATT&CK](https://attack.mitre.org) est le référentiel utilisé par les équipes de sécurité (SOC, CERT)
pour nommer les techniques d'attaque. Chaque événement de la simulation indique la technique qu'il
**représente** ; aucune n'est réellement exécutée.

| Phase | Événement | Technique |
| --- | --- | --- |
| VOL | Lecture des identifiants fictifs | T1555.003 — Credentials from Web Browsers |
| VOL | Lecture des cookies fictifs | T1539 — Steal Web Session Cookie |
| VOL | Lecture de l'historique fictif | T1217 — Browser Information Discovery |
| IMPACT | Blocage d'un fichier fictif | T1486 — Data Encrypted for Impact |

Le rapport affiche, pour chaque technique, les événements concernés (ex. `T1486 : EVT-005, EVT-006, EVT-007`).

## Intégrité du journal (chaîne de hachage)

Le sujet n'évalue que les preuves vérifiables : le journal doit donc lui-même être digne de confiance.
Chaque événement contient l'empreinte SHA-256 du précédent, puis sa propre empreinte calculée sur
tout son contenu. `verifier_integrite()` recalcule la chaîne :

- une ligne **modifiée** : son empreinte ne correspond plus (« le contenu de EVT-006 ne correspond plus ») ;
- une ligne modifiée **et son empreinte recalculée** : la chaîne casse à l'événement suivant ;
- une ligne **supprimée, ajoutée ou déplacée** : la numérotation ou la chaîne ne correspond plus.

Démonstration : copier `exports/exemple_journal_scenario2.csv`, remplacer
« AUCUN CHANGEMENT (déjà bloqué) » par « CHANGEMENT » dans la copie, puis
`python main.py --verifier <copie>` → `Journal MODIFIÉ : le contenu de EVT-006 ne correspond plus à son empreinte.`

## Décision importante : compter des fichiers, pas des tentatives

Le nombre de fichiers indisponibles est **recalculé à partir des états du registre**
(`Registre.compteurs()`), jamais incrémenté à chaque tentative. Comme un fichier est une clé
unique du dictionnaire, bloquer F01 deux fois ne crée pas un deuxième fichier indisponible.

Application au résultat à auditer (« deux tentatives de blocage ont rendu deux fichiers
indisponibles ») : dans `scenario_f01.json`, les deux tentatives portent sur le même identifiant F01.
EVT-005 montre `disponible -> bloqué` (changement réel) et EVT-006 montre `bloqué -> bloqué`
(aucun changement). Un seul fichier a donc changé d'état : le rapport est faux.

La restauration est prouvée en comparant l'état final à une copie de l'état initial prise au
chargement du scénario (événement VERIF).

## Limites de la simulation

- **Pas de vrai chiffrement.** « Bloqué » est une valeur dans un dictionnaire. Un vrai rançongiciel
  chiffre le contenu des fichiers, et la restauration dépend alors d'une clé ou d'une sauvegarde.
- **Restauration toujours possible.** Ici, on revient toujours à l'état initial. En réalité, les
  attaquants cherchent à détruire les sauvegardes ; sans sauvegarde hors ligne, la récupération
  peut échouer.
- **Pas de propagation ni d'exfiltration.** Le programme reste sur une seule « machine » et
  n'envoie rien. Les rançongiciels modernes volent d'abord les données (double extorsion), puis se
  propagent dans le réseau.
- **Pas de furtivité.** Le déclenchement est volontaire et visible ; un vrai logiciel malveillant
  se cache et peut attendre des jours avant d'agir.
- **Journal tenu par le programme observé.** Dans un vrai incident, l'attaquant peut effacer les
  journaux de la machine. La chaîne de hachage détecte une modification, mais elle ne protège pas
  contre la destruction complète du journal ni contre la suppression des **derniers** événements :
  c'est pourquoi l'empreinte finale est affichée à l'export, pour être conservée ailleurs
  (en entreprise, les journaux sont envoyés en temps réel vers un serveur séparé, type SIEM).
- **Une seule exécution.** Les horodatages sont proches à la milliseconde : la chronologie montre
  l'ordre des événements, pas la durée d'une vraie attaque.

## Aide extérieure

Claude (assistant IA d'Anthropic) a écrit, à partir de mes demandes, le code, les tests, les
scénarios, le diagramme du pipeline et le texte de ce README.

**J'ai réalisé moi-même :** le choix du sujet et des améliorations (MITRE ATT&CK, journal chaîné,
section Limites), l'installation et l'exécution du projet sur ma machine Windows (tests
automatiques, scénarios 1 et 2, export du journal) et le test de falsification du journal présenté dans
« Mes essais ». J'ai étudié chaque fichier pour pouvoir l'expliquer.
