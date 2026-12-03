#!/usr/bin/env python3
"""roblox-map-upgrade : machine d'état d'une amélioration visuelle de map Roblox (voir SKILL.md).

Le script ne fait aucun travail créatif et n'appelle aucun modèle : il tient l'ordre des étapes, refuse d'avancer
sans preuve, et rend le mandat complet de l'étape suivante à partir des gabarits versionnés (mandats/) et du
profil du jeu (config/profils/<jeu>.json, valeurs locales dans local.env).

Commandes : doctor, ouvrir, etat, suivant, valider, sauter, journal, bilan. Sortie JSON, codes de sortie :
0 ok ; 1 entrée invalide ; 2 profil ou réglage local incomplet ; 3 doctor rouge ; 10 preuve refusée ;
11 étape hors d'ordre ; 12 seuil de la norme non atteint ; 13 outil absent du profil (squelette) ;
14 tours de correction épuisés (rendre la main).
"""
import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import string
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
VERSION = "1.0.0"
TIRET_CADRATIN = "\u2014"
CRITERES_A = ("A1", "A2", "A3", "A4", "A5", "A6", "A7")
MODELES_JUGES = ("opus", "fable")
ETAPES_FIXES = ("dossier", "capture", "audit", "contre-audit", "direction")


class Refus(Exception):
    """Erreur rendue en JSON avec un code de sortie."""

    def __init__(self, code, erreur, **details):
        super().__init__(erreur)
        self.code, self.erreur, self.details = code, erreur, details


# ---------------------------------------------------------------- réglages et profils

def lire_env(fichier):
    """Lit un fichier KEY=valeur (commentaires et lignes vides ignorés)."""
    valeurs = {}
    if fichier.is_file():
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, val = ligne.split("=", 1)
                valeurs[cle.strip()] = val.strip().strip('"').strip("'")
    return valeurs


def reglages():
    """local.env du skill, l'environnement l'emporte."""
    env = lire_env(SKILL / "local.env")
    env.update({k: v for k, v in os.environ.items() if VAR_RE.fullmatch("${%s}" % k)})
    return env


VAR_RE = re.compile(r"\$\{([A-Z][A-Z0-9_]*)\}")


def resoudre(valeur, env, manquantes):
    """Remplace ${VAR} par le réglage local ; note les variables absentes."""
    if isinstance(valeur, str):
        def rempl(m):
            if env.get(m.group(1)):
                return env[m.group(1)]
            manquantes.add(m.group(1))
            return m.group(0)
        return VAR_RE.sub(rempl, valeur)
    if isinstance(valeur, list):
        return [resoudre(v, env, manquantes) for v in valeur]
    if isinstance(valeur, dict):
        return {k: resoudre(v, env, manquantes) for k, v in valeur.items()}
    return valeur


