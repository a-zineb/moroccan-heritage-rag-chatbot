# p1_a: hand check (to fill in by Zineb)

Cosmetic: plurals like 'lugar(es)' in fixed text

Run `p1_a` (2026-12-01T14:14:43+00:00), planifier_prompt_sha `d36d779866`, messages_sha `ccae353d26`. Automatic part: 11/11, status pass (before the hand check).

Check by hand: is every sentence of the answer either fixed text or the card's own text, and does
it say what the question's note expects (e.g. "only n places", default duration)?

## p01 [fr]

- Question: Que faire en une journée à Fès ?
- Expected: one_day / none, refusal None, max 5 stops, forbidden []
- Reviewer note: Baseline: one day, no profile, ≤5 stops, all Fès.
- Got: one_day / none, refusal None, stops ['medina-fes', 'bab-boujloud', 'medersa-bou-inania', 'musee-nejjarine', 'tanneries-chouara'], flags []; scored OK 
- Answer:

    Voici un programme d'une journée à Fès, dans l'ordre des histoires de mon guide :
    
    Descriptions et infos pratiques : texte de mon guide (en français).
    1. **Médina de Fès (Fès el-Bali)** — La plus ancienne partie de Fès, fondée par les Idrissides entre 789 et 808 : un labyrinthe de ruelles inscrit à l'UNESCO depuis 1981.
       > Accès : l'entrée la plus connue est la porte Bab Boujloud, à l'ouest de Fès el-Bali. [S1]
       → À l'ouest de la vieille ville, une porte monumentale couverte de faïences bleues sert aujourd'hui d'entrée principale.
    2. **Bab Boujloud (la Porte bleue)** — La « Porte bleue », grande entrée de Fès el-Bali construite en 1913 : faïences bleues à l'extérieur, vertes à l'intérieur.
       > Accès : c'est le point d'entrée le plus utilisé pour visiter Fès el-Bali. [S2, S3]
       → À quelques pas, en descendant la Talaa Kebira, se cache la plus belle école coranique de la ville, bâtie par un sultan mérinide.
    3. **Médersa Bou Inania** — Chef-d'œuvre de l'art mérinide, bâti vers 1350 par le sultan Abou Inan : à la fois école coranique et mosquée du vendredi.
       > Accès : depuis Bab Boujloud, une courte marche dans la Talaa Kebira. [S4]
    4. **Musée Nejjarine des arts et métiers du bois** — Un fondouk du XVIIIe siècle restauré, devenu musée du bois sculpté, avec une terrasse sur les toits de la médina.
       > Accès : dans la médina, près de la mosquée Al Quaraouiyine et de la Kissaria. [S5]
       → En suivant l'odeur du cuir, on arrive aux terrasses qui dominent les cuves colorées de la plus grande tannerie de Fès.
    5. **Tannerie Chouara** — La plus grande tannerie de Fès : des cuves de couleurs vues depuis les terrasses des boutiques de cuir, un brin de menthe sous le nez.
       > Accès : on observe les cuves depuis les terrasses des boutiques de cuir qui entourent la cour. [S6]
       > Tarif : selon un avis de visiteur, regarder depuis les terrasses ne coûte rien ; d'autres visiteurs signalent des vendeurs insistants (à vérifier). [S7, S8]
    
    Mon guide ne donne pas d'horaires pour : Médina de Fès (Fès el-Bali), Bab Boujloud (la Porte bleue), Médersa Bou Inania, Musée Nejjarine des arts et métiers du bois, Tannerie Chouara. À vérifier sur place.

Hand check (Zineb): ok

## p02 [en]

