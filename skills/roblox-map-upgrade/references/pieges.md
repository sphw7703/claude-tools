# Pièges connus (rencontrés et chiffrés en campagne, 2026-12-03)

Valables pour tout jeu Roblox ; la norme du jeu ajoute les siens. À enrichir à chaque lot par le journal de méthode.

## Terrain et eau
1. La surface d'un solide écrit en fraction remplie est 2 studs plus haut : écrire la hauteur voulue moins 2 ; l'eau (canal
   liquide) n'a pas ce décalage.
2. Après une grosse écriture, le client rend une à deux minutes un terrain grossier : ne rien capturer ni mesurer avant.
3. Le détail du Terrain suit le personnage, pas la caméra : une caméra de film ou de spectateur loin du joueur voit des facettes.
4. Eau, `SetMaterialColor` et variantes de matière du Terrain sont globales chez un client : les régler par client selon l'arène.
5. Tout ce qui longe un rivage déformé se pose par lecture du champ, jamais par coordonnée.
6. Une coque de rampe invisible garde sa collision dans le talus si on l'ignore comme « transparente ».
7. Eau de Terrain seulement là où l'on nage par règle : là où l'on tombe ou meurt, liquide maillé (sinon le corps nage et la
   règle de mort change).

## Lumière et rendu
8. Brightness, exposition, seuil de Bloom et brume élevés ensemble : image brûlée et laiteuse ; viser une luminance sous 0,95.
9. Profondeur de champ : toute vue d'ensemble devient laiteuse ; seulement pour une caméra fixe de menu.
10. Ombres globales dans un tube ou un puits fermé : écran noir ; ombres par monde.
11. Un outil qui pose `CastShadow` faux sur tout : rallumer sur les volumes porteurs.
12. Une dalle SmoothPlastic devient une dominante saturée sous un nouveau profil : la remplacer, pas la reteinter.

## Couleurs et contenus refusés
13. Teintes lues comme du sang (ambre chaud sur pierre, sirop rose saturé, étoffe rouge à grain) : garde de teinte mesurée après
    cuisson. Feutre vert sur une table : casino. Tissu à grain sur un tapis : toison.

## Catalogue et Studio
14. Assets du magasin : scripts, sons et interfaces cachés ; compter les `LuaSourceContainer` après insertion ; triangles mesurés
    par différence de `Stats.SceneTriangleCount`, caméra posée et fenêtre rendue.
15. Fenêtre Studio en arrière-plan bridée à 15 images par seconde ; 60 est le plafond de l'écran, pas une marge.
16. Générateurs natifs de Studio : qualité de maquette et images créées sur le compte hors garde d'envoi ; interdits.
17. Décors bâtis par code souvent sans requête (`CanQuery` faux) : invisibles aux rayons, à tester par leur boîte.
18. Un pack du magasin non pris à l'inventaire du compte se refuse au téléchargement (403).

## Blender et import
19. Un seul passage par la file Blender du jeu ; Cycles CPU seulement sans écran (Workbench et EEVEE rendent noir).
20. L'import Open Cloud tourne un GLB d'un demi-tour autour de Y ; normales en Y+.
21. Deux profils de même épaisseur qui se croisent scintillent : la pièce rapportée 0,03 stud plus mince.
22. Modules bâtis au même pivot qui s'occultent à la cuisson : faces à moitié noires ; cuire pièce par pièce.
23. `MeshPart.Material` reste SmoothPlastic sous une `SurfaceAppearance` : régler la matière à la pose (bruits de pas).
24. Un objet de kit posé sans collision : la collision fidèle à la forme est fournie par le lot qui pose, jamais une boîte
    englobante pour un objet ajouré.

## Conduite
25. Une fabrication lancée depuis un arbre que l'intégration retire perd ses scripts : garder l'arbre jusqu'à la fin du travail.
26. Un test rouge d'une autre session bloque l'intégration : le prouver antérieur au lot avant de le contourner, jamais en force.
27. Rien n'est « vu » tant que ce n'est pas vu dans le moteur : un rendu Blender ne prouve ni l'échelle ni le sens ni la collision.