def charger_profil(jeu, env=None):
    fichier = SKILL / "config" / "profils" / ("%s.json" % jeu)
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", jeu or "") or not fichier.is_file():
        connus = sorted(p.stem for p in (SKILL / "config" / "profils").glob("*.json"))
        raise Refus(1, "profil inconnu", jeu=jeu, profils=connus)
    try:
        brut = json.loads(fichier.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise Refus(2, "profil illisible", fichier=str(fichier), cause=str(exc))
    manquantes = set()
    profil = resoudre(brut, reglages() if env is None else env, manquantes)
    for cle in ("depot", "arbre_interdit", "arbres", "preuves"):  # arbres_mac reste tel quel : il vit sur l'autre machine
        if profil.get(cle):
            profil[cle] = os.path.expanduser(profil[cle])
    profil["_manquantes"] = sorted(manquantes)
    profil.setdefault("manque", [])
    return profil


def charger_passes(profil):
    passes = json.loads((SKILL / "config" / "passes.json").read_text(encoding="utf-8"))["passes"]
    retenues = profil.get("passes")
    if retenues:
        passes = [p for p in passes if p["id"] in retenues]
    return passes


def validations():
    return json.loads((SKILL / "config" / "validation.json").read_text(encoding="utf-8"))


def racine_etat(env=None):
    env = reglages() if env is None else env
    return Path(os.path.expanduser(env.get("MAP_UPGRADE_STATE") or "~/.cache/roblox-map-upgrade"))


# ---------------------------------------------------------------- lieu et état

def cle_de(profil, lieu):
    motif = profil.get("lieu_motif", r"[A-Za-z0-9_]+(/[A-Za-z0-9_]+)?")
    if not re.fullmatch(motif, lieu or ""):
        raise Refus(1, "lieu mal écrit", lieu=lieu, motif=motif)
    return lieu.replace("/", "__")


def dossier_etat(profil, lieu, env=None):
    return racine_etat(env) / profil["id"] / cle_de(profil, lieu)


def maintenant():
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def etapes_de(etat):
    liste = list(ETAPES_FIXES)
    for pid in etat["passes"]:
        liste += ["passe:%s" % pid, "juge:%s" % pid]
    return liste + ["fin"]


def nouvel_etat(profil, lieu, passes, pilote=False):
    return {"version": VERSION, "jeu": profil["id"], "lieu": lieu, "cle": cle_de(profil, lieu), "ouvert": maintenant(),
            "pilote": pilote, "passes": [p["id"] for p in passes], "etapes": {}, "tours": {}, "lots": {},
            "historique": []}


def lire_etat(profil, lieu, creer=True, env=None):
    dossier = dossier_etat(profil, lieu, env)
    fichier = dossier / "etat.json"
    if fichier.is_file():
        return json.loads(fichier.read_text(encoding="utf-8")), dossier
    if not creer:
        raise Refus(11, "map non ouverte : lancer « ouvrir » ou « suivant » d'abord", lieu=lieu)
    etat = nouvel_etat(profil, lieu, charger_passes(profil))
    ecrire_etat(etat, dossier)
    return etat, dossier


def ecrire_etat(etat, dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    tmp = dossier / "etat.json.tmp"
    tmp.write_text(json.dumps(etat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(dossier / "etat.json")


def etape_courante(etat):
    for nom in etapes_de(etat):
        if etat["etapes"].get(nom, {}).get("statut") not in ("fait", "saute"):
            return nom
    return None


# ---------------------------------------------------------------- chemins et commandes du profil

def contexte(profil, etat, etape=None, lot=None):
    """Valeurs des gabarits de chemins et de commandes."""
    ctx = {"jeu": profil["id"], "jeu_nom": profil.get("nom", profil["id"]), "lieu": etat["lieu"], "cle": etat["cle"],
           "depot": profil.get("depot") or "", "preuves": profil.get("preuves") or "", "arbres": profil.get("arbres") or "",
           "arbres_mac": profil.get("arbres_mac") or "", "etat_dir": str(dossier_etat(profil, etat["lieu"])),
           "skill": str(SKILL), "etiquette": "avant", "taille": "M"}
    passe = etape.split(":", 1)[1] if etape and ":" in etape else None
    ctx["passe"] = passe or ""
    ctx["lot"] = lot or etat["lots"].get(passe or "", "") or lot_par_defaut(etat, passe)
    return ctx


def lot_par_defaut(etat, passe):
    base = re.sub(r"[^a-z0-9]+", "-", etat["cle"].lower()).strip("-")
    return "mu-%s-%s" % (base, passe) if passe else "mu-%s" % base


class _Strict(dict):
    def __missing__(self, cle):
        raise Refus(2, "variable inconnue dans le profil", variable=cle)


def former(modele, ctx):
    if modele is None:
        return None
    return modele.format_map(_Strict(ctx))


def chemin(profil, nom, ctx):
    modele = profil.get("chemins", {}).get(nom)
    if not modele:
        raise Refus(13, "chemin absent du profil", chemin=nom, jeu=profil["id"], manque=profil.get("manque"))
    return Path(os.path.expanduser(former(modele, ctx)))


def commande(profil, nom, ctx, requise=True):
    modele = profil.get("commandes", {}).get(nom)
    if not modele:
        if requise:
            raise Refus(13, "commande absente du profil (outil pas encore au socle commun ?)", commande=nom,
                        jeu=profil["id"], manque=profil.get("manque"))
        return "(aucune commande « %s » au profil %s)" % (nom, profil["id"])
    return former(modele, ctx)


# ---------------------------------------------------------------- preuves

def _texte(fichier):
    if not fichier.is_file():
        raise Refus(10, "preuve absente", preuve=str(fichier))
    texte = fichier.read_text(encoding="utf-8", errors="replace")
    if TIRET_CADRATIN in texte:
        raise Refus(10, "tiret cadratin (U+2014) dans la preuve : le remplacer", preuve=str(fichier))
    return texte


def _json(fichier):
    texte = _texte(fichier)
    try:
        return json.loads(texte)
    except ValueError as exc:
        raise Refus(10, "preuve JSON illisible", preuve=str(fichier), cause=str(exc))


def _seuil(profil, nom, defaut):
    return profil.get("seuils", {}).get(nom, defaut)


def _images(dossier):
    return sorted(p for p in dossier.glob("*.jpg")) + sorted(p for p in dossier.glob("*.jpeg"))


def preuve_dossier(profil, ctx, fichier):
    texte = _texte(fichier)
    lignes = len(texte.splitlines())
    mini = _seuil(profil, "dossier_lignes_min", 80)
    if lignes < mini:
        raise Refus(10, "dossier technique trop court", lignes=lignes, minimum=mini)
    infos = {"lignes": lignes}
    if profil.get("chemins", {}).get("gros_plans"):
        gp = chemin(profil, "gros_plans", ctx)
        liste = _json(gp)
        if not isinstance(liste, list) or any(not isinstance(e, dict) or not e.get("element") or not e.get("motif_nom")
                                               for e in liste):
            raise Refus(10, "gros plans : liste d'objets {element, motif_nom, position_locale, pourquoi} attendue",
                        preuve=str(gp))
        mini = _seuil(profil, "gros_plans_min", 8)
        if len(liste) < mini:
            raise Refus(10, "trop peu de gros plans", nombre=len(liste), minimum=mini)
        infos["gros_plans"] = len(liste)
    return infos


def preuve_capture(profil, ctx, dossier):
    if not dossier.is_dir():
        raise Refus(10, "dossier de captures absent", preuve=str(dossier))
    for nom in profil.get("captures_fichiers", ["index.json", "releve.json"]):
        _json(dossier / nom)
    images = _images(dossier)
    mini = _seuil(profil, "captures_min", 60)
    if len(images) < mini:
        raise Refus(10, "trop peu d'images", images=len(images), minimum=mini)
    png = list(dossier.glob("*.png"))
    if png:
        raise Refus(10, "PNG gardés : captures en JPEG seulement, supprimer les PNG bruts", png=len(png))
    return {"images": len(images)}


def preuve_audit(profil, ctx, fichier):
    texte = _texte(fichier)
    lignes = len(texte.splitlines())
    mini = _seuil(profil, "audit_lignes_min", 120)
    if lignes < mini:
        raise Refus(10, "audit trop court", lignes=lignes, minimum=mini)
    if not re.search(r"^#+ .*verdict", texte, re.I | re.M):
        raise Refus(10, "section « Verdict » absente de l'audit")
    ids = set(re.findall(re.escape(ctx["cle"]) + r"-\d{2,3}\b", texte))
    mini = _seuil(profil, "constats_min", 20)
    if len(ids) < mini:
        raise Refus(10, "trop peu de constats identifiés (%s-NN)" % ctx["cle"], constats=len(ids), minimum=mini)
    return {"lignes": lignes, "constats": len(ids), "bloquants_cites": len(re.findall(r"\bbloquant", texte, re.I))}


def preuve_contre_audit(profil, ctx, fichier):
    texte = _texte(fichier)
    m = re.search(r"^#+ .*contre-audit.*$", texte, re.I | re.M)
    if not m:
        raise Refus(10, "section « Contre-audit » absente", preuve=str(fichier))
    suite = texte[m.end():].strip().splitlines()
    mini = _seuil(profil, "contre_audit_lignes_min", 20)
    if len(suite) < mini:
        raise Refus(10, "contre-audit trop court", lignes=len(suite), minimum=mini)
    return {"lignes": len(suite)}


MOTS_DIRECTION = (("concept",), ("palette",), ("heure", "soleil"), ("matière", "matiere"), ("kit",),
                  ("caméra", "camera"), ("passe",))


def preuve_direction(profil, ctx, fichier):
    texte = _texte(fichier).lower()
    absents = [m[0] for m in MOTS_DIRECTION if not any(v in texte for v in m)]
    if absents:
        raise Refus(10, "direction incomplète", manque=absents)
    return {"lignes": len(texte.splitlines())}


def commit_integre(profil, sha):
    depot = profil.get("depot")
    branche = profil.get("branche_integration")
    if not depot or not branche or not Path(depot).is_dir():
        raise Refus(13, "dépôt ou branche d'intégration absents du profil : intégration invérifiable")
    try:
        subprocess.run(["git", "-C", depot, "fetch", "-q", "origin"], capture_output=True, timeout=120)
        r = subprocess.run(["git", "-C", depot, "merge-base", "--is-ancestor", sha, branche],
                           capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refus(10, "git injoignable", cause=str(exc))
    return r.returncode == 0


def preuve_passe(profil, ctx, fichier, etat, passe, journal):
    rapport = _json(fichier)
    for champ in ("lot", "commit", "captures_apres", "constats"):
        if not rapport.get(champ) and rapport.get(champ) != []:
            raise Refus(10, "rapport de lot incomplet", champ=champ)
    if not re.fullmatch(r"[0-9a-f]{7,40}", str(rapport["commit"])):
        raise Refus(10, "commit mal écrit", commit=rapport["commit"])
    if not commit_integre(profil, rapport["commit"]):
        raise Refus(10, "commit absent de la branche d'intégration : lot non intégré", commit=rapport["commit"],
                    branche=profil.get("branche_integration"))
    nature = passe["nature"]
    apres = Path(os.path.expanduser(rapport["captures_apres"]))
    if not apres.is_dir():
        raise Refus(10, "captures d'après absentes", captures_apres=str(apres))
    n_apres = len(_images(apres))
    if nature == "reglage":
        mini = _seuil(profil, "captures_restreintes_min", 12)
    else:
        avant = etat["etapes"].get("capture", {}).get("infos", {}).get("images", 0)
        mini = max(_seuil(profil, "captures_restreintes_min", 12), int(avant * _seuil(profil, "ratio_captures_apres", 0.8)))
    if n_apres < mini:
        raise Refus(10, "trop peu de captures d'après pour la validation « %s »" % nature, images=n_apres, minimum=mini)
    if nature == "kit":
        planches = Path(os.path.expanduser(rapport.get("planches") or ""))
        if not rapport.get("planches") or not planches.is_dir() or not _images(planches):
            raise Refus(10, "kit : planches Blender exigées (champ « planches »)")
    if passe.get("touche_sol"):
        bots = Path(os.path.expanduser(str(rapport.get("partie_bots") or "")))
        if not rapport.get("partie_bots") or not bots.exists():
            raise Refus(10, "passe qui touche sol ou collisions : preuve d'une partie avec bots rejouée exigée "
                        "(champ « partie_bots » : journal ou captures de la partie)")
    if not any(e.get("lot") == rapport["lot"] for e in journal):
        raise Refus(10, "aucune entrée au journal de méthode pour ce lot : lancer « journal » d'abord", lot=rapport["lot"])
    return {"lot": rapport["lot"], "commit": rapport["commit"], "captures_apres": str(apres), "images_apres": n_apres}


def _notes(bloc, ou):
    if not isinstance(bloc, dict):
        raise Refus(10, "notes absentes", ou=ou)
    manque = [c for c in CRITERES_A + ("ensemble",) if not isinstance(bloc.get(c), (int, float))]
    if manque:
        raise Refus(10, "notes incomplètes", ou=ou, manque=manque)
    return bloc


def _juge_ok(v):
    if v.get("a_fait_la_passe") is not False:
        raise Refus(10, "le juge doit déclarer « a_fait_la_passe »: false (un agent qui n'a pas fait la passe)")
    modele = str(v.get("modele", "")).lower()
    if not any(m in modele for m in MODELES_JUGES):
        raise Refus(10, "juge en Opus ou Fable seulement, effort high", modele=v.get("modele"))
    rapport = Path(os.path.expanduser(str(v.get("rapport", ""))))
    if not v.get("rapport") or not rapport.is_file():
        raise Refus(10, "rapport écrit du juge absent (champ « rapport »)")
    _texte(rapport)


def preuve_juge(profil, ctx, fichier, passe_id):
    v = _json(fichier)
    if v.get("passe") != passe_id:
        raise Refus(10, "verdict d'une autre passe", attendu=passe_id, lu=v.get("passe"))
    _juge_ok(v)
    _notes(v.get("notes_avant"), "notes_avant")
    _notes(v.get("notes_apres"), "notes_apres")
    if v.get("verdict") not in ("accepte", "a_reprendre"):
        raise Refus(10, "verdict « accepte » ou « a_reprendre » attendu")
    return {"verdict": v["verdict"], "ensemble_avant": v["notes_avant"]["ensemble"],
            "ensemble_apres": v["notes_apres"]["ensemble"], "regressions": len(v.get("regressions") or [])}


def preuve_fin(profil, ctx, fichier):
    v = _json(fichier)
    _juge_ok(v)
    notes = _notes(v.get("notes"), "notes")
    s = profil.get("seuils", {})
    ecarts = []
    if notes["ensemble"] < s.get("ensemble", 8):
        ecarts.append("note d'ensemble %s sous %s" % (notes["ensemble"], s.get("ensemble", 8)))
    for c in CRITERES_A:
        if notes[c] < s.get("critere_a_min", 7):
            ecarts.append("%s à %s sous %s" % (c, notes[c], s.get("critere_a_min", 7)))
    for champ in ("bloquants_ouverts", "majeurs_ouverts"):
        if v.get(champ) != 0:
            ecarts.append("%s : %s (0 attendu)" % (champ, v.get(champ)))
    mesures = v.get("mesures") or {}
    for nom, (cle_s, sens) in {"fps": ("fps_min", ">="), "triangles": ("triangles_max", "<="),
                               "terrain_mo": ("terrain_mo_max", "<=")}.items():
        if cle_s not in s:
            continue
        val = mesures.get(nom)
        if not isinstance(val, (int, float)):
            ecarts.append("mesure « %s » absente" % nom)
        elif (sens == ">=" and val < s[cle_s]) or (sens == "<=" and val > s[cle_s]):
            ecarts.append("%s = %s hors seuil %s %s" % (nom, val, sens, s[cle_s]))
    if not isinstance(mesures.get("chargement_s"), (int, float)):
        ecarts.append("temps de chargement non mesuré (mesures.chargement_s ; consigné, sans plafond)")
    if v.get("cameras_jugees") is not True:
        ecarts.append("caméras du film, du spectateur et de la mort non recadrées ni jugées (cameras_jugees)")
    identite = v.get("identite") or {}
    for champ in ("nom", "textes_langues", "image_chargement"):
        if identite.get(champ) is not True:
            ecarts.append("identité : « %s » non accordé à la nouvelle map" % champ)
    if ecarts:
        raise Refus(12, "map pas finie : seuils de la norme non atteints", ecarts=ecarts)
    return {"ensemble": notes["ensemble"], "mesures": mesures}


# ---------------------------------------------------------------- mandats

def gabarit(nom):
    fichier = SKILL / "mandats" / ("%s.md" % nom)
    texte = fichier.read_text(encoding="utf-8")
    m = re.match(r"<!-- gabarit (\S+) v(\d+) -->\n", texte)
    version = "%s v%s" % (m.group(1), m.group(2)) if m else "%s v?" % nom
    return (texte[m.end():] if m else texte), version


def bloc_liste(items, puce="- "):
    return "\n".join(puce + str(i) for i in items) if items else "(rien)"


def agent_de(profil, cle_agent):
    a = dict(profil.get("agents", {}).get(cle_agent) or {})
    a.setdefault("type", "general-purpose")
    a.setdefault("modele", "opus")
    a.setdefault("effort", "high")
    return a


def preuve_attendue(profil, etat, etape, ctx):
    if etape == "dossier":
        return chemin(profil, "dossier", ctx)
    if etape == "capture":
        return chemin(profil, "captures_avant", ctx)
    if etape in ("audit", "contre-audit"):
        return chemin(profil, "audit", ctx)
    if etape == "direction":
        return chemin(profil, "direction", ctx)
    if etape.startswith("passe:"):
        return Path(ctx["etat_dir"]) / ("passe-%s.json" % ctx["passe"])
    if etape.startswith("juge:"):
        return chemin(profil, "juge", ctx)
    return chemin(profil, "fin", ctx)


def deja(etat, etape):
    """Chemin de la preuve validée d'une étape (elle prime sur le chemin par défaut du profil)."""
    return etat["etapes"].get(etape, {}).get("preuve") if etat["etapes"].get(etape, {}).get("statut") == "fait" else None


HORS_OUTILS = {"budget", "capture_apres", "capture_restreinte", "partie_bots", "valider_jeu", "saillies"}


def rendre_mandat(profil, etat, etape, lot=None):
    passes = {p["id"]: p for p in charger_passes(profil)}
    ctx = contexte(profil, etat, etape, lot)
    preuve = preuve_attendue(profil, etat, etape, ctx)
    commun, v_commun = gabarit("commun")
    v = dict(ctx)
    v.update({"norme": os.path.join(ctx["depot"], profil.get("norme") or "") if profil.get("norme") else "(pas encore de norme écrite pour ce jeu : appliquer references/norme-generique.md du skill)",
              "grille": str(SKILL / "references" / "grille.md"), "pieges": str(SKILL / "references" / "pieges.md"),
              "regles_jeu": bloc_liste([former(r, dict(ctx, interdit=profil.get("arbre_interdit") or "(aucun)",
                                                     lecture_seule=profil.get("depot") or ""))
                                          for r in profil.get("regles", [])]), "docs_outils": bloc_liste(
                  [os.path.join(ctx["depot"], d) for d in profil.get("docs", [])]),
              "preuve": str(preuve), "upgrade": "python3 %s" % (SKILL / "scripts" / "upgrade.py"),
              "lecture_seule": profil.get("depot") or "", "interdit": profil.get("arbre_interdit") or "(aucun)",
              "dossier_avant": deja(etat, "capture") or str(chemin(profil, "captures_avant", ctx)),
              "audit": deja(etat, "audit") or str(chemin(profil, "audit", ctx)),
              "direction": deja(etat, "direction") or str(chemin(profil, "direction", ctx)),
              "dossier": deja(etat, "dossier") or str(chemin(profil, "dossier", ctx)),
              "gros_plans": str(chemin(profil, "gros_plans", ctx)) if profil.get("chemins", {}).get("gros_plans") else "(sans objet)",
              "seuils": json.dumps(profil.get("seuils", {}), ensure_ascii=False),
              "mini_captures": str(_seuil(profil, "captures_min", 60))})
    if etape == "dossier":
        nom, cle_agent = "dossier", "dossier"
    elif etape == "capture":
        nom, cle_agent = "capture", "capture"
        v["cmd_nouvel_arbre"] = commande(profil, "nouvel_arbre", ctx)
        v["cmd_capture"] = commande(profil, "capture", ctx)
        v["cmd_planches"] = commande(profil, "planches", dict(ctx, dossier=v["dossier_avant"]))
    elif etape in ("audit", "contre-audit", "direction"):
        nom = cle_agent = etape
        v["cmd_planches"] = commande(profil, "planches", dict(ctx, dossier=v["dossier_avant"]))
        v["passes_liste"] = bloc_liste(["%s %s : %s" % (p["id"], p["nom"], p["contenu"]) for p in passes.values()
                                        if p["id"] in etat["passes"]])
    elif etape.startswith("passe:"):
        p = passes[ctx["passe"]]
        if p.get("accroche"):
            raise Refus(13, "passe d'accroche : son skill dédié n'existe pas encore ; la sauter avec son motif",
                        passe=p["id"], moyen=p["moyen"],
                        sauter="python3 %s sauter %s %s passe:%s --motif \"<raison>\"" % (
                            SKILL / "scripts" / "upgrade.py", profil["id"], etat["lieu"], p["id"]))
        nom, cle_agent = "passe", "passe_" + p["nature"]
        val = validations()[p["nature"]]
        dossier_apres = chemin(profil, "captures_apres", ctx)
        v.update({"passe_id": p["id"], "passe_nom": p["nom"], "passe_contenu": p["contenu"], "passe_moyen": p["moyen"],
                  "passe_nature": p["nature"], "passe_criteres": bloc_liste(p["criteres"]),
                  "passe_familles": ", ".join(p["familles"]), "validation": val["exigence"],
                  "dossier_apres": str(dossier_apres), "tour": str(etat["tours"].get(p["id"], 0) + 1),
                  "cmd_nouvel_arbre": commande(profil, "nouvel_arbre", ctx),
                  "cmd_chantier_ouvrir": commande(profil, "chantier_ouvrir", ctx, requise=False),
                  "cmd_chantier_clore": commande(profil, "chantier_clore", ctx, requise=False),
                  "cmd_budget_avant": commande(profil, "budget", dict(ctx, etiquette="avant-" + p["id"]), requise=False),
                  "cmd_budget_apres": commande(profil, "budget", dict(ctx, etiquette="apres-" + p["id"]), requise=False),
                  "cmd_valider_jeu": bloc_liste([commande(profil, c, ctx, requise=False) for c in profil.get("controles", [])]),
                  "cmd_integrer": commande(profil, "integrer", ctx),
                  "cmd_publier": commande(profil, "publier", ctx, requise=False),
                  "cmd_capture_apres": commande(profil, val["capture"], ctx),
                  "outils_passe": bloc_liste([commande(profil, c, ctx, requise=False) for c in p.get("outils", [])
                                              if c in profil.get("commandes", {}) and c not in HORS_OUTILS] or ["(voir les guides d'outils ci-dessus)"]),
                  "bots": (validations()["bots"] + " Commande : " + commande(profil, "partie_bots", ctx, requise=False))
                          if p.get("touche_sol") else "Sans objet pour cette passe (ni sol ni collisions).",
                  "retours_juge": bloc_liste(etat["etapes"].get("juge:" + p["id"], {}).get("retours", []))})
    elif etape.startswith("juge:"):
        p = passes[ctx["passe"]]
        nom, cle_agent = "juge", "juge"
        passe_info = etat["etapes"].get("passe:" + p["id"], {}).get("infos", {})
        v.update({"passe_id": p["id"], "passe_nom": p["nom"], "passe_criteres": bloc_liste(p["criteres"]),
                  "dossier_apres": passe_info.get("captures_apres", "(voir le rapport de la passe)"),
                  "rapport_passe": etat["etapes"].get("passe:" + p["id"], {}).get("preuve", ""),
                  "cmd_planches": commande(profil, "planches", dict(ctx, dossier="<dossier>")),
                  "rapport_juge": str(preuve.with_suffix(".md"))})
    else:
        nom, cle_agent = "fin", "juge"
        v.update({"cmd_budget_apres": commande(profil, "budget", dict(ctx, etiquette="fin"), requise=False),
                  "rapport_juge": str(preuve.with_suffix(".md")),
                  "verdicts": bloc_liste([etat["etapes"].get("juge:" + pid, {}).get("preuve", "(sautée)")
                                          for pid in etat["passes"]])})
    corps, version = gabarit(nom)
    agent = agent_de(profil, cle_agent)
    v.update({"agent_type": agent["type"], "modele": agent["modele"], "effort": agent["effort"]})
    try:
        v["commun"] = string.Template(commun).substitute(v).rstrip("\n")
        texte = string.Template(corps).substitute(v)
    except KeyError as exc:
        raise Refus(2, "gabarit : variable non fournie", gabarit=nom, variable=str(exc))
    return {"etape": etape, "gabarit": version, "gabarit_commun": v_commun, "agent": agent, "lot": ctx["lot"],
            "preuve_attendue": str(preuve), "mandat": texte}


# ---------------------------------------------------------------- commandes

def sortie(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    return code


def lire_journal(dossier):
    f = dossier / "journal.jsonl"
    if not f.is_file():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def cmd_doctor(a):
    pannes, notes = [], []
    if sys.version_info < (3, 8):
        pannes.append("Python 3.8 au moins")
    try:
        profil = charger_profil(a.jeu)
    except Refus as r:
        return sortie({"ok": False, "erreur": r.erreur, **r.details}, 3)
    for var in profil["_manquantes"]:
        pannes.append("réglage local absent : %s (local.env du skill)" % var)
    for m in profil["manque"]:
        pannes.append("manque au profil : %s" % m)
    depot = profil.get("depot")
    if depot and not profil["_manquantes"]:
        if not (Path(depot) / ".git").exists():
            pannes.append("dépôt introuvable ou pas un dépôt git : %s" % depot)
        else:
            for rel in [profil.get("norme")] + profil.get("docs", []) + profil.get("outils_fichiers", []):
                if rel and not (Path(depot) / rel).exists():
                    pannes.append("fichier du dépôt absent : %s" % rel)
        if profil.get("arbre_interdit") and os.path.realpath(depot) == os.path.realpath(profil["arbre_interdit"]):
            pannes.append("le dépôt de lecture est l'arbre interdit")
    preuves = profil.get("preuves")
    if preuves and not profil["_manquantes"] and not os.access(preuves, os.W_OK):
        pannes.append("dossier des preuves absent ou non inscriptible : %s" % preuves)
    etat_racine = racine_etat()
    try:
        etat_racine.mkdir(parents=True, exist_ok=True)
    except OSError:
        pannes.append("dossier d'état non inscriptible : %s" % etat_racine)
    # gabarits rendus sur un état fictif, toutes étapes
    if not pannes:
        essai = nouvel_etat(profil, profil.get("lieu_exemple", "JEU/map"), charger_passes(profil))
        accroches = {"passe:" + p["id"] for p in charger_passes(profil) if p.get("accroche")}
        for etape in etapes_de(essai):
            if etape in accroches:
                notes.append("%s : passe d'accroche (skill dédié à venir), se saute avec motif" % etape)
                continue
            try:
                m = rendre_mandat(profil, essai, etape)
                reste = re.findall(r"\$\{?[a-z_]+\}?", m["mandat"])
                if reste:
                    pannes.append("gabarit %s : variables non remplacées %s" % (etape, reste))
            except Refus as r:
                pannes.append("gabarit %s : %s %s" % (etape, r.erreur, r.details))
    for nom in ("git",):
        if subprocess.run(["which", nom], capture_output=True).returncode != 0:
            pannes.append("commande absente : %s" % nom)
    notes.append("dossier d'état : %s" % etat_racine)
    return sortie({"ok": not pannes, "jeu": a.jeu, "version": VERSION, "pannes": pannes, "notes": notes},
                  0 if not pannes else 3)


def cmd_ouvrir(a):
    profil = charger_profil(a.jeu)
    dossier = dossier_etat(profil, a.lieu)
    if (dossier / "etat.json").is_file() and not a.force:
        etat, _ = lire_etat(profil, a.lieu)
        return sortie({"ok": True, "deja_ouvert": True, "etat": resume(etat)})
    passes = charger_passes(profil)
    if a.passes:
        voulues = a.passes.split(",")
        inconnues = [p for p in voulues if p not in {q["id"] for q in passes}]
        if inconnues:
            raise Refus(1, "passes inconnues", inconnues=inconnues, connues=[q["id"] for q in passes])
        passes = [p for p in passes if p["id"] in voulues]
    etat = nouvel_etat(profil, a.lieu, passes, a.pilote)
    ecrire_etat(etat, dossier)
    return sortie({"ok": True, "etat": resume(etat), "dossier": str(dossier)})


def resume(etat):
    return {"jeu": etat["jeu"], "lieu": etat["lieu"], "etape": etape_courante(etat),
            "faites": [e for e in etapes_de(etat) if etat["etapes"].get(e, {}).get("statut") == "fait"],
            "sautees": [e for e in etapes_de(etat) if etat["etapes"].get(e, {}).get("statut") == "saute"],
            "tours": etat["tours"], "fini": etape_courante(etat) is None}


def cmd_etat(a):
    profil = charger_profil(a.jeu)
    etat, dossier = lire_etat(profil, a.lieu, creer=False)
    return sortie({"ok": True, "resume": resume(etat), "etat": etat, "dossier": str(dossier)})


def cmd_suivant(a):
    profil = charger_profil(a.jeu)
    if profil["_manquantes"]:
        raise Refus(2, "réglages locaux absents", manquantes=profil["_manquantes"])
    etat, dossier = lire_etat(profil, a.lieu)
    etape = etape_courante(etat)
    if etape is None:
        return sortie({"ok": True, "fini": True, "resume": resume(etat)})
    if etat["etapes"].get(etape, {}).get("statut") == "bloque":
        raise Refus(14, "étape bloquée : tours de correction épuisés, rendre la main au gérant", etape=etape)
    m = rendre_mandat(profil, etat, etape, a.lot)
    if etape.startswith("passe:"):
        etat["lots"][etape.split(":", 1)[1]] = m["lot"]
    (dossier / "mandats").mkdir(parents=True, exist_ok=True)
    nom = "%02d-%s.md" % (etapes_de(etat).index(etape) + 1, etape.replace(":", "-"))
    (dossier / "mandats" / nom).write_text(m["mandat"], encoding="utf-8")
    etat["etapes"].setdefault(etape, {})["mandat"] = {"fichier": nom, "gabarit": m["gabarit"], "rendu": maintenant()}
    etat["etapes"][etape].setdefault("statut", "a_faire")
    ecrire_etat(etat, dossier)
    m["mandat_fichier"] = str(dossier / "mandats" / nom)
    m["valider"] = "python3 %s valider %s %s %s --preuve %s" % (SKILL / "scripts" / "upgrade.py", a.jeu, a.lieu,
                                                                   etape, m["preuve_attendue"])
    if a.texte:
        print(m["mandat"])
        return 0
    return sortie(dict(ok=True, **m))


def cmd_valider(a):
    profil = charger_profil(a.jeu)
    etat, dossier = lire_etat(profil, a.lieu, creer=False)
    attendue = etape_courante(etat)
    if a.etape != attendue:
        raise Refus(11, "étape hors d'ordre", demandee=a.etape, attendue=attendue,
                    raison="la passe suivante attend le verdict du juge de la précédente" if a.etape.startswith(("passe:", "juge:")) else "")
    ctx = contexte(profil, etat, a.etape)
    fichier = Path(os.path.expanduser(a.preuve)) if a.preuve else preuve_attendue(profil, etat, a.etape, ctx)
    passes = {p["id"]: p for p in charger_passes(profil)}
    e = a.etape
    if e == "dossier":
        infos = preuve_dossier(profil, ctx, fichier)
    elif e == "capture":
        infos = preuve_capture(profil, ctx, fichier)
    elif e == "audit":
        infos = preuve_audit(profil, ctx, fichier)
    elif e == "contre-audit":
        infos = preuve_contre_audit(profil, ctx, fichier)
    elif e == "direction":
        infos = preuve_direction(profil, ctx, fichier)
    elif e.startswith("passe:"):
        infos = preuve_passe(profil, ctx, fichier, etat, passes[ctx["passe"]], lire_journal(dossier))
        etat["lots"][ctx["passe"]] = infos["lot"]
    elif e.startswith("juge:"):
        infos = preuve_juge(profil, ctx, fichier, ctx["passe"])
        if infos["verdict"] == "a_reprendre":
            pid = ctx["passe"]
            etat["tours"][pid] = etat["tours"].get(pid, 0) + 1
            retours = (_json(fichier).get("restes") or [])
            etat["etapes"]["passe:" + pid] = {"statut": "a_faire", "reprise": etat["tours"][pid]}
            etat["etapes"]["juge:" + pid] = {"statut": "a_faire", "retours": retours}
            code = 0
            if etat["tours"][pid] > _seuil(profil, "tours_correction_max", 2):
                etat["etapes"]["passe:" + pid]["statut"] = "bloque"
                code = 14
            etat["historique"].append({"date": maintenant(), "etape": e, "verdict": "a_reprendre", "preuve": str(fichier)})
            ecrire_etat(etat, dossier)
            if code:
                raise Refus(14, "deux tours de correction faits sans acceptation : rendre la main au gérant", passe=pid)
            return sortie({"ok": True, "reprise": True, "passe": pid, "tour": etat["tours"][pid] + 1,
                           "resume": resume(etat)})
    else:
        infos = preuve_fin(profil, ctx, fichier)
    empreinte = hashlib.sha256(fichier.read_bytes()).hexdigest()[:16] if fichier.is_file() else None
    etat["etapes"][e] = dict(etat["etapes"].get(e, {}), statut="fait", preuve=str(fichier), empreinte=empreinte,
                             infos=infos, date=maintenant())
    etat["historique"].append({"date": maintenant(), "etape": e, "preuve": str(fichier)})
    ecrire_etat(etat, dossier)
    return sortie({"ok": True, "valide": e, "infos": infos, "suivante": etape_courante(etat)})


def cmd_sauter(a):
    profil = charger_profil(a.jeu)
    etat, dossier = lire_etat(profil, a.lieu, creer=False)
    if not a.etape.startswith("passe:") or a.etape.split(":", 1)[1] not in etat["passes"]:
        raise Refus(1, "seule une passe de cette map peut être sautée", etape=a.etape)
    if len(a.motif or "") < 20:
        raise Refus(1, "motif de 20 caractères au moins (ce que la norme ou l'audit justifie)")
    pid = a.etape.split(":", 1)[1]
    if etat["etapes"].get("passe:" + pid, {}).get("statut") == "fait":
        raise Refus(11, "passe déjà faite")
    for nom in ("passe:" + pid, "juge:" + pid):
        etat["etapes"][nom] = {"statut": "saute", "motif": a.motif, "date": maintenant()}
    etat["historique"].append({"date": maintenant(), "etape": a.etape, "saute": a.motif})
    ecrire_etat(etat, dossier)
    return sortie({"ok": True, "saute": a.etape, "resume": resume(etat)})


def cmd_journal(a):
    profil = charger_profil(a.jeu)
    etat, dossier = lire_etat(profil, a.lieu, creer=False)
    if not a.outil or not (a.test or a.piege) or not a.resultat:
        raise Refus(1, "au moins un --outil, un --test ou --piege, et --resultat")
    for t in (a.outil or []) + (a.test or []) + (a.piege or []) + [a.resultat]:
        if TIRET_CADRATIN in t:
            raise Refus(1, "tiret cadratin interdit")
    entree = {"date": _dt.date.today().isoformat(), "lot": a.lot, "lieu": a.lieu, "passe": a.passe or "",
              "nature": a.nature or "", "outils": a.outil, "tests": a.test or [], "pieges": a.piege or [],
              "duree_min": a.duree, "modele": a.modele or "", "resultat": a.resultat}
    ligne = json.dumps(entree, ensure_ascii=False) + "\n"
    with open(dossier / "journal.jsonl", "a", encoding="utf-8") as f:
        f.write(ligne)
    cibles = [str(dossier / "journal.jsonl")]
    if profil.get("chemins", {}).get("journal_methode"):
        commun = chemin(profil, "journal_methode", contexte(profil, etat))
        if commun.parent.is_dir():
            with open(commun, "a", encoding="utf-8") as f:
                f.write(ligne)
            cibles.append(str(commun))
    return sortie({"ok": True, "entree": entree, "ecrit_dans": cibles})


def cmd_bilan(a):
    profil = charger_profil(a.jeu)
    racine = racine_etat() / profil["id"]
    lignes = []
    for f in sorted(racine.glob("*/etat.json")):
        etat = json.loads(f.read_text(encoding="utf-8"))
        if a.lieu and etat["lieu"] != a.lieu:
            continue
        journal = lire_journal(f.parent)
        derniere = None
        for nom in etapes_de(etat):
            if nom.startswith(("juge:", "fin")) and etat["etapes"].get(nom, {}).get("statut") == "fait":
                derniere = etat["etapes"][nom]["infos"].get("ensemble_apres", etat["etapes"][nom]["infos"].get("ensemble"))
        lignes.append({"lieu": etat["lieu"], "etape": etape_courante(etat),
                       "passes_jugees": sum(1 for p in etat["passes"] if etat["etapes"].get("juge:" + p, {}).get("statut") == "fait"),
                       "passes": len(etat["passes"]), "note": derniere, "tours": etat["tours"],
                       "minutes": sum(e.get("duree_min") or 0 for e in journal), "entrees_journal": len(journal)})
    ecart = None
    if lignes:
        avance = [l["passes_jugees"] for l in lignes]
        ecart = max(avance) - min(avance)
    return sortie({"ok": True, "jeu": profil["id"], "lieux": lignes, "ecart_de_passes": ecart,
                   "alerte": "écart de plus d'une passe entre lieux (norme : progresser ensemble)" if ecart and ecart > 1 else None})


def analyseur():
    p = argparse.ArgumentParser(prog="upgrade.py", description=__doc__.split("\n")[0])
    s = p.add_subparsers(dest="cmd", required=True)
    d = s.add_parser("doctor"); d.add_argument("jeu")
    o = s.add_parser("ouvrir"); o.add_argument("jeu"); o.add_argument("lieu")
    o.add_argument("--passes", help="liste d'identifiants de passes (défaut : toutes, dans l'ordre de la norme)")
    o.add_argument("--pilote", action="store_true", help="lieu pilote (garde une passe d'avance)")
    o.add_argument("--force", action="store_true", help="réouvre (efface l'état de la map)")
    for nom in ("etat",):
        e = s.add_parser(nom); e.add_argument("jeu"); e.add_argument("lieu")
    n = s.add_parser("suivant"); n.add_argument("jeu"); n.add_argument("lieu")
    n.add_argument("--lot", help="nom du lot de la passe (défaut : mu-<lieu>-<passe>)")
    n.add_argument("--texte", action="store_true", help="imprime seulement le mandat")
    v = s.add_parser("valider"); v.add_argument("jeu"); v.add_argument("lieu"); v.add_argument("etape")
    v.add_argument("--preuve", help="fichier ou dossier de preuve (défaut : chemin attendu du profil)")
    t = s.add_parser("sauter"); t.add_argument("jeu"); t.add_argument("lieu"); t.add_argument("etape")
    t.add_argument("--motif", required=True)
    j = s.add_parser("journal"); j.add_argument("jeu"); j.add_argument("lieu")
    j.add_argument("--lot", required=True); j.add_argument("--passe"); j.add_argument("--nature")
    j.add_argument("--outil", action="append", help="commande exacte (répétable)")
    j.add_argument("--test", action="append", help="ce qui a été vérifié et comment (répétable)")
    j.add_argument("--piege", action="append", help="ce qui a mal tourné et la parade (répétable)")
    j.add_argument("--duree", type=int, help="minutes"); j.add_argument("--modele"); j.add_argument("--resultat")
    b = s.add_parser("bilan"); b.add_argument("jeu"); b.add_argument("--lieu")
    return p


def main(argv=None):
    a = analyseur().parse_args(argv)
    try:
        return {"doctor": cmd_doctor, "ouvrir": cmd_ouvrir, "etat": cmd_etat, "suivant": cmd_suivant,
                "valider": cmd_valider, "sauter": cmd_sauter, "journal": cmd_journal, "bilan": cmd_bilan}[a.cmd](a)
    except Refus as r:
        return sortie({"ok": False, "erreur": r.erreur, **r.details}, r.code)


if __name__ == "__main__":
    sys.exit(main())