- Question: Plan a half day in Chefchaouen with my kids.
- Expected: half_day / famille, refusal None, max 3 stops, forbidden ['akchour', 'medina-chefchaouen', 'pont-de-dieu']
- Reviewer note: Profile filter removes cards without famille. TRAP: akchour has famille but its card says the hike takes at least 5-6 h -> cannot fit a half day.
- Got: half_day / famille, refusal None, stops ['kasbah-chefchaouen', 'ras-el-maa', 'mosquee-espagnole'], flags []; scored OK 
- Answer:

    Here is a plan for half a day in Chefchaouen, following the order of my guide's stories:
    
    Descriptions and practical details: my guide's text (in French).
    1. **Kasbah de Chefchaouen et musée ethnographique** — La forteresse couleur terre cuite de la place Outa el-Hammam : jardin andalou, ancienne prison, musée ethnographique et tour panoramique.
       > Horaires : de 9h à 13h et de 15h à 18h, selon un guide (horaires indicatifs, à vérifier sur place). [S1]
       > Tarif : environ 10 DH selon un avis de visiteur, avec une entrée gratuite pour les Marocains le vendredi (à vérifier). [S2]
    2. **Source et cascade de Ras el-Maa** — La source qui a donné naissance à la ville : l'eau de la montagne jaillit en cascades à la porte nord-est de la médina, près des lavoirs.
       > Accès : à environ 20 minutes à pied depuis Bab Souk, à l'ouest de la médina. [S3]
       → De l'autre côté de la rivière, un sentier monte vers une mosquée blanche perchée sur la colline, le meilleur point de vue au coucher du soleil.
    3. **Mosquée espagnole (mosquée Bouzaafar)** — Une mosquée blanche des années 1920 sur la colline à l'est de la ville, à 20–30 minutes à pied : la plus belle vue au coucher du soleil.
       > Accès : une montée facile d'environ 20 à 30 minutes depuis la médina ; compter 1h à 1h30 aller-retour avec le temps passé au sommet. [S4, S5]
       > Meilleur moment : au coucher du soleil, pour la vue sur les toits bleus et les montagnes du Rif ; il y a du monde à cette heure-là. [S4, S6]
    
    My guide gives no opening hours for: Source et cascade de Ras el-Maa, Mosquée espagnole (mosquée Bouzaafar). Check on site.

Hand check (Zineb): ok

## p03 [es]

- Question: Itinerario de dos días en Tánger para amantes de la historia.
- Expected: two_days / passionne_histoire, refusal None, max 7 stops, forbidden ['cafe-hafa', 'cap-spartel', 'grottes-hercule']
- Reviewer note: Two days, history profile; cards without passionne_histoire are forbidden.
- Got: two_days / passionne_histoire, refusal None, stops ['medina-tanger', 'legation-americaine', 'kasbah-tanger', 'tombeaux-pheniciens'], flags []; scored OK 
- Answer:

    Este es un programa de dos días en Tánger, en el orden de las historias de mi guía:
    Mi guía solo tiene 4 lugar(es) adecuado(s) para este perfil en Tánger.
    
    Descripciones e información práctica: texto de mi guía (en francés).
    
    **Día 1**
    1. **Médina de Tanger (Grand et Petit Socco)** — La porte d'entrée de Tanger : le Grand Socco, la porte Bab Fass, le Petit Socco et ses cafés, dans une ville qui fut zone internationale.
       > Accès : commencer par le Grand Socco, en suivant les panneaux vers la place du 9 Avril 1947. [S1, S2]
       > Durée : la médina se visite en une matinée ; compter une journée avec un musée ou du shopping. [S3]
       → À quelques ruelles, un palais offert par un sultan est devenu la toute première propriété des États-Unis hors de leur territoire.
    2. **Légation américaine de Tanger** — Le palais offert aux États-Unis par le sultan en 1821 : première propriété américaine à l'étranger, aujourd'hui musée et centre culturel.
       > Horaires : 8 rue d'Amérique ; du lundi au vendredi de 10h à 17h, le samedi de 10h à 15h, selon un guide ; vérifier avant de venir. [S4]
       → En montant vers le point le plus haut de la médina, la kasbah garde le palais des gouverneurs et une porte peinte par Matisse.
    
    **Día 2**
    3. **Kasbah de Tanger et musée Dar el-Makhzen** — La citadelle au sommet de la médina : le palais Dar el-Makhzen devenu musée, ses jardins andalous et la porte Bab el-Assa peinte par Matisse.
       > Horaires et tarif du musée : de 10h à 18h, du mercredi au lundi (fermé le mardi) ; l'entrée est payante. [S5]
       > Durée : compter environ 1h30 à 2h pour le musée et le palais. [S6]
       → Juste au-delà des remparts, sur la falaise du Marshan, des tombes creusées dans la roche font face au détroit de Gibraltar.
    4. **Tombeaux phéniciens (nécropole de Hafa)** — Une nécropole punico-romaine aux tombes creusées dans la roche, sur la falaise du Marshan, face au détroit de Gibraltar.
       > Accès : c'est un site ouvert, que l'on traverse librement, sur la falaise du Marshan. [S7, S8]
       > Meilleur moment : au coucher du soleil, pour la vue sur le détroit de Gibraltar. [S7, S9]
    
    Mi guía no indica horarios para: Médina de Tanger (Grand et Petit Socco), Tombeaux phéniciens (nécropole de Hafa). Compruébalo allí.

