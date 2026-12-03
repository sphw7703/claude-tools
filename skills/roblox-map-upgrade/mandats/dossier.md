<!-- gabarit dossier v1 -->
MANDAT : dossier technique de ${lieu} (${jeu_nom}). Agent conseillé : ${agent_type}, modèle ${modele}, effort ${effort}.

OBJECTIF : écrire comment CHAQUE élément visible et chaque collision de ${lieu} sont fabriqués, pour qu'un directeur artistique
puisse ensuite l'auditer sur captures et décider de la refonte de son habillage. Dire, preuves à l'appui (fichier:ligne), où le
code produit du carré, du plat, des boîtes nues à côté de maillages riches, des abords vides, des fonds de vide pauvres, des petits
objets bricolés.

${commun}

ENTRÉES : les fichiers qui bâtissent le lieu dans ${depot} (fiche et plan de la map, générateurs, modèle, collisions, éléments
mobiles), ses réglages (Config, profil de lumière et de son), les fiches système et d'assets qui le concernent, les retours déjà
signalés (grep du nom de la map dans les docs de retours et de tests du jeu). Un modèle binaire s'inventorie avec un outil du dépôt.

À ÉCRIRE :
1. ${preuve} (150 à 350 lignes) : identité (nom affiché, thème, effectif, tirage, particularité de jeu) ; chaîne de fabrication
   (qui écrit quoi, comment on régénère, ce qui est figé) ; inventaire par famille de la grille (élément, fabrication, dimensions
   en studs, matière, couleur, exemplaires, fichier:ligne ; « boîtes nues » ou « maillage détaillé » sans détour) ; abords et
   horizon ; profondeur et vide (plan de mort, ce que voit celui qui tombe) ; eau et liquides ; éléments qui tuent et mobiles ;
   lumière chiffrée ; son actuel ; collisions et hitbox (écarts probables visible contre solide) ; chiffres mesurables sans Studio ;
   défauts connus ; 5 à 15 pistes de refonte ; 8 à 20 gros plans à capturer.
2. ${gros_plans} : liste JSON d'objets {"element", "motif_nom", "position_locale", "pourquoi"} (8 au moins).

LIMITES : lecture seule sur les dépôts ; tu n'écris que ces deux fichiers ; aucun Studio, aucun Blender, aucun envoi, aucune
intégration. Abandonne un outil de lecture qui dépasse 5 minutes et note-le.
ACCEPTATION : chaque élément cité a son fichier:ligne ; les familles sans objet le disent ; aucun tiret cadratin.
RAPPORT : 15 lignes au plus : chemins écrits, 5 pistes principales, ce qui n'a pas pu être lu. ARRÊT : fichiers écrits ; 60 minutes au plus.
PREUVE ATTENDUE (vérifiée par le skill) : ${preuve} et ${gros_plans}.
