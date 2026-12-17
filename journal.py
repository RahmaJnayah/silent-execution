# journal.py
# Journal horodaté des événements de la simulation.
# - Chaque événement a un identifiant unique (EVT-001, EVT-002…) pour pouvoir être cité comme preuve.
# - Chaque événement porte la technique MITRE ATT&CK qu'il simule (ou « - »).
# - Les événements sont chaînés par SHA-256 : chaque événement contient l'empreinte du précédent.
#   Modifier, supprimer ou insérer une ligne dans un journal exporté casse la chaîne et se détecte.

import csv
import hashlib
import json
import os
from datetime import datetime

# Empreinte de départ de la chaîne (le « précédent » du premier événement).
HASH_INITIAL = "0" * 64

CHAMPS = ["evt_id", "heure", "phase", "action", "id_fictif", "etat_avant", "etat_apres",
          "resultat", "technique", "hash_precedent", "hash"]
# Tous les champs sauf « hash » entrent dans le calcul de l'empreinte.
CHAMPS_HACHES = [c for c in CHAMPS if c != "hash"]


def calculer_hash(evt):
    """SHA-256 du contenu de l'événement (y compris l'empreinte du précédent).
    json.dumps avec sort_keys donne toujours le même texte pour le même contenu."""
    contenu = {c: str(evt.get(c, "")) for c in CHAMPS_HACHES}
    texte = json.dumps(contenu, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def verifier_integrite(evenements):
    """Vérifie la chaîne de hachage d'une liste d'événements.
    Renvoie (ok, message). Le message indique le premier événement où la chaîne casse."""
    if not evenements:
        return False, "Journal vide : rien à vérifier."
    precedent = HASH_INITIAL
    for i, evt in enumerate(evenements):
        evt_id = evt.get("evt_id", f"ligne {i + 1}")
        attendu_id = f"EVT-{i + 1:03d}"
        if evt_id != attendu_id:
            return False, (f"Journal MODIFIÉ : {attendu_id} attendu en position {i + 1}, "
                           f"{evt_id} trouvé (événement supprimé, ajouté ou déplacé).")
        if evt.get("hash_precedent") != precedent:
            return False, (f"Journal MODIFIÉ : la chaîne est rompue avant {evt_id} "
                           f"(son hash_precedent ne correspond pas à l'événement précédent).")
        if calculer_hash(evt) != evt.get("hash"):
            return False, f"Journal MODIFIÉ : le contenu de {evt_id} ne correspond plus à son empreinte."
        precedent = evt["hash"]
    return True, (f"Journal INTÈGRE : {len(evenements)} événements, chaîne de hachage valide "
                  f"(empreinte finale {precedent[:16]}…).")


def charger_journal(chemin):
    """Relit un journal exporté (.csv ou .json) pour le vérifier."""
    if chemin.lower().endswith(".json"):
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    with open(chemin, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Journal:
    def __init__(self):
        self._evenements = []

    def ajouter(self, phase, action, id_fictif="-", avant="-", apres="-", resultat="", technique="-"):
        """Ajoute un événement chaîné au précédent et le renvoie.
        phase     : INIT, VOL, IMPACT, RECUP, FIN
        action    : ce qui a été tenté (LECTURE, BLOCAGE, RESTAURER, VERIF…)
        avant / apres : état du fichier avant et après l'action (la preuve)
        resultat  : CHANGEMENT, AUCUN CHANGEMENT…
        technique : identifiant MITRE ATT&CK simulé (ex. T1486), ou « - »"""
        precedent = self._evenements[-1]["hash"] if self._evenements else HASH_INITIAL
        evt = {
            "evt_id": f"EVT-{len(self._evenements) + 1:03d}",
            "heure": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "phase": phase,
            "action": action,
            "id_fictif": id_fictif,
            "etat_avant": avant,
            "etat_apres": apres,
            "resultat": resultat,
            "technique": technique,
            "hash_precedent": precedent,
        }
        evt["hash"] = calculer_hash(evt)
        self._evenements.append(evt)
        return evt

    def evenements(self):
        """Copie de la liste des événements (le journal ne peut pas être modifié de l'extérieur)."""
        return [dict(e) for e in self._evenements]

    def __len__(self):
        return len(self._evenements)

    def verifier(self):
        return verifier_integrite(self._evenements)

    @staticmethod
    def formater(evt):
        """Une ligne lisible, utilisée pour l'affichage et la vidéo."""
        return (f"[{evt['heure'][11:]}] {evt['evt_id']} | {evt['phase']:<6} | {evt['action']:<9} | "
                f"{evt['id_fictif']:<12} | {evt['etat_avant']:<10} -> {evt['etat_apres']:<10} | "
                f"{evt['technique']:<9} | #{evt['hash'][:8]} | {evt['resultat']}")

    def texte(self):
        return "\n".join(self.formater(e) for e in self._evenements)

    def exporter_csv(self, chemin):
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        with open(chemin, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CHAMPS)
            w.writeheader()
            w.writerows(self._evenements)
        return chemin

    def exporter_json(self, chemin):
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(self._evenements, f, ensure_ascii=False, indent=2)
        return chemin