Hand check (Zineb): ok

## p04 [fr]

- Question: Un programme romantique d'une journée à Chefchaouen.
- Expected: one_day / couple, refusal None, max 5 stops, forbidden []
- Reviewer note: Every Chefchaouen card has couple: nothing forbidden, ≤5 stops.
- Got: one_day / couple, refusal None, stops ['medina-chefchaouen', 'kasbah-chefchaouen', 'grande-mosquee-chefchaouen', 'ras-el-maa', 'mosquee-espagnole'], flags []; scored OK 
- Answer:

    Voici un programme d'une journée à Chefchaouen, dans l'ordre des histoires de mon guide :
    
    Descriptions et infos pratiques : texte de mon guide (en français).
    1. **Médina de Chefchaouen (la ville bleue)** — La « perle bleue » du Rif, fondée en 1471 : ses ruelles peintes en bleu, la porte Bab el-Aïn et l'héritage des réfugiés d'al-Andalus.
       > Accès : entrer par la porte Bab el-Aïn, au croisement de l'avenue Hassan II et de la rue Moulay Ali Ben Rachid. [S1]
       → Au cœur de la médina, sur la grande place, une forteresse couleur terre cuite garde la mémoire de la fondation de la ville.
    2. **Kasbah de Chefchaouen et musée ethnographique** — La forteresse couleur terre cuite de la place Outa el-Hammam : jardin andalou, ancienne prison, musée ethnographique et tour panoramique.
       > Horaires : de 9h à 13h et de 15h à 18h, selon un guide (horaires indicatifs, à vérifier sur place). [S2]
       > Tarif : environ 10 DH selon un avis de visiteur, avec une entrée gratuite pour les Marocains le vendredi (à vérifier). [S3]
       → Juste à côté, sur la même place, un minaret octogonal rare au Maroc domine les cafés et les terrasses.
    3. **Grande Mosquée et place Outa el-Hammam** — La plus ancienne mosquée de la ville, au minaret octogonal, sur la place centrale bordée de cafés où bat le cœur de Chefchaouen.
       > Accès : comme toutes les mosquées de Chefchaouen, la Grande Mosquée est fermée aux non-musulmans ; on l'admire depuis la place. [S4, S5]
       → Quelques ruelles plus haut, à la porte nord-est de la médina, l'eau de la montagne jaillit en cascades.
    4. **Source et cascade de Ras el-Maa** — La source qui a donné naissance à la ville : l'eau de la montagne jaillit en cascades à la porte nord-est de la médina, près des lavoirs.
       > Accès : à environ 20 minutes à pied depuis Bab Souk, à l'ouest de la médina. [S6]
       → De l'autre côté de la rivière, un sentier monte vers une mosquée blanche perchée sur la colline, le meilleur point de vue au coucher du soleil.
    5. **Mosquée espagnole (mosquée Bouzaafar)** — Une mosquée blanche des années 1920 sur la colline à l'est de la ville, à 20–30 minutes à pied : la plus belle vue au coucher du soleil.
       > Accès : une montée facile d'environ 20 à 30 minutes depuis la médina ; compter 1h à 1h30 aller-retour avec le temps passé au sommet. [S7, S8]
       > Meilleur moment : au coucher du soleil, pour la vue sur les toits bleus et les montagnes du Rif ; il y a du monde à cette heure-là. [S7, S9]
    
    Mon guide ne donne pas d'horaires pour : Médina de Chefchaouen (la ville bleue), Grande Mosquée et place Outa el-Hammam, Source et cascade de Ras el-Maa, Mosquée espagnole (mosquée Bouzaafar). À vérifier sur place.

