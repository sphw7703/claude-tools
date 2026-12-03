<!-- gabarit passe v1 -->
MANDAT : passe ${passe_id} « ${passe_nom} » sur ${lieu} (${jeu_nom}), lot ${lot}, tour ${tour}. Agent conseillé : ${agent_type},
modèle ${modele}, effort ${effort}.

OBJECTIF : ${passe_contenu}
Moyen principal : ${passe_moyen}
Familles de la grille visées : ${passe_familles}

${commun}

ENTRÉES : direction et rattachement des constats : ${direction} (ne traite que les constats rattachés à ${passe_id}) ; audit et
contre-audit : ${audit} ; captures d'avant : ${dossier_avant}.
Retours du juge au tour précédent (à traiter d'abord s'il y en a) :
${retours_juge}

LISTE DE CONTRÔLE :
1. Arbre propre : ${cmd_nouvel_arbre}
   Chantier : ${cmd_chantier_ouvrir}
2. Mesure de budget avant si la passe ajoute de la géométrie : ${cmd_budget_avant}
3. Travail par recette des guides d'outils ; aucune coordonnée à la main là où une règle de pose suffit ; tout chiffre en Config,
   commenté ; réglage Actif pour revenir en arrière. Outils de cette passe :
${outils_passe}
4. Tests de la logique ajoutée ; contrôles du jeu verts :
${cmd_valider_jeu}
5. Partie avec bots : ${bots}
6. Assets : fiche QA, droits, garde d'envoi, image d'essai ; tout objet sur mesure au catalogue avec ses sous-composants.
7. Intégration et publication : ${cmd_integrer}
   ${cmd_publier}
8. Validation de cette nature (${passe_nature}) : ${validation}
   Captures d'après aux mêmes cadrages, dans ${dossier_apres} : ${cmd_capture_apres}
9. Mesure après, plafonds du jeu relevés avec la mesure en commentaire : ${cmd_budget_apres}
10. Disque : intermédiaires supprimés, arbre intégré retiré ; ${cmd_chantier_clore}

CRITÈRES DE LA PASSE (le juge les vérifiera sur captures) :
${passe_criteres}

À ÉCRIRE, en plus du code intégré : le rapport de lot ${preuve}, JSON :
{"lot": "${lot}", "commit": "<sha intégré sur la branche d'intégration>", "captures_apres": "${dossier_apres}",
 "constats": ["<identifiants traités>"], "restes": ["<constats reportés et pourquoi>"], "planches": "<dossier de planches Blender, kit seulement>",
 "partie_bots": "<journal ou captures de la partie avec bots, passes qui touchent sol ou collisions>", "mesures": {}}
Puis l'entrée du journal de méthode (cadre commun) : le skill refuse la passe sans elle.

LIMITES : seulement les constats rattachés à ${passe_id} ; jamais la jouabilité ; deux tours de correction au plus.
ACCEPTATION : commit sur la branche d'intégration, place de test publiée, captures d'après relues (planches avant et après côte à
côte), contrôles verts, journal écrit.
RAPPORT : 15 lignes : commit, constats traités et restants, mesures avant et après, images relues, disque écrit et rendu.
ARRÊT : acceptation tenue, ou budget du lot (S 1 h, M 2 h, L 4 h) au double : arrêt et compte rendu.
PREUVE ATTENDUE (vérifiée par le skill) : ${preuve}
