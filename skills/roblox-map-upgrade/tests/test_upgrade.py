"""Tests de roblox-map-upgrade, sans Studio ni Blender : machine d'état, refus, gabarits rendus, doctor."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import upgrade  # noqa: E402

LIEU = "QUAKE/essai_map"
CLE = "QUAKE__essai_map"


def lancer(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = upgrade.main(list(args))
    texte = out.getvalue()
    try:
        return code, json.loads(texte)
    except ValueError:
        return code, texte


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd)] + list(args), check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.depot, self.preuves, self.etat = t / "depot", t / "preuves", t / "etat"
        origine = t / "origine.git"
        subprocess.run(["git", "init", "-q", "--bare", str(origine)], check=True)
        subprocess.run(["git", "clone", "-q", str(origine), str(self.depot)], check=True, capture_output=True)
        git(self.depot, "config", "user.email", "essai")
        git(self.depot, "config", "user.name", "test")
        profil = json.loads((SKILL / "config/profils/sheep-games.json").read_text(encoding="utf-8"))
        for rel in [profil["norme"]] + profil["docs"] + profil["outils_fichiers"]:
            f = self.depot / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x\n", encoding="utf-8")
        git(self.depot, "checkout", "-q", "-b", "develop")
        git(self.depot, "add", "-A")
        git(self.depot, "commit", "-q", "-m", "init")
        git(self.depot, "push", "-q", "origin", "develop")
        self.sha_integre = subprocess.run(["git", "-C", str(self.depot), "rev-parse", "HEAD"], capture_output=True,
                                          text=True).stdout.strip()
        git(self.depot, "commit", "-q", "--allow-empty", "-m", "local seulement")
        self.sha_local = subprocess.run(["git", "-C", str(self.depot), "rev-parse", "HEAD"], capture_output=True,
                                        text=True).stdout.strip()
        for d in ("dossiers", "captures", "audits", "captures-apres"):
            (self.preuves / d).mkdir(parents=True)
        self.env = {"MAP_UPGRADE_STATE": str(self.etat), "SHEEP_GAMES_DEPOT_LECTURE": str(self.depot),
                    "SHEEP_GAMES_ARBRE_PARTAGE": str(t / "partage"), "SHEEP_GAMES_ARBRES": str(t / "arbres"),
                    "SHEEP_GAMES_ARBRES_MAC": "~/arbres", "SHEEP_GAMES_PREUVES": str(self.preuves)}
        self.ancien = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)

    def tearDown(self):
        for k, v in self.ancien.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    # ---- fabrique de preuves
    def dossier(self, lignes=100):
        (self.preuves / "dossiers" / (CLE + ".md")).write_text("ligne\n" * lignes, encoding="utf-8")
        gp = [{"element": "porte %d" % i, "motif_nom": "Porte", "position_locale": [0, 0, 0], "pourquoi": "x"} for i in range(8)]
        (self.preuves / "dossiers" / (CLE + ".gros-plans.json")).write_text(json.dumps(gp), encoding="utf-8")

    def images(self, dossier, n):
        dossier.mkdir(parents=True, exist_ok=True)
        for i in range(n):
            (dossier / ("ens-%02d.jpg" % i)).write_bytes(b"\xff\xd8")
        return dossier

    def capture(self, n=60):
        d = self.images(self.preuves / "captures" / CLE, n)
        (d / "index.json").write_text("{}", encoding="utf-8")
        (d / "releve.json").write_text("{}", encoding="utf-8")
        return d

    def audit(self):
        corps = ["## 1. Verdict", "bloquant"] + ["| %s-%02d | majeur |" % (CLE, i) for i in range(1, 30)]
        corps += ["ligne"] * 100 + ["## Contre-audit"] + ["verdict"] * 25
        (self.preuves / "audits" / (CLE + ".md")).write_text("\n".join(corps) + "\n", encoding="utf-8")

    def direction(self):
        (self.preuves / "audits" / (CLE + ".direction.md")).write_text(
            "Concept\nPalette\nHeure et soleil\nMatière\nKit\nCaméra\nPasse p1\n", encoding="utf-8")

    def jusqua_passes(self):
        self.dossier(); self.capture(); self.audit(); self.direction()
        for e in ("dossier", "capture", "audit", "contre-audit", "direction"):
            self.assertEqual(lancer("suivant", "sheep-games", LIEU)[0], 0)
            code, r = lancer("valider", "sheep-games", LIEU, e)
            self.assertEqual(code, 0, r)

    def rapport_passe(self, passe, sha, lot, n=60, **extra):
        apres = self.images(self.preuves / "captures-apres" / lot / CLE, n)
        r = dict({"lot": lot, "commit": sha, "captures_apres": str(apres), "constats": ["%s-01" % CLE]}, **extra)
        f = self.etat / "sheep-games" / CLE / ("passe-%s.json" % passe)
        f.write_text(json.dumps(r), encoding="utf-8")
        return f

    def journal(self, lot):
        return lancer("journal", "sheep-games", LIEU, "--lot", lot, "--outil", "python3 tools/x.py", "--test", "vu",
                      "--resultat", "ok", "--duree", "30")

    def verdict(self, passe, verdict="accepte", modele="opus", **extra):
        rapport = self.preuves / "audits" / ("%s.juge-%s.md" % (CLE, passe))
        rapport.write_text("rapport\n", encoding="utf-8")
        notes = {c: 8 for c in upgrade.CRITERES_A}
        notes["ensemble"] = 8
        v = dict({"passe": passe, "juge": "j", "modele": modele, "a_fait_la_passe": False, "rapport": str(rapport),
                  "notes_avant": notes, "notes_apres": notes, "regressions": [], "restes": ["reste 1"],
                  "verdict": verdict}, **extra)
        f = self.preuves / "audits" / ("%s.juge-%s.json" % (CLE, passe))
        f.write_text(json.dumps(v), encoding="utf-8")
        return f


class TestDoctor(Base):
    def test_doctor_vert(self):
        code, r = lancer("doctor", "sheep-games")
        self.assertEqual(code, 0, r)
        self.assertTrue(r["ok"])

    def test_doctor_rouge_si_fichier_absent(self):
        (self.depot / "tools/mesure_budget.py").unlink()
        code, r = lancer("doctor", "sheep-games")
        self.assertEqual(code, 3)
        self.assertTrue(any("mesure_budget" in p for p in r["pannes"]))

    def test_doctor_zreaper_squelette_liste_ce_qui_manque(self):
        code, r = lancer("doctor", "zreaper")
        self.assertEqual(code, 3)
        self.assertTrue(any("socle commun" in p for p in r["pannes"]))

    def test_profil_inconnu(self):
        self.assertEqual(lancer("doctor", "inconnu")[0], 3)


class TestOrdreEtPreuves(Base):
    def test_ordre_refuse(self):
        lancer("suivant", "sheep-games", LIEU)
        code, r = lancer("valider", "sheep-games", LIEU, "capture")
        self.assertEqual(code, 11)
        self.assertEqual(r["attendue"], "dossier")

    def test_dossier_court_refuse(self):
        self.dossier(lignes=10)
        lancer("suivant", "sheep-games", LIEU)
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "dossier")[0], 10)

    def test_tiret_cadratin_refuse(self):
        self.dossier()
        f = self.preuves / "dossiers" / (CLE + ".md")
        f.write_text(f.read_text(encoding="utf-8") + "a \u2014 b\n", encoding="utf-8")
        lancer("suivant", "sheep-games", LIEU)
        code, r = lancer("valider", "sheep-games", LIEU, "dossier")
        self.assertEqual(code, 10)
        self.assertIn("cadratin", r["erreur"])

    def test_capture_png_et_trop_peu(self):
        self.dossier()
        lancer("suivant", "sheep-games", LIEU)
        lancer("valider", "sheep-games", LIEU, "dossier")
        d = self.capture(n=10)
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "capture")[0], 10)
        self.capture(n=60)
        (d / "brut.png").write_bytes(b"x")
        code, r = lancer("valider", "sheep-games", LIEU, "capture")
        self.assertEqual(code, 10)
        self.assertIn("PNG", r["erreur"])

    def test_lieu_mal_ecrit(self):
        self.assertEqual(lancer("suivant", "sheep-games", "quake nef")[0], 1)


class TestPasses(Base):
    def test_passe_journal_integration_puis_juge(self):
        self.jusqua_passes()
        code, m = lancer("suivant", "sheep-games", LIEU)
        self.assertEqual(m["etape"], "passe:p1")
        lot = m["lot"]
        self.rapport_passe("p1", self.sha_integre, lot, n=12)
        code, r = lancer("valider", "sheep-games", LIEU, "passe:p1")
        self.assertEqual(code, 10)
        self.assertIn("journal", r["erreur"])
        self.assertEqual(self.journal(lot)[0], 0)
        self.rapport_passe("p1", self.sha_local, lot, n=12)
        code, r = lancer("valider", "sheep-games", LIEU, "passe:p1")
        self.assertEqual(code, 10)
        self.assertIn("intégration", r["erreur"])
        self.rapport_passe("p1", self.sha_integre, lot, n=12)
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "passe:p1")[0], 0)
        # la passe suivante attend le juge
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "passe:p2")[0], 11)
        self.verdict("p1", modele="sonnet")
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "juge:p1")[0], 10)
        self.verdict("p1")
        code, r = lancer("valider", "sheep-games", LIEU, "juge:p1")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["suivante"], "passe:p2")

    def test_passe_sol_exige_bots_et_tour_complet(self):
        self.jusqua_passes()
        lancer("sauter", "sheep-games", LIEU, "passe:p1", "--motif", "lumière déjà refaite par un lot commun prouvé")
        code, m = lancer("suivant", "sheep-games", LIEU)
        self.assertEqual(m["etape"], "passe:p2")
        self.assertIn("Partie avec bots", m["mandat"])
        lot = m["lot"]
        self.journal(lot)
        self.rapport_passe("p2", self.sha_integre, lot, n=12)
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "passe:p2")[0], 10)   # tour complet exigé
        self.rapport_passe("p2", self.sha_integre, lot, n=60)
        code, r = lancer("valider", "sheep-games", LIEU, "passe:p2")
        self.assertEqual(code, 10)
        self.assertIn("bots", r["erreur"])
        bots = self.etat / "bots.txt"
        bots.write_text("manche finie\n", encoding="utf-8")
        self.rapport_passe("p2", self.sha_integre, lot, n=60, partie_bots=str(bots))
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "passe:p2")[0], 0)

    def test_deux_tours_puis_main_rendue(self):
        self.jusqua_passes()
        for tour in range(3):
            code, m = lancer("suivant", "sheep-games", LIEU)
            self.assertEqual(m["etape"], "passe:p1")
            self.journal(m["lot"])
            self.rapport_passe("p1", self.sha_integre, m["lot"], n=12)
            self.assertEqual(lancer("valider", "sheep-games", LIEU, "passe:p1")[0], 0)
            self.verdict("p1", verdict="a_reprendre")
            code, r = lancer("valider", "sheep-games", LIEU, "juge:p1")
            if tour < 2:
                self.assertEqual(code, 0, r)
                self.assertTrue(r["reprise"])
            else:
                self.assertEqual(code, 14)
        self.assertEqual(lancer("suivant", "sheep-games", LIEU)[0], 14)

    def test_retours_du_juge_dans_le_mandat_de_reprise(self):
        self.jusqua_passes()
        code, m = lancer("suivant", "sheep-games", LIEU)
        self.journal(m["lot"])
        self.rapport_passe("p1", self.sha_integre, m["lot"], n=12)
        lancer("valider", "sheep-games", LIEU, "passe:p1")
        self.verdict("p1", verdict="a_reprendre")
        lancer("valider", "sheep-games", LIEU, "juge:p1")
        code, m = lancer("suivant", "sheep-games", LIEU)
        self.assertIn("reste 1", m["mandat"])
        self.assertIn("tour 2", m["mandat"])

    def test_sauter_exige_un_motif(self):
        self.jusqua_passes()
        self.assertEqual(lancer("sauter", "sheep-games", LIEU, "passe:p3", "--motif", "court")[0], 1)
        self.assertEqual(lancer("sauter", "sheep-games", LIEU, "dossier", "--motif", "x" * 30)[0], 1)

    def test_accroche_mobile_et_fin(self):
        self.jusqua_passes()
        for p in ("p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8"):
            lancer("sauter", "sheep-games", LIEU, "passe:" + p, "--motif", "essai de la machine d'état, sans objet")
        code, r = lancer("suivant", "sheep-games", LIEU)
        self.assertEqual(code, 13)
        self.assertIn("sauter", r)
        lancer("sauter", "sheep-games", LIEU, "passe:p9", "--motif", "skill mobile pas encore écrit (accroche)")
        code, m = lancer("suivant", "sheep-games", LIEU)
        self.assertEqual(m["etape"], "fin")
        rapport = self.preuves / "audits" / (CLE + ".fin.md")
        rapport.write_text("fin\n", encoding="utf-8")
        notes = {c: 8 for c in upgrade.CRITERES_A}
        notes["ensemble"] = 8
        fin = {"juge": "j", "modele": "opus", "a_fait_la_passe": False, "rapport": str(rapport), "notes": dict(notes, A3=6),
               "bloquants_ouverts": 0, "majeurs_ouverts": 0, "mesures": {"fps": 60, "triangles": 900000, "terrain_mo": 80},
               "cameras_jugees": True, "identite": {"nom": True, "textes_langues": True, "image_chargement": True}}
        f = self.preuves / "audits" / (CLE + ".fin.json")
        f.write_text(json.dumps(fin), encoding="utf-8")
        code, r = lancer("valider", "sheep-games", LIEU, "fin")
        self.assertEqual(code, 12)
        self.assertTrue(any("A3" in e for e in r["ecarts"]))
        self.assertTrue(any("chargement" in e for e in r["ecarts"]))
        fin["notes"] = notes
        fin["mesures"]["chargement_s"] = 14.5
        f.write_text(json.dumps(fin), encoding="utf-8")
        self.assertEqual(lancer("valider", "sheep-games", LIEU, "fin")[0], 0)
        code, r = lancer("suivant", "sheep-games", LIEU)
        self.assertTrue(r["fini"])
        code, b = lancer("bilan", "sheep-games")
        self.assertEqual(b["lieux"][0]["note"], 8)


class TestGabarits(Base):
    def test_toutes_les_etapes_rendent_un_mandat_complet(self):
        profil = upgrade.charger_profil("sheep-games")
        etat = upgrade.nouvel_etat(profil, LIEU, upgrade.charger_passes(profil))
        for etape in upgrade.etapes_de(etat):
            if etape == "passe:p9":
                continue
            m = upgrade.rendre_mandat(profil, etat, etape)
            texte = m["mandat"]
            self.assertFalse(re.search(r"\$\{?[a-z_]+\}?", texte), (etape, re.findall(r"\$\{?[a-z_]+\}?", texte)))
            self.assertNotIn("\u2014", texte)
            for bloc in ("MANDAT", "CADRE COMMUN", "RAPPORT", "ARRÊT", "PREUVE ATTENDUE"):
                self.assertIn(bloc, texte, (etape, bloc))
            self.assertIn(m["agent"]["modele"], texte)
            if etape.startswith(("juge:", "audit", "contre-audit")) or etape == "fin":
                self.assertIn(m["agent"]["modele"], ("opus", "fable"))

    def test_gabarits_versionnes(self):
        for f in (SKILL / "mandats").glob("*.md"):
            self.assertRegex(f.read_text(encoding="utf-8").splitlines()[0], r"^<!-- gabarit \S+ v\d+ -->$", f.name)

    def test_aucun_chemin_personnel_ni_cadratin_dans_les_fichiers_versionnes(self):
        for f in SKILL.rglob("*"):
            if f.is_file() and f.name != "local.env" and "__pycache__" not in f.parts:
                texte = f.read_text(encoding="utf-8", errors="replace")
                self.assertNotRegex(texte, r"/(home|Users)/[a-z]", f.name)
                self.assertNotIn("\u2014", texte, f.name)

    def test_passes_coherentes(self):
        passes = upgrade.charger_passes(upgrade.charger_profil("sheep-games"))
        natures = upgrade.validations()
        for p in passes:
            self.assertIn(p["nature"], natures)
            self.assertTrue(p["criteres"] or p.get("accroche"))
        self.assertEqual(passes[-1]["id"], "p9")
        self.assertTrue(passes[-1].get("accroche"))


if __name__ == "__main__":
    unittest.main()