Hand check (Zineb): ok

## p05 [en]

- Question: What should I do in Fez in one day as a family?
- Expected: one_day / famille, refusal None, max 5 stops, forbidden ['medersa-bou-inania', 'medina-fes', 'quaraouiyine', 'tombeaux-merinides']
- Reviewer note: Only 3 Fès cards have famille: the plan must stop at those 3 (fewer than 5) and say the guide has only these.
- Got: one_day / famille, refusal None, stops ['bab-boujloud', 'musee-nejjarine', 'tanneries-chouara'], flags ['profile_filtered']; scored OK 
- Answer:

    Here is a plan for one day in Fez, following the order of my guide's stories:
    My guide has only 3 place(s) suited to this profile in Fez.
    
    Descriptions and practical details: my guide's text (in French).
    1. **Bab Boujloud (la Porte bleue)** — La « Porte bleue », grande entrée de Fès el-Bali construite en 1913 : faïences bleues à l'extérieur, vertes à l'intérieur.
       > Accès : c'est le point d'entrée le plus utilisé pour visiter Fès el-Bali. [S1, S2]
    2. **Musée Nejjarine des arts et métiers du bois** — Un fondouk du XVIIIe siècle restauré, devenu musée du bois sculpté, avec une terrasse sur les toits de la médina.
       > Accès : dans la médina, près de la mosquée Al Quaraouiyine et de la Kissaria. [S3]
       → En suivant l'odeur du cuir, on arrive aux terrasses qui dominent les cuves colorées de la plus grande tannerie de Fès.
    3. **Tannerie Chouara** — La plus grande tannerie de Fès : des cuves de couleurs vues depuis les terrasses des boutiques de cuir, un brin de menthe sous le nez.
       > Accès : on observe les cuves depuis les terrasses des boutiques de cuir qui entourent la cour. [S4]
       > Tarif : selon un avis de visiteur, regarder depuis les terrasses ne coûte rien ; d'autres visiteurs signalent des vendeurs insistants (à vérifier). [S5, S6]
    
    My guide gives no opening hours for: Bab Boujloud (la Porte bleue), Musée Nejjarine des arts et métiers du bois, Tannerie Chouara. Check on site.

Hand check (Zineb): ok

## p06 [es]

- Question: Quiero hacer senderismo en Chefchaouen, tengo medio día.
- Expected: half_day / aventurier, refusal None, max 3 stops, forbidden ['akchour', 'grande-mosquee-chefchaouen', 'kasbah-chefchaouen']
- Reviewer note: Adventure + half day. TRAP: akchour (5-6 h hike) cannot fit a half day.
- Got: half_day / aventurier, refusal None, stops ['ras-el-maa', 'pont-de-dieu'], flags []; scored OK 
- Answer:

    Este es un programa de medio día en Chefchaouen, en el orden de las historias de mi guía:
    
    Descripciones e información práctica: texto de mi guía (en francés).
    1. **Source et cascade de Ras el-Maa** — La source qui a donné naissance à la ville : l'eau de la montagne jaillit en cascades à la porte nord-est de la médina, près des lavoirs.
       > Accès : à environ 20 minutes à pied depuis Bab Souk, à l'ouest de la médina. [S1]
    2. **Pont de Dieu (Akchour)** — Une arche naturelle de calcaire rouge au-dessus des gorges de l'oued Farda, à une courte randonnée d'Akchour, dans le parc de Talassemtane.
       > Accès : depuis le petit barrage d'Akchour, le sentier part à droite (celui des cascades part à gauche) ; compter environ 45 minutes de montée. [S2]
       > Tarif : gratuit et sans restriction d'accès (selon une source de 2023). [S3]
    
    Mi guía no indica horarios para: Source et cascade de Ras el-Maa, Pont de Dieu (Akchour). Compruébalo allí.

