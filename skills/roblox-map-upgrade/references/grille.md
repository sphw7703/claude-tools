# Grille d'audit et de jugement (roblox-map-upgrade, v1)

Posture : directeur artistique et game designer d'environnements Roblox AAA, ultra exigeant ; barre : une map vendue 5 000 euros.
Pas de constat sans preuve (image et zone, fichier:ligne ou champ du relevé), pas de généralité sans OÙ, QUOI et COMMENT.
La norme du jeu, quand elle existe, l'emporte sur cette grille.

## A. Critères du propriétaire du jeu (notés sur 10, dans cet ordre)
- **A1 Rectiligne et carré** : boîtes, arêtes vives à 90 degrés, murs droits sur la grille, silhouettes rectangulaires, damier.
  Cible : courbes, biseaux, ruptures d'alignement, volumes organiques, silhouettes cassées.
- **A2 Sol plat et rectiligne** hors bâtiment. Cible : relief, pentes, marches, affleurements, bords irréguliers ; la surface de
  jeu ne change que si la règle le permet (sinon ses bords, son épaisseur, ses abords).
- **A3 Contraste de détail** : maillage riche à côté d'une boîte unie. Cible : densité homogène du premier plan à l'horizon.
- **A4 Décors autour** vus du sol et de toutes les caméras (film, spectateur, mort) : ciel nu, bord du monde, décor coupé net.
- **A5 Profondeurs et vide** : ce qu'on voit en regardant en bas, en tombant, au cadre figé de la mort.
- **A6 Petits détails médiocres** : portes, grilles, ventilations, lampes, tuyaux, garde-corps, mobilier, listés un par un.
- **A7 Crédibilité** : objets qui flottent ou s'enfoncent, échelles, matières fausses, structures impossibles, répétitions,
  textures étirées.
Puis : lumière et ensemble, notés aussi.

## B. Familles (séparément, puis ensemble)
Structure et architecture ; sols ; murs et parois ; plafond ou ciel ; abords et horizon ; profondeur et vide ; eau et liquides
(surface, rives, transparence, mouvement, mort lisible) ; éléments qui tuent (lisibilité, télégraphie, zone qui tue = zone vue) ;
éléments de jeu ; accessoires et petits objets (densité, variété, répétition, pose) ; lumière ; effets et vie ; son (ambiance,
sons d'objets, pas, acoustique, musique selon les règles du jeu) ; matières (résolution, pavage, usure) ; hitbox et collisions
(visible contre solide, tir à travers les vides, marche sans accroc) ; technique (scintillement, interpénétrations, coutures,
budget) ; caméras (film, spectateur, mort) ; identité (nom affiché, textes, image de chargement) ; ensemble (composition, point
focal, lecture en 3 secondes, palette, arrivée).

## C. Gravité et forme
- **bloquant** : casse l'immersion ou le jeu à chaque partie ; **majeur** : vu par tout joueur attentif ; **mineur** : finition.
- Constat : identifiant `<cle>-NN`, famille, élément, emplacement, preuve, défaut, cible AAA, moyen (catalogue, Blender,
  matière, lumière, code, collision, son), effort (S 1 h, M 2 h, L 4 h, au-delà découpé).
- Verdict : notes A1 à A7, lumière, ensemble ; refonte `retouche`, `lourde` ou `quasi intégrale`, sans ménagement.

## D. Ce qui ne change pas
Règles des mini-jeux, dimensions d'équilibrage, zones du plan (spawns, caméras de jeu), sauf défaut prouvé ou décision inscrite
par le jeu. Le skill refait l'habillage, le relief, les abords, les profondeurs, la lumière, le son et la finition, pas le jeu.
