# simulation.py
# Rejoue un incident de rançongiciel SIMULÉ sur des données fictives, en mémoire.
# Phases : VOL (lecture du profil fictif) -> IMPACT (blocage) -> RECUP (restauration + vérification).

import json

from journal import Journal
from registre import BLOQUE, DISPONIBLE, Registre

# Catégories attendues dans le profil navigateur fictif.
CATEGORIES = ("identifiants", "cookies", "historique")

# Techniques MITRE ATT&CK simulées (référentiel mondial des techniques d'attaque, https://attack.mitre.org).
# La simulation n'exécute aucune de ces techniques : elle les représente sur des données fictives.
TECHNIQUES = {
    "identifiants": ("T1555.003", "Credentials from Web Browsers"),
    "cookies": ("T1539", "Steal Web Session Cookie"),
    "historique": ("T1217", "Browser Information Discovery"),
    "blocage": ("T1486", "Data Encrypted for Impact"),
}


def charger_scenario(chemin):
    """Lit un scénario JSON et vérifie les champs obligatoires."""
    with open(chemin, encoding="utf-8") as f:
        scenario = json.load(f)
    for champ in ("nom", "profil", "fichiers", "cibles_blocage"):
        if champ not in scenario:
            raise ValueError(f"Scénario invalide : champ « {champ} » manquant ({chemin})")
    return scenario


