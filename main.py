# main.py
# Point d'entrée : calculatrice Tkinter qui peut déclencher la simulation à la demande.
#   python main.py                                        -> interface graphique
#   python main.py --cli --scenario scenarios/scenario2.json [--export]  -> ligne de commande
#   python main.py --verifier exports/exemple_journal_scenario2.csv       -> vérifier un journal exporté

import argparse
import glob
import os
import sys
from datetime import datetime

from calculatrice import ErreurCalcul, calculer
from journal import charger_journal, verifier_integrite
from simulation import Simulation, charger_scenario

DOSSIER = os.path.dirname(os.path.abspath(__file__))
DOSSIER_SCENARIOS = os.path.join(DOSSIER, "scenarios")
DOSSIER_EXPORTS = os.path.join(DOSSIER, "exports")


def lister_scenarios():
    return sorted(glob.glob(os.path.join(DOSSIER_SCENARIOS, "*.json")))


def lancer_simulation(chemin_scenario):
    sim = Simulation(charger_scenario(chemin_scenario))
    sim.executer()
    return sim


def exporter(sim, chemin_scenario):
    base = os.path.splitext(os.path.basename(chemin_scenario))[0]
    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    prefixe = os.path.join(DOSSIER_EXPORTS, f"journal_{base}_{horodatage}")
    return sim.journal.exporter_csv(prefixe + ".csv"), sim.journal.exporter_json(prefixe + ".json")


def verifier_fichier(chemin):
    """Relit un journal exporté et vérifie sa chaîne de hachage."""
    try:
        evenements = charger_journal(chemin)
    except (OSError, ValueError) as e:
        return False, f"Impossible de lire le journal : {e}"
    return verifier_integrite(evenements)


# ------------------------------------------------------------------ CLI
def mode_verifier(chemin):
    ok, message = verifier_fichier(chemin)
    print(message)
    return 0 if ok else 2


def mode_cli(args):
    if not args.scenario:
        print("Indiquer un scénario : --scenario scenarios/scenario1.json")
        print("Scénarios disponibles :", *[os.path.relpath(s, DOSSIER) for s in lister_scenarios()], sep="\n  ")
        return 1
    sim = lancer_simulation(args.scenario)
    print(sim.rapport_texte())
    if args.export:
        csv_, json_ = exporter(sim, args.scenario)
        print(f"\nJournal exporté : {os.path.relpath(csv_, DOSSIER)} et {os.path.relpath(json_, DOSSIER)}")
        print(f"Empreinte finale à conserver à part : {sim.journal.evenements()[-1]['hash']}")
    return 0


# ------------------------------------------------------------------ Interface graphique
def mode_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, ttk

    fenetre = tk.Tk()
    fenetre.title("Calculatrice — P4 Silent Execution (simulation pédagogique)")
    fenetre.resizable(False, False)

    ecran = tk.StringVar(value="")
    tk.Entry(fenetre, textvariable=ecran, font=("Consolas", 20), justify="right",
             width=18).grid(row=0, column=0, columnspan=4, padx=8, pady=8)

    def ajouter(c):
        if ecran.get() == "Erreur":
            ecran.set("")
        ecran.set(ecran.get() + c)

    def egal():
        try:
            ecran.set(str(calculer(ecran.get())))
        except ErreurCalcul:
            ecran.set("Erreur")

    touches = [
        ("7", 1, 0), ("8", 1, 1), ("9", 1, 2), ("÷", 1, 3),
        ("4", 2, 0), ("5", 2, 1), ("6", 2, 2), ("×", 2, 3),
        ("1", 3, 0), ("2", 3, 1), ("3", 3, 2), ("-", 3, 3),
        ("0", 4, 0), (".", 4, 1), ("(", 4, 2), ("+", 4, 3),
        (")", 5, 0),
    ]
    for texte, l, c in touches:
        tk.Button(fenetre, text=texte, width=5, height=2, font=("Arial", 14),
                  command=lambda t=texte: ajouter(t)).grid(row=l, column=c, padx=2, pady=2)
    tk.Button(fenetre, text="C", width=5, height=2, font=("Arial", 14),
              command=lambda: ecran.set("")).grid(row=5, column=1, padx=2, pady=2)
    tk.Button(fenetre, text="=", width=12, height=2, font=("Arial", 14),
              command=egal).grid(row=5, column=2, columnspan=2, padx=2, pady=2)
    fenetre.bind("<Return>", lambda e: egal())

    # ---- Déclencheur visible de la simulation ----
    cadre = tk.LabelFrame(fenetre, text="Simulation pédagogique (données fictives)")
    cadre.grid(row=6, column=0, columnspan=4, padx=8, pady=8, sticky="we")
    scenarios = lister_scenarios()
    noms = [os.path.basename(s) for s in scenarios]
    choix = ttk.Combobox(cadre, values=noms, state="readonly", width=24)
    if noms:
        choix.current(0)
    choix.grid(row=0, column=0, padx=4, pady=4)

    def ouvrir_simulation():
        if not noms:
            messagebox.showerror("Simulation", "Aucun scénario dans le dossier scenarios/")
            return
        chemin = scenarios[choix.current()]
        sim = lancer_simulation(chemin)
        fen = tk.Toplevel(fenetre)
        fen.title(f"Résultat — {sim.nom}")
        zone = scrolledtext.ScrolledText(fen, width=150, height=34, font=("Consolas", 10), wrap="none")
        zone.pack(padx=6, pady=6)
        zone.insert("1.0", sim.rapport_texte())
        zone.configure(state="disabled")

        def faire_export():
            csv_, json_ = exporter(sim, chemin)
            messagebox.showinfo("Export", f"Journal exporté :\n{csv_}\n{json_}\n\n"
                                f"Empreinte finale à conserver à part :\n{sim.journal.evenements()[-1]['hash']}")

        tk.Button(fen, text="Exporter le journal (CSV + JSON)", command=faire_export).pack(pady=4)

    tk.Button(cadre, text="Lancer la simulation", command=ouvrir_simulation).grid(row=0, column=1, padx=4)

    def verifier_journal():
        chemin = filedialog.askopenfilename(
            title="Choisir un journal exporté", initialdir=DOSSIER_EXPORTS,
            filetypes=[("Journaux", "*.csv *.json"), ("Tous les fichiers", "*.*")])
        if not chemin:
            return
        ok, message = verifier_fichier(chemin)
        (messagebox.showinfo if ok else messagebox.showwarning)("Intégrité du journal", message)

    tk.Button(cadre, text="Vérifier un journal exporté", command=verifier_journal).grid(
        row=1, column=0, columnspan=2, padx=4, pady=4, sticky="we")
    fenetre.mainloop()


def main():
    p = argparse.ArgumentParser(description="P4 Silent Execution — calculatrice et simulation fictive")
    p.add_argument("--cli", action="store_true", help="mode ligne de commande (sans interface)")
    p.add_argument("--scenario", help="chemin du scénario JSON")
    p.add_argument("--export", action="store_true", help="exporter le journal dans exports/")
    p.add_argument("--verifier", metavar="JOURNAL", help="vérifier l'intégrité d'un journal exporté (.csv ou .json)")
    args = p.parse_args()
    if args.verifier:
        return mode_verifier(args.verifier)
    if args.cli:
        return mode_cli(args)
    mode_gui()
    return 0


if __name__ == "__main__":
    sys.exit(main())
