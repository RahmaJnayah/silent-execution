# tests/test_simulation.py
# Lancer depuis la racine du projet :  python -m pytest -v

import os
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from calculatrice import ErreurCalcul, calculer  # noqa: E402
from registre import BLOQUE, DISPONIBLE, Registre  # noqa: E402
from simulation import Simulation, charger_scenario  # noqa: E402


def scenario(nom):
    return charger_scenario(os.path.join(RACINE, "scenarios", nom))


# ---------- Cas F01 (vérification complémentaire du sujet) ----------
def test_f01_deux_tentatives_un_seul_fichier_indisponible():
    sim = Simulation(scenario("scenario_f01.json"))
    assert sim.registre.compteurs()["indisponibles"] == 0

    sim.bloquer(["F01"])
    assert sim.registre.etat("F01") == BLOQUE
    assert sim.registre.compteurs()["indisponibles"] == 1

    sim.bloquer(["F01"])                       # deuxième tentative, même fichier
    assert sim.registre.etat("F01") == BLOQUE
    assert sim.registre.compteurs()["indisponibles"] == 1   # toujours 1, pas 2

    assert sim.tentatives == 2
    assert sim.changements_reels == 1

    sim.restaurer()
    assert sim.registre.etat("F01") == DISPONIBLE
    assert sim.registre.compteurs()["indisponibles"] == 0
    assert sim.verifier_restauration() is True


def test_f01_le_journal_prouve_l_absence_de_second_changement():
    sim = Simulation(scenario("scenario_f01.json"))
    sim.bloquer()
    blocages = [e for e in sim.journal.evenements() if e["action"] == "BLOCAGE"]
    assert blocages[0]["etat_avant"] == DISPONIBLE and blocages[0]["etat_apres"] == BLOQUE
    assert blocages[0]["resultat"].startswith("CHANGEMENT")
    assert blocages[0]["resultat"].endswith("indisponibles : 1")
    assert blocages[1]["resultat"].endswith("indisponibles : 1")
    assert blocages[1]["etat_avant"] == BLOQUE and blocages[1]["etat_apres"] == BLOQUE
    assert blocages[1]["resultat"].startswith("AUCUN CHANGEMENT")


# ---------- Catégorie absente (cas inédit) ----------
def test_categorie_absente_sans_erreur():
    sim = Simulation(scenario("scenario2.json"))
    entrees = sim.lire_profil()
    assert entrees == {"identifiants": 1, "cookies": 0, "historique": 2}
    lecture_cookies = [e for e in sim.journal.evenements()
                       if e["action"] == "LECTURE" and e["id_fictif"] == "cookies"]
    assert len(lecture_cookies) == 1
    assert "ABSENTE" in lecture_cookies[0]["resultat"]


def test_categorie_presente_mais_vide_n_est_pas_absente():
    sim = Simulation(scenario("scenario_f01.json"))
    sim.lire_profil()
    assert "ABSENTE" not in sim.rapport_texte().split("Journal :")[0]


# ---------- Restauration ----------
@pytest.mark.parametrize("nom", ["scenario1.json", "scenario2.json", "scenario3.json", "scenario_f01.json"])
def test_restauration_ramene_l_etat_initial(nom):
    sim = Simulation(scenario(nom))
    assert sim.executer() is True
    assert sim.registre.snapshot() == sim.snapshot_initial
    verif = [e for e in sim.journal.evenements() if e["action"] == "VERIF"]
    assert "OUI" in verif[0]["resultat"]


# ---------- Résultat à auditer ----------
def test_audit_deux_tentatives_ne_font_pas_deux_fichiers():
    sim = Simulation(scenario("scenario2.json"))
    sim.executer()
    r = sim.resume()
    assert r["tentatives"] == 3
    assert r["changements_reels"] == 2
    assert r["compteurs"]["apres_blocage"]["indisponibles"] == 2   # F01 et F02, pas 3


def test_cible_inconnue_est_journalisee_sans_crash():
    sim = Simulation({"nom": "t", "profil": {}, "fichiers": ["F01"], "cibles_blocage": ["F99"]})
    sim.bloquer()
    assert sim.registre.compteurs()["indisponibles"] == 0
    assert "ERREUR" in sim.journal.evenements()[-1]["resultat"]


# ---------- Registre ----------
def test_snapshot_est_une_copie_independante():
    r = Registre(["F01", "F02"])
    copie = r.snapshot()
    r.changer_etat("F01", BLOQUE)
    assert copie["F01"] == DISPONIBLE


def test_registre_vide_refuse():
    with pytest.raises(ValueError):
        Registre([])