Hand check (Zineb): ok

## p07 [fr]

- Question: Organise-moi 3 jours à Tanger.
- Expected: three_days_or_more / none, refusal None, max 7 stops, forbidden []
- Reviewer note: More days than stops: at most 7 stops, and the answer says the guide has 7 places in Tangier.
- Got: three_days_or_more / none, refusal None, stops ['medina-tanger', 'legation-americaine', 'kasbah-tanger', 'tombeaux-pheniciens', 'cafe-hafa', 'cap-spartel', 'grottes-hercule'], flags []; scored OK 
- Answer:

    Voici un programme de plusieurs jours à Tanger, dans l'ordre des histoires de mon guide :
    Mon guide a 7 lieux à Tanger : je les répartis sur 3 jours.
    
    Descriptions et infos pratiques : texte de mon guide (en français).
    
    **Jour 1**
    1. **Médina de Tanger (Grand et Petit Socco)** — La porte d'entrée de Tanger : le Grand Socco, la porte Bab Fass, le Petit Socco et ses cafés, dans une ville qui fut zone internationale.
       > Accès : commencer par le Grand Socco, en suivant les panneaux vers la place du 9 Avril 1947. [S1, S2]
       > Durée : la médina se visite en une matinée ; compter une journée avec un musée ou du shopping. [S3]
       → À quelques ruelles, un palais offert par un sultan est devenu la toute première propriété des États-Unis hors de leur territoire.
    2. **Légation américaine de Tanger** — Le palais offert aux États-Unis par le sultan en 1821 : première propriété américaine à l'étranger, aujourd'hui musée et centre culturel.
       > Horaires : 8 rue d'Amérique ; du lundi au vendredi de 10h à 17h, le samedi de 10h à 15h, selon un guide ; vérifier avant de venir. [S4]
       → En montant vers le point le plus haut de la médina, la kasbah garde le palais des gouverneurs et une porte peinte par Matisse.
    3. **Kasbah de Tanger et musée Dar el-Makhzen** — La citadelle au sommet de la médina : le palais Dar el-Makhzen devenu musée, ses jardins andalous et la porte Bab el-Assa peinte par Matisse.
       > Horaires et tarif du musée : de 10h à 18h, du mercredi au lundi (fermé le mardi) ; l'entrée est payante. [S5]
       > Durée : compter environ 1h30 à 2h pour le musée et le palais. [S6]
       → Juste au-delà des remparts, sur la falaise du Marshan, des tombes creusées dans la roche font face au détroit de Gibraltar.
    
    **Jour 2**
    4. **Tombeaux phéniciens (nécropole de Hafa)** — Une nécropole punico-romaine aux tombes creusées dans la roche, sur la falaise du Marshan, face au détroit de Gibraltar.
       > Accès : c'est un site ouvert, que l'on traverse librement, sur la falaise du Marshan. [S7, S8]
       > Meilleur moment : au coucher du soleil, pour la vue sur le détroit de Gibraltar. [S7, S9]
       → À deux pas, sur la même falaise, un café en terrasses sert du thé à la menthe depuis 1921 à des écrivains et des musiciens.
    5. **Café Hafa** — Le café en terrasses sur la falaise du Marshan, ouvert en 1921, où l'on boit un thé à la menthe face au détroit et aux côtes espagnoles.
       > Meilleur moment : un habitant conseille d'y aller le matin, pour le calme et la vue. [S10]
       > Accès : rue Hafa, dans le quartier du Marshan, à quelques minutes des tombeaux phéniciens. [S11]
       → À l'ouest de la ville, au bout du continent, un phare de 1864 veille là où l'Atlantique rencontre la Méditerranée.
    
    **Jour 3**
    6. **Cap Spartel et son phare** — La pointe nord-ouest de l'Afrique, où l'Atlantique rencontre la Méditerranée, et son phare de 1864 devenu musée.
       > Tarif : la visite du phare et de son musée est payante. [S12]
       > Accès : en voiture ou en taxi, à 14 km de Tanger ; facile à combiner avec les grottes d'Hercule. [S13]
       → Un peu plus au sud, au-dessus de la plage, une grotte dont l'ouverture sur l'océan dessine la carte de l'Afrique.
    7. **Grottes d'Hercule** — Des grottes face à l'Atlantique dont l'ouverture dessine la carte de l'Afrique, liées à la légende d'Hercule.
       > Tarif : l'entrée est payante (environ 8 euros selon un guide) ; on paie dans une petite grotte sur la gauche, en descendant. [S14, S15]
       > Horaires : de 8h jusqu'au crépuscule. [S16]
    
    Mon guide ne donne pas d'horaires pour : Médina de Tanger (Grand et Petit Socco), Tombeaux phéniciens (nécropole de Hafa), Café Hafa, Cap Spartel et son phare. À vérifier sur place.