class Simulation:
    def __init__(self, scenario):
        self.scenario = scenario
        self.nom = scenario.get("nom", "sans nom")
        self.profil = scenario.get("profil", {})
        self.registre = Registre(scenario["fichiers"])
        self.journal = Journal()
        self.snapshot_initial = self.registre.snapshot()  # preuve de l'état de départ
        self.tentatives = 0          # nombre de tentatives de blocage
        self.changements_reels = 0   # nombre de vrais changements d'état lors du blocage
        self.max_indisponibles = 0
        self.entrees_par_categorie = {}
        self.compteurs_etapes = {}

        c = self.registre.compteurs()
        self.compteurs_etapes["avant"] = c
        self.journal.ajouter("INIT", "DEBUT", resultat=(
            f"Scénario « {self.nom} » chargé : {c['total']} fichiers fictifs, "
            f"{c['disponibles']} disponibles"))

    # ---------- Phase 1 : VOL (lecture du profil fictif) ----------
    def lire_profil(self):
        """Pour chaque catégorie attendue, compte les entrées traitées.
        Une catégorie absente donne 0 entrée et un événement « ABSENTE », sans erreur."""
        for cat in CATEGORIES:
            entrees = self.profil.get(cat)   # .get() : pas de crash si la catégorie manque
            technique = TECHNIQUES[cat][0]
            if entrees is None:
                self.entrees_par_categorie[cat] = 0
                self.journal.ajouter("VOL", "LECTURE", cat, resultat="ABSENTE (0 entrée)",
                                     technique=technique)
            else:
                n = len(entrees)
                self.entrees_par_categorie[cat] = n
                self.journal.ajouter("VOL", "LECTURE", cat,
                                     resultat=f"{n} entrée{'s' if n > 1 else ''} traitée{'s' if n > 1 else ''}",
                                     technique=technique)
        # Catégories inattendues : signalées mais non traitées.
        for cat in self.profil:
            if cat not in CATEGORIES:
                self.journal.ajouter("VOL", "LECTURE", cat, resultat="IGNORÉE (catégorie non prévue)")
        return dict(self.entrees_par_categorie)

    # ---------- Phase 2 : IMPACT (blocage) ----------
    def bloquer(self, cibles=None):
        """Tente de bloquer chaque cible. Chaque tentative est journalisée,
        mais seul un vrai changement d'état modifie le registre."""
        if cibles is None:
            cibles = self.scenario["cibles_blocage"]
        for id_f in cibles:
            self.tentatives += 1
            if not self.registre.existe(id_f):
                self.journal.ajouter("IMPACT", "BLOCAGE", id_f, resultat="ERREUR (fichier fictif inconnu)",
                                     technique=TECHNIQUES["blocage"][0])
                continue
            avant, apres, change = self.registre.changer_etat(id_f, BLOQUE)
            if change:
                self.changements_reels += 1
                resultat = "CHANGEMENT"
            else:
                resultat = "AUCUN CHANGEMENT (déjà bloqué)"
            nb = self.registre.compteurs()["indisponibles"]
            self.journal.ajouter("IMPACT", "BLOCAGE", id_f, avant, apres,
                                 f"{resultat} | indisponibles : {nb}",
                                 technique=TECHNIQUES["blocage"][0])
            self.max_indisponibles = max(self.max_indisponibles, nb)
        self.compteurs_etapes["apres_blocage"] = self.registre.compteurs()
        return self.compteurs_etapes["apres_blocage"]

    # ---------- Phase 3 : RECUP (restauration) ----------
    def restaurer(self):
        """Remet à « disponible » les fichiers réellement bloqués."""
        for id_f in self.registre.fichiers_bloques():
            avant, apres, _ = self.registre.changer_etat(id_f, DISPONIBLE)
            nb = self.registre.compteurs()["indisponibles"]
            self.journal.ajouter("RECUP", "RESTAURER", id_f, avant, apres,
                                 f"CHANGEMENT | indisponibles : {nb}")
        self.compteurs_etapes["apres_restauration"] = self.registre.compteurs()
        return self.compteurs_etapes["apres_restauration"]

    def verifier_restauration(self):
        """Compare l'état final au snapshot initial : c'est la preuve du retour à l'état initial."""
        final = self.registre.snapshot()
        differences = [i for i in self.snapshot_initial if self.snapshot_initial[i] != final[i]]
        ok = not differences
        if ok:
            msg = "Restauration complète : OUI (état final = état initial)"
        else:
            msg = f"Restauration complète : NON (différences : {', '.join(differences)})"
        self.journal.ajouter("RECUP", "VERIF", resultat=msg)
        return ok

    # ---------- Tout enchaîner ----------
    def executer(self):
        self.lire_profil()
        self.bloquer()
        self.restaurer()
        ok = self.verifier_restauration()
        r = self.resume()
        self.journal.ajouter("FIN", "RESUME", resultat=(
            f"tentatives {r['tentatives']} | changements réels {r['changements_reels']} | "
            f"indisponibles max {r['max_indisponibles']} | indisponibles final "
            f"{r['compteurs']['apres_restauration']['indisponibles']}"))
        return ok

    def resume(self):
        return {
            "scenario": self.nom,
            "entrees_par_categorie": dict(self.entrees_par_categorie),
            "tentatives": self.tentatives,
            "changements_reels": self.changements_reels,
            "max_indisponibles": self.max_indisponibles,
            "compteurs": dict(self.compteurs_etapes),
        }

    def techniques_observees(self):
        """Pour chaque technique ATT&CK simulée : nombre d'événements et événements concernés."""
        par_code = {}
        for evt in self.journal.evenements():
            if evt["technique"] != "-":
                par_code.setdefault(evt["technique"], []).append(evt["evt_id"])
        noms = {code: nom for code, nom in TECHNIQUES.values()}
        return [(code, noms.get(code, "?"), ids) for code, ids in par_code.items()]

    def rapport_texte(self):
        """Texte affiché dans la calculatrice et en ligne de commande."""
        r = self.resume()
        lignes = [f"=== Simulation : {r['scenario']} ===", "", "Profil fictif (entrées traitées) :"]
        for cat in CATEGORIES:
            n = r["entrees_par_categorie"].get(cat, 0)
            etat = "absente" if self.profil.get(cat) is None else "présente"
            lignes.append(f"  - {cat:<12} : {n} ({etat})")
        lignes.append("")
        lignes.append("Compteurs de fichiers (fichiers distincts) :")
        noms = {"avant": "Avant l'incident", "apres_blocage": "Après le blocage",
                "apres_restauration": "Après la restauration"}
        for cle, libelle in noms.items():
            if cle in r["compteurs"]:
                c = r["compteurs"][cle]
                lignes.append(f"  - {libelle:<22} : {c['disponibles']} disponible(s), "
                              f"{c['indisponibles']} indisponible(s) sur {c['total']}")
        lignes.append("")
        lignes.append(f"Tentatives de blocage : {r['tentatives']} | Changements d'état réels : "
                      f"{r['changements_reels']}")
        lignes.append("")
        lignes.append("Techniques MITRE ATT&CK simulées :")
        for code, nom, ids in self.techniques_observees():
            lignes.append(f"  - {code:<9} {nom:<32} : {', '.join(ids)}")
        lignes.append("")
        ok, message = self.journal.verifier()
        lignes.append(f"Intégrité du journal : {message}")
        lignes.append("")
        lignes.append("Journal :")
        lignes.append(self.journal.texte())
        return "\n".join(lignes)
