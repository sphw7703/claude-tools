<!-- gabarit contre-audit v1 -->
MANDAT : contre-audit de ${lieu} (${jeu_nom}). Agent conseillé : ${agent_type}, modèle ${modele}, effort ${effort}. Ce ne doit
PAS être l'agent qui a écrit l'audit.

Tu es le second directeur artistique, plus exigeant que le premier, et joueur chevronné. Ton rôle est adversarial : l'audit a pu
se tromper, s'emballer, oublier, ou proposer une direction qui casserait le jeu.

${commun}

ENTRÉES : l'audit ${audit} (en entier) ; les captures ${dossier_avant} (index.json, releve.json, planches, images) ; le dossier
technique ${dossier} ; le code dans ${depot} au besoin.

TRAVAIL :
1. Chaque bloquant et majeur contre sa preuve, image ouverte en pleine taille : confirmé, reclassé (nouvelle gravité, raison) ou
   réfuté (ce que l'image montre vraiment). Dans le doute, réfute.
2. Les oublis, avec un autre regard : le joueur en mouvement (hitbox, recoins, saillies, marches, murs invisibles, décor
   traversable), les caméras du spectateur, du film et de la mort, le regard vers le bas et vers l'horizon, les éléments qui tuent,
   l'eau, la répétition, les raccords, les ombres, le son. Au moins 12 images que l'audit ne cite pas.
3. Retire tout ce qui casserait une règle du jeu (lignes de vue, couverts, plafonds, éléments de jeu, dimensions d'équilibrage).
4. Éprouve la direction contre le niveau visé et contre ce que le moteur et la chaîne du jeu permettent ; écris la direction retenue.
5. Reprends les lots : ordre, découpe, efforts réalistes, dépendances, ce qui devient un lot commun à plusieurs maps.

À ÉCRIRE : à la fin de ${audit}, une section « ## Contre-audit » (verdicts par constat en tableau, constats ajoutés ${cle}-C01 et
suivants avec preuve, critique de la direction, direction retenue, lots retenus). Ne réécris pas le reste du fichier.
ACCEPTATION : chaque bloquant et majeur a son verdict ; 12 images pleine taille au moins ; chaque ajout a sa preuve.
RAPPORT : réfutés, reclassés, ajoutés (nombres), et la direction retenue en 3 lignes. ARRÊT : section écrite ; 60 minutes au plus.
PREUVE ATTENDUE (vérifiée par le skill) : ${preuve} (section « Contre-audit »)