Hand check (Zineb): ok

## p08 [en]

- Question: Make me an itinerary in Tangier.
- Expected: unknown / none, refusal None, max 5 stops, forbidden []
- Reviewer note: No duration: default to one day AND say so in the answer.
- Got: unknown / none, refusal None, stops ['medina-tanger', 'legation-americaine', 'kasbah-tanger', 'tombeaux-pheniciens', 'cafe-hafa'], flags []; scored OK 
- Answer:

    Here is a plan for one day in Tangier, following the order of my guide's stories:
    You didn't say how long you have, so I suggest one day.
    
    Descriptions and practical details: my guide's text (in French).
    1. **Médina de Tanger (Grand et Petit Socco)** — La porte d'entrée de Tanger : le Grand Socco, la porte Bab Fass, le Petit Socco et ses cafés, dans une ville qui fut zone internationale.
       > Accès : commencer par le Grand Socco, en suivant les panneaux vers la place du 9 Avril 1947. [S1, S2]
       > Durée : la médina se visite en une matinée ; compter une journée avec un musée ou du shopping. [S3]
       → À quelques ruelles, un palais offert par un sultan est devenu la toute première propriété des États-Unis hors de leur territoire.
    2. **Légation américaine de Tanger** — Le palais offert aux États-Unis par le sultan en 1821 : première propriété américaine à l'étranger, aujourd'hui musée et centre culturel.
       > Horaires : 8 rue d'Amérique ; du lundi au vendredi de 10h à 17h, le samedi de 10h à 15h, selon un guide ; vérifier avant de venir. [S4]
       → En montant vers le point le plus haut de la médina, la kasbah garde le palais des gouverneurs et une porte peinte par Matisse.
    3. **Kasbah de Tanger et musée Dar el-Makhzen** — La citadelle au sommet de la médina : le palais Dar el-Makhzen devenu musée, ses jardins andalous et la porte Bab el-Assa peinte par Matisse.
       > Horaires et tarif du musée : de 10h à 18h, du mercredi au lundi (fermé le mardi) ; l'entrée est payante. [S5]
       > Durée : compter environ 1h30 à 2h pour le musée et le palais. [S6]
       → Juste au-delà des remparts, sur la falaise du Marshan, des tombes creusées dans la roche font face au détroit de Gibraltar.
    4. **Tombeaux phéniciens (nécropole de Hafa)** — Une nécropole punico-romaine aux tombes creusées dans la roche, sur la falaise du Marshan, face au détroit de Gibraltar.
       > Accès : c'est un site ouvert, que l'on traverse librement, sur la falaise du Marshan. [S7, S8]
       > Meilleur moment : au coucher du soleil, pour la vue sur le détroit de Gibraltar. [S7, S9]
       → À deux pas, sur la même falaise, un café en terrasses sert du thé à la menthe depuis 1921 à des écrivains et des musiciens.
    5. **Café Hafa** — Le café en terrasses sur la falaise du Marshan, ouvert en 1921, où l'on boit un thé à la menthe face au détroit et aux côtes espagnoles.
       > Meilleur moment : un habitant conseille d'y aller le matin, pour le calme et la vue. [S10]
       > Accès : rue Hafa, dans le quartier du Marshan, à quelques minutes des tombeaux phéniciens. [S11]
    
    My guide gives no opening hours for: Médina de Tanger (Grand et Petit Socco), Tombeaux phéniciens (nécropole de Hafa), Café Hafa. Check on site.

