# GenAItext : mode d'emploi

GenAItext est un guide du patrimoine marocain. Il raconte l'histoire des lieux, vous aide à choisir,
vérifie une affirmation, prépare une visite et compare deux lieux, en suivant un voyage :
**Tanger → Chefchaouen → Fès → Rabat-Salé → El Jadida → Marrakech**.

## 1. Démarrer

1. La personne qui organise le test lance le guide sur son ordinateur.
2. Ouvrez **http://localhost:8000/** dans votre navigateur (Chrome, Edge ou Firefox).
3. La carte est à **http://localhost:8000/map.html** (lien « Carte » en haut de la page).

La première question prend quelques secondes de plus : le guide se prépare.

## 2. Poser une question

Écrivez votre question dans la case en bas, puis cliquez sur **Envoyer** (ou appuyez sur Entrée ;
Maj + Entrée pour aller à la ligne). Une seule question à la fois.

Sous chaque réponse : l'agent qui a répondu, la ville, et les **sources** (liens à ouvrir pour vérifier).

**Questions de suite.** Le guide se souvient du **lieu** de la dernière réponse (pas de vos phrases) pendant
30 minutes. Après « Raconte-moi Bab Boujloud », vous pouvez demander « Et c'est gratuit ? » sans répéter le
nom. Si vous nommez un autre lieu ou une autre ville, le guide passe à ce lieu. Le bouton
**« Nouvelle conversation »** (en haut) efface la conversation : le guide oublie le lieu précédent.
Recharger la page fait la même chose.

## 3. Les 4 langues

Choisissez **Français, English, Español ou العربية** en haut à droite. L'arabe affiche la page de droite
à gauche. Vous pouvez écrire dans l'une de ces langues : le guide reconnaît la langue de votre question.
Les textes cités du guide restent **en français** (c'est la langue des fiches).

## 4. Ce que chaque type de question vous donne

| Vous demandez… | Exemple | Vous obtenez |
|---|---|---|
| une histoire | « Raconte-moi l'histoire de la médina de Tanger » | un récit en 6 parties, avec ses sources |
| une liste | « Quels lieux voir à Chefchaouen avec des enfants ? » | les lieux de la ville qui correspondent, avec une raison |
| de vérifier une affirmation | « Est-il vrai que la Koutoubia a servi de modèle à d'autres minarets ? » | vrai / faux / légende / débattu / pas dans mes sources, avec les phrases du guide citées |
| un programme | « Que visiter en deux jours à El Jadida ? » | des étapes dans l'ordre du voyage, réparties par jour, avec les infos pratiques citées |
| une comparaison | « Le jardin Majorelle ou la Ménara pour une promenade ? » | les deux lieux côte à côte, textes du guide cités ; c'est vous qui choisissez |
| hors sujet | « Quel temps fait-il à Londres ? » | un message qui rappelle ce que le guide sait faire |

**Continuer le voyage.** Après une histoire, le guide propose la phrase qui mène au lieu suivant et un
bouton **« Continuer le voyage → »**. Le bouton écrit la question suivante dans la case ; elle n'est
envoyée que si vous cliquez sur Envoyer.

## 5. La carte

- Les 42 lieux du guide, une couleur par ville, et la ligne du voyage de Tanger à Marrakech.
- Cliquez sur un point : nom, courte présentation, **« Poser une question »** (ouvre le chat avec une
  question déjà écrite, non envoyée) et **« Prochaine étape »** (déplace la carte vers le lieu suivant).
- À gauche, cliquez sur une ville pour voir ses lieux dans l'ordre du voyage.
- Le bouton en haut à droite de la carte affiche ou cache une ville ou la ligne du voyage.
- La ligne du voyage se dessine ville par ville à l'ouverture (environ 7 secondes) ; **« Revoir le voyage »**
  (à gauche) la redessine. Si votre système demande de réduire les animations, elle s'affiche d'un coup.
- Passez la souris sur un point : nom et courte présentation.
- Trois lieux de Rabat (Chellah, Kasbah des Oudayas, Tour Hassan) ont une **photo** ; son auteur et sa
  licence sont écrits sous la photo dans la fenêtre du lieu.

## 6. Noter une réponse

Sous chaque réponse : cliquez de 1 à 5 étoiles, ajoutez un commentaire si vous voulez, puis
**« Envoyer l'avis »**. Un message « Merci » s'affiche. Vous pouvez changer votre note : la dernière remplace la précédente.

## 7. Ce que le guide ne sait pas faire

- Il ne connaît que **6 villes et 42 lieux**. Pour un autre lieu, il le dit au lieu d'inventer.
- Il n'a **pas de prix ni d'horaires en temps réel** : ce sont ceux des fiches, avec leur date de
  vérification. **Vérifiez sur place** avant de vous déplacer.
- Il compare **deux lieux** à la fois, pas deux villes.
- Sa mémoire est courte : seulement le lieu de la **dernière** réponse, pendant 30 minutes. Il ne comprend
  pas « l'autre » ou « le premier ». Si le guide redémarre, il oublie tout.
- La carte a besoin d'Internet.

## 8. Vie privée : ce qui est enregistré

- **Vos questions** sont enregistrées sur l'ordinateur qui fait tourner le guide (journal d'analyse du
  routage), sans les réponses. Elles ne sont envoyées qu'au service d'IA qui produit les réponses (Groq).
- **Vos notes** : un numéro au hasard, l'agent, la ville, la note et votre commentaire. **Pas** le texte
  de la question, **pas** votre adresse IP, pas de nom ni de compte.
- **La mémoire de conversation** garde seulement, dans la mémoire du programme (aucun fichier) : la ville,
  le lieu, l'agent et la langue de la dernière réponse, 30 minutes au plus. Le journal garde un code
  dérivé du numéro de conversation, jamais le numéro lui-même.
- N'écrivez pas d'informations personnelles dans vos questions ou commentaires.