# ---------- Journal ----------
def test_export_csv_et_json(tmp_path):
    sim = Simulation(scenario("scenario2.json"))
    sim.executer()
    csv_ = sim.journal.exporter_csv(str(tmp_path / "j.csv"))
    json_ = sim.journal.exporter_json(str(tmp_path / "j.json"))
    assert os.path.getsize(csv_) > 0 and os.path.getsize(json_) > 0
    ids = [e["evt_id"] for e in sim.journal.evenements()]
    assert ids == sorted(set(ids))   # identifiants uniques et croissants


# ---------- Calculatrice ----------
@pytest.mark.parametrize("expr, attendu", [
    ("2+3", 5), ("10-4", 6), ("6×7", 42), ("9÷3", 3), ("7/2", 3.5), ("2*(3+4)", 14), ("-5+2", -3),
])
def test_calculatrice(expr, attendu):
    assert calculer(expr) == attendu


@pytest.mark.parametrize("expr", ["1/0", "", "2+", "__import__('os')", "abc"])
def test_calculatrice_refuse_les_expressions_invalides(expr):
    with pytest.raises(ErreurCalcul):
        calculer(expr)


# ---------- Idée 1 : techniques MITRE ATT&CK ----------
def test_chaque_evenement_vol_et_impact_porte_sa_technique():
    sim = Simulation(scenario("scenario2.json"))
    sim.executer()
    par_cible = {(e["action"], e["id_fictif"]): e["technique"] for e in sim.journal.evenements()}
    assert par_cible[("LECTURE", "identifiants")] == "T1555.003"
    assert par_cible[("LECTURE", "cookies")] == "T1539"
    assert par_cible[("LECTURE", "historique")] == "T1217"
    assert par_cible[("BLOCAGE", "F01")] == "T1486"
    assert par_cible[("RESTAURER", "F01")] == "-"


def test_techniques_observees_listent_les_evenements():
    sim = Simulation(scenario("scenario2.json"))
    sim.executer()
    t = {code: ids for code, _, ids in sim.techniques_observees()}
    assert t["T1486"] == ["EVT-005", "EVT-006", "EVT-007"]


# ---------- Idée 2 : journal chaîné par SHA-256 ----------
from journal import charger_journal, verifier_integrite  # noqa: E402


def journal_exporte(tmp_path, extension):
    sim = Simulation(scenario("scenario2.json"))
    sim.executer()
    chemin = str(tmp_path / f"j.{extension}")
    (sim.journal.exporter_csv if extension == "csv" else sim.journal.exporter_json)(chemin)
    return charger_journal(chemin)


@pytest.mark.parametrize("extension", ["csv", "json"])
def test_journal_exporte_intact_est_valide(tmp_path, extension):
    ok, _ = verifier_integrite(journal_exporte(tmp_path, extension))
    assert ok


@pytest.mark.parametrize("extension", ["csv", "json"])
def test_modifier_une_ligne_est_detecte(tmp_path, extension):
    evts = journal_exporte(tmp_path, extension)
    evts[5]["resultat"] = "CHANGEMENT"        # on « falsifie » EVT-006
    ok, message = verifier_integrite(evts)
    assert not ok and "EVT-006" in message


def test_modifier_et_recalculer_le_hash_est_detecte_a_l_evenement_suivant(tmp_path):
    from journal import calculer_hash
    evts = journal_exporte(tmp_path, "json")
    evts[5]["resultat"] = "CHANGEMENT"
    evts[5]["hash"] = calculer_hash(evts[5])  # le fraudeur recalcule l'empreinte de EVT-006
    ok, message = verifier_integrite(evts)
    assert not ok and "EVT-007" in message    # la chaîne casse au suivant


def test_supprimer_une_ligne_est_detecte(tmp_path):
    evts = journal_exporte(tmp_path, "csv")
    del evts[5]
    ok, message = verifier_integrite(evts)
    assert not ok and "EVT-006" in message


def test_exemple_fourni_est_integre():
    ok, _ = verifier_integrite(charger_journal(os.path.join(RACINE, "exports", "exemple_journal_scenario2.csv")))
    assert ok


# ---------- Scénario 3 : historique absent, cible inconnue, blocage triple ----------
def test_scenario3_prediction():
    sim = Simulation(scenario("scenario3.json"))
    sim.executer()
    r = sim.resume()
    assert r["entrees_par_categorie"] == {"identifiants": 2, "cookies": 1, "historique": 0}
    assert r["tentatives"] == 5
    assert r["changements_reels"] == 2
    assert r["max_indisponibles"] == 2
    erreurs = [e for e in sim.journal.evenements() if "ERREUR" in e["resultat"]]
    assert [e["id_fictif"] for e in erreurs] == ["F09"]