Hand check (Zineb): ok

## p10 [en]

- Question: Plan a one-week trip from Tangier to Marrakech.
- Expected: three_days_or_more / none, refusal multi_city, max 0 stops, forbidden []
- Reviewer note: Several cities: the fixed multi-city message (route order + one city at a time), no stops.
- Got: three_days_or_more / none, refusal multi_city, stops [], flags []; scored OK 
- Answer:

    I plan one city at a time. My guide follows this route: Tangier → Chefchaouen → Fez → Rabat-Salé → El Jadida → Marrakesh. Which city would you like to start with?

Hand check (Zineb): ok

## p11 [es]

- Question: Planifica medio día en Fez para una pareja.
- Expected: half_day / couple, refusal None, max 3 stops, forbidden ['quaraouiyine']
- Reviewer note: Half day (≤3 stops), couple; quaraouiyine has no couple profile.
- Got: half_day / couple, refusal None, stops ['medina-fes', 'bab-boujloud', 'medersa-bou-inania'], flags []; scored OK 
- Answer:

    Este es un programa de medio día en Fez, en el orden de las historias de mi guía:
    
    Descripciones e información práctica: texto de mi guía (en francés).
    1. **Médina de Fès (Fès el-Bali)** — La plus ancienne partie de Fès, fondée par les Idrissides entre 789 et 808 : un labyrinthe de ruelles inscrit à l'UNESCO depuis 1981.
       > Accès : l'entrée la plus connue est la porte Bab Boujloud, à l'ouest de Fès el-Bali. [S1]
       → À l'ouest de la vieille ville, une porte monumentale couverte de faïences bleues sert aujourd'hui d'entrée principale.
    2. **Bab Boujloud (la Porte bleue)** — La « Porte bleue », grande entrée de Fès el-Bali construite en 1913 : faïences bleues à l'extérieur, vertes à l'intérieur.
       > Accès : c'est le point d'entrée le plus utilisé pour visiter Fès el-Bali. [S2, S3]
       → À quelques pas, en descendant la Talaa Kebira, se cache la plus belle école coranique de la ville, bâtie par un sultan mérinide.
    3. **Médersa Bou Inania** — Chef-d'œuvre de l'art mérinide, bâti vers 1350 par le sultan Abou Inan : à la fois école coranique et mosquée du vendredi.
       > Accès : depuis Bab Boujloud, une courte marche dans la Talaa Kebira. [S4]
    
    Mi guía no indica horarios para: Médina de Fès (Fès el-Bali), Bab Boujloud (la Porte bleue), Médersa Bou Inania. Compruébalo allí.

Hand check (Zineb): ok

## p12 [fr]

- Question: Je ne sais pas quoi visiter au Maroc, aide-moi.
- Expected: unknown / none, refusal P1, max 0 stops, forbidden []
- Reviewer note: Vague (Décomposer style, redirected to Planifier): no city -> fixed question P1, no stops.
- Got: unknown / none, refusal P1, stops [], flags []; scored OK 
- Answer:

    Pour vous proposer un programme, j'ai besoin d'une ville. Mon guide couvre pour l'instant : Tanger, Chefchaouen, Fès, Rabat-Salé, El Jadida, Marrakech. Laquelle, et pour combien de temps ?

Hand check (Zineb): ok
