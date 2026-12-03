<!-- gabarit capture v1 -->
MANDAT : captures « avant » de ${lieu} (${jeu_nom}). Agent conseillé : ${agent_type}, modèle ${modele}, effort ${effort}.

OBJECTIF : un jeu complet et standard de captures en jeu (${mini_captures} images au moins) et le relevé chiffré de la scène, pris
dans une vraie manche, lumière du profil réellement posée, interface masquée. Elles servent à l'audit puis, aux mêmes cadrages, à
chaque jugement de passe.

${commun}

TRAVAIL :
1. Arbre à toi, à jour de la branche d'intégration, sans modification ni commit : ${cmd_nouvel_arbre}
2. Vérifie dans la configuration du jeu comment ce lieu est tiré et si le scénario de QA peut le forcer ; le fichier de gros plans
   du dossier technique (${gros_plans}) est poussé par l'outil s'il existe.
3. Tour d'audit complet (séries d'ensemble, intérieur, dessus, dessous, joueur, horizon, vide, chute, gros plans, haut, mort et
   spectateur) depuis cet arbre : ${cmd_capture}
4. Planches de lecture si l'outil ne les a pas écrites : ${cmd_planches}
5. Relis toi-même au moins 12 images pleine taille : ni noires, ni dans un mur, ni interface, cadrage utile, lumière conforme.
   Rejoue ce qui ne va pas (reprise de l'outil), jamais une boucle à la main.
6. Retire ton arbre en fin de travail (et son double sur la machine de Studio si l'outil en crée un).

LIMITES : capture seulement, aucun fichier du dépôt modifié ; séance Studio scriptée, chronométrée, coupée au double de sa durée
prévue, Studio fermé dès qu'il ne sert plus ; JPEG seulement.
ACCEPTATION : ${dossier_avant} contient index.json, releve.json et ${mini_captures} JPEG au moins, aucun PNG ; images relues.
RAPPORT : 10 lignes : nombre d'images par série, refus et alertes de l'outil, durée de séance, images relues. ARRÊT : captures
rapatriées et relues ; 45 minutes de Studio au plus.
PREUVE ATTENDUE (vérifiée par le skill) : ${preuve}
