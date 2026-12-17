# registre.py
# Registre en mémoire des fichiers fictifs.
# Aucun vrai fichier n'est ouvert, modifié ou chiffré : tout est dans un dictionnaire.

DISPONIBLE = "disponible"
BLOQUE = "bloqué"
ETATS_VALIDES = (DISPONIBLE, BLOQUE)


class Registre:
    def __init__(self, ids_fichiers):
        """Crée le registre : chaque fichier fictif commence « disponible ».
        L'identifiant est une clé de dictionnaire, donc un fichier ne peut pas exister deux fois."""
        if not ids_fichiers:
            raise ValueError("Le scénario doit contenir au moins un fichier fictif.")
        self._etats = {id_f: DISPONIBLE for id_f in ids_fichiers}

    def ids(self):
        """Liste des identifiants, dans l'ordre du scénario."""
        return list(self._etats.keys())

    def existe(self, id_f):
        return id_f in self._etats

    def etat(self, id_f):
        """Renvoie l'état actuel d'un fichier. Erreur claire si l'identifiant n'existe pas."""
        if id_f not in self._etats:
            raise KeyError(f"Fichier fictif inconnu : {id_f}")
        return self._etats[id_f]

    def changer_etat(self, id_f, nouvel_etat):
        """Change l'état d'un fichier et indique si quelque chose a VRAIMENT changé.
        Renvoie un tuple (etat_avant, etat_apres, change)."""
        if nouvel_etat not in ETATS_VALIDES:
            raise ValueError(f"État invalide : {nouvel_etat}")
        avant = self.etat(id_f)
        if avant == nouvel_etat:
            # Tentative sans effet (ex. : bloquer un fichier déjà bloqué).
            return avant, avant, False
        self._etats[id_f] = nouvel_etat
        return avant, nouvel_etat, True

    def snapshot(self):
        """Copie indépendante de l'état actuel.
        dict(...) crée un nouveau dictionnaire : modifier le registre ensuite ne change pas la copie."""
        return dict(self._etats)

    def fichiers_bloques(self):
        """Liste des fichiers actuellement bloqués (utile pour la restauration)."""
        return [id_f for id_f, e in self._etats.items() if e == BLOQUE]

    def compteurs(self):
        """Compte les FICHIERS DISTINCTS par état, calculé à partir du registre.
        Jamais un compteur incrémenté à chaque tentative."""
        total = len(self._etats)
        indisponibles = sum(1 for e in self._etats.values() if e == BLOQUE)
        return {
            "total": total,
            "disponibles": total - indisponibles,
            "indisponibles": indisponibles,
        }
