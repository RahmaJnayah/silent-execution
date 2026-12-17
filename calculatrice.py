# calculatrice.py
# Moteur de calcul de la calculatrice : + - * / et parenthèses.
# On n'utilise PAS eval() (dangereux : il exécute n'importe quel code Python).
# On analyse l'expression avec le module ast et on n'accepte que des nombres et des opérations.

import ast
import operator

OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


class ErreurCalcul(Exception):
    pass


def calculer(expression):
    """Calcule une expression comme '12+3*(4-1)'. Lève ErreurCalcul si elle est invalide."""
    expression = expression.replace("×", "*").replace("÷", "/").replace(",", ".").strip()
    if not expression:
        raise ErreurCalcul("Expression vide")
    try:
        arbre = ast.parse(expression, mode="eval")
    except SyntaxError:
        raise ErreurCalcul("Expression invalide")
    resultat = _evaluer(arbre.body)
    # 6.0 s'affiche 6
    if isinstance(resultat, float) and resultat.is_integer():
        return int(resultat)
    return round(resultat, 10)


def _evaluer(noeud):
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, (int, float)) \
            and not isinstance(noeud.value, bool):
        return noeud.value
    if isinstance(noeud, ast.BinOp) and type(noeud.op) in OPERATIONS:
        gauche, droite = _evaluer(noeud.left), _evaluer(noeud.right)
        if isinstance(noeud.op, ast.Div) and droite == 0:
            raise ErreurCalcul("Division par zéro")
        return OPERATIONS[type(noeud.op)](gauche, droite)
    if isinstance(noeud, ast.UnaryOp) and isinstance(noeud.op, (ast.USub, ast.UAdd)):
        valeur = _evaluer(noeud.operand)
        return -valeur if isinstance(noeud.op, ast.USub) else valeur
    raise ErreurCalcul("Seuls les nombres et + - × ÷ ( ) sont autorisés")
