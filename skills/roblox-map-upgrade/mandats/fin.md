<!-- gabarit fin v1 -->
MANDAT : jugement final de ${lieu} (${jeu_nom}) contre les critères d'une map finie. Agent conseillé : ${agent_type}, modèle
${modele}, effort ${effort}. Tu ne dois avoir fait aucune passe de ce lieu.

${commun}

ENTRÉES : la norme (§ critères d'une map finie) ; captures d'avant ${dossier_avant} ; les dernières captures d'après ; les
verdicts des passes :
${verdicts}
Mesure finale : ${cmd_budget_apres}

TRAVAIL : jugement sur la grille comme un juge de passe, puis chaque critère chiffré de la norme : grille (0 bloquant, 0 majeur
ouverts, note d'ensemble et critères A aux seuils du profil ${seuils}), images par seconde, triangles, Terrain, horizon, mort et
vide, lumière, collisions, catalogue, caméras du film, du spectateur et de la mort recadrées et jugées, identité (nom affiché,
textes des langues du jeu, image de chargement par vraie capture), temps de chargement mesuré et consigné (sans plafond : la
qualité prime). Les paliers mobile relèvent d'un skill à venir et ne bloquent pas cette fin.

À ÉCRIRE :
1. ${rapport_juge} : un tableau critère par critère (seuil, mesure, preuve), puis ce qui reste s'il y en a.
2. ${preuve}, JSON :
{"juge": "<ton nom d'agent>", "modele": "${modele}", "a_fait_la_passe": false, "rapport": "${rapport_juge}",
 "notes": {"A1": 0, "A2": 0, "A3": 0, "A4": 0, "A5": 0, "A6": 0, "A7": 0, "ensemble": 0},
 "bloquants_ouverts": 0, "majeurs_ouverts": 0,
 "mesures": {"fps": 0, "triangles": 0, "terrain_mo": 0, "chargement_s": 0},
 "cameras_jugees": true, "identite": {"nom": true, "textes_langues": true, "image_chargement": true}}
Le skill refuse la fin sous les seuils (code 12) : les écarts deviennent des lots de la passe concernée.

LIMITES : tu n'écris que ces deux fichiers. RAPPORT : verdict, écarts. ARRÊT : fichiers écrits ; 45 minutes au plus.
PREUVE ATTENDUE (vérifiée par le skill) : ${preuve}
