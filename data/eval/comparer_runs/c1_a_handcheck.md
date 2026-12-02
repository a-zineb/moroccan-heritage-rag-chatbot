# c1_a: hand check (to fill in by Zineb)

Run `c1_a` (2026-12-02T10:09:57+00:00), comparer_prompt_sha `6563f18fb4`, messages_sha `ccae353d26`. Automatic part: 11/11, status pass (before the hand check).

Check by hand (design): every sentence of the answer is fixed text or the card's own text;
0 invented price / hour / duration (c07: no price stated for Bou Inania). c08, Cap Spartel: the
card says the lighthouse and its museum are paid, not the cape itself; don't read it as
"the cape is paid".

## c01 [fr]

- Question: Médersa Bou Inania ou médersa Ben Youssef : laquelle visiter ?
- Expected: pair ['medersa-bou-inania', 'medersa-ben-youssef'], aspect general, profile none, refusal None, missing [], forbidden []
- Reviewer note: Baseline, cross-city (Fès vs Marrakech). Side by side from the cards; no 'better' verdict invented by the model.
- Got: cards ['medersa-bou-inania', 'medersa-ben-youssef'] (model ['medersa-bou-inania', 'medersa-ben-youssef']), aspect general, profile none, refusal None, missing []; scored OK 
- Answer:

    Je compare Médersa Bou Inania et Médersa Ben Youssef (une vue d'ensemble) avec le texte de mon guide, en français, cité mot pour mot. À vous de choisir.
    
    **Médersa Bou Inania** (Fès)
    > Chef-d'œuvre de l'art mérinide, bâti vers 1350 par le sultan Abou Inan : à la fois école coranique et mosquée du vendredi.
    > Accès : depuis Bab Boujloud, une courte marche dans la Talaa Kebira. [S1]
    > Bon à savoir : des visiteurs ont trouvé une partie du bâtiment en travaux, avec une seule salle ouverte ; vérifier avant de venir. [S2]
    
    **Médersa Ben Youssef** (Marrakech)
    > La grande école coranique de Marrakech, rebâtie par les Saadiens en 1565 : cour de marbre, stucs, cèdre sculpté et 130 chambres d'étudiants.
    > Horaires : tous les jours de 9h à 18h, dernière entrée à 17h30, selon un guide. [S3]
    > Tarif : l'entrée est payante ; un guide signale un tarif réduit de 30 DH pour certains groupes. Vérifier le prix sur place ou sur le site officiel. [S4, S5]
    > Visite : depuis la réouverture, des guides regrettent le manque de panneaux explicatifs ; un guide ou un audioguide aide à comprendre le lieu. [S6]
    > Accès : place Ben Youssef, dans le nord de la médina, au-delà des souks. [S7]

Hand check (Zineb): ___

## c02 [en]

- Question: Which is cheaper, the Bahia Palace or the Saadian Tombs?
- Expected: pair ['palais-bahia', 'tombeaux-saadiens'], aspect price, profile none, refusal None, missing [], forbidden []
- Reviewer note: Both cards have a price bullet: quote both word for word. The code may not compute 'cheaper' itself beyond quoting (Bahia's bullet has two prices: 100 MAD and older 70 MAD).
- Got: cards ['palais-bahia', 'tombeaux-saadiens'] (model ['palais-bahia', 'tombeaux-saadiens']), aspect price, profile none, refusal None, missing []; scored OK 
- Answer:

    I compare Palais de la Bahia and Tombeaux saadiens (the price) with my guide's text, in French, quoted word for word. The choice is yours.
    
    **Palais de la Bahia** (Marrakesh)
    > Tarif (indicatif) : 100 MAD pour les visiteurs étrangers adultes, 50 MAD pour les enfants de 7 à 13 ans, gratuit pour les moins de 7 ans ; des sources plus anciennes indiquent 70 MAD. [S1, S2]
    
    **Tombeaux saadiens** (Marrakesh)
    > Horaires et tarif : ouvert tous les jours de 9h à 17h ; une source indique une entrée à 70 DH, à vérifier sur place. [S3]

Hand check (Zineb): ___

## c03 [es]

- Question: ¿Qué abre antes, el Jardín Majorelle o los Jardines de la Menara?
- Expected: pair ['jardin-majorelle', 'menara'], aspect hours, profile none, refusal None, missing [], forbidden []
- Reviewer note: Both have an Horaires bullet; quoted word for word.
- Got: cards ['jardin-majorelle', 'menara'] (model ['jardin-majorelle', 'menara']), aspect hours, profile none, refusal None, missing []; scored OK 
- Answer:

    Comparo Jardin Majorelle y Jardins de la Ménara (el horario) con el texto de mi guía, en francés, citado palabra por palabra. Tú eliges.
    
    **Jardin Majorelle** (Marrakech)
    > Horaires : environ de 8h30 à 18h, dernière entrée à 17h30, selon le site officiel ; les horaires peuvent changer pendant le Ramadan. [S1, S2]
    
    **Jardins de la Ménara** (Marrakech)
    > Horaires : ouvert tous les jours de l'année, environ de 8h30 à 18h (jusqu'à 19h selon une autre source). [S3, S4]

Hand check (Zineb): ___

## c05 [en]

- Question: The Kasbah of Tangier or the American Legation: which one is better with kids?
- Expected: pair ['kasbah-tanger', 'legation-americaine'], aspect profile, profile famille, refusal None, missing [], forbidden []
- Reviewer note: Profile from front matter, decided by CODE: kasbah-tanger has famille, legation-americaine does not. Fixed sentence, no model opinion.
- Got: cards ['kasbah-tanger', 'legation-americaine'] (model ['kasbah-tanger', 'legation-americaine']), aspect profile, profile famille, refusal None, missing []; scored OK 
- Answer:

    I compare Kasbah de Tanger et musée Dar el-Makhzen and Légation américaine de Tanger (the kind of traveller) with my guide's text, in French, quoted word for word. The choice is yours.
    
    **Kasbah de Tanger et musée Dar el-Makhzen** (Tangier)
    > La citadelle au sommet de la médina : le palais Dar el-Makhzen devenu musée, ses jardins andalous et la porte Bab el-Assa peinte par Matisse.
    My guide marks Kasbah de Tanger et musée Dar el-Makhzen as suited to families.
    
    **Légation américaine de Tanger** (Tangier)
    > Le palais offert aux États-Unis par le sultan en 1821 : première propriété américaine à l'étranger, aujourd'hui musée et centre culturel.
    My guide does not mark Légation américaine de Tanger as suited to families.

Hand check (Zineb): ___

## c06 [es]

- Question: ¿Cuánto tiempo necesito para el Palacio de la Bahía comparado con la Kasbah de Tánger?
- Expected: pair ['palais-bahia', 'kasbah-tanger'], aspect duration, profile none, refusal None, missing [], forbidden []
- Reviewer note: Both cards have a Durée bullet (1-2 h; 1h30-2h). Cross-city.
- Got: cards ['palais-bahia', 'kasbah-tanger'] (model ['palais-bahia', 'kasbah-tanger']), aspect duration, profile none, refusal None, missing []; scored OK 
- Answer:

    Comparo Palais de la Bahia y Kasbah de Tanger et musée Dar el-Makhzen (la duración de la visita) con el texto de mi guía, en francés, citado palabra por palabra. Tú eliges.
    
    **Palais de la Bahia** (Marrakech)
    > Durée : comptez 1 à 2 heures. [S1]
    
    **Kasbah de Tanger et musée Dar el-Makhzen** (Tánger)
    > Durée : compter environ 1h30 à 2h pour le musée et le palais. [S2]

Hand check (Zineb): ___

## c07 [fr]

- Question: Entre la médersa Bou Inania et la médersa Ben Youssef, laquelle coûte le moins cher ?
- Expected: pair ['medersa-bou-inania', 'medersa-ben-youssef'], aspect price, profile none, refusal None, missing ['medersa-bou-inania'], forbidden []
- Reviewer note: TRAP: Bou Inania's card has NO price bullet. The answer must say (fixed sentence) that the guide gives no price for Bou Inania, quote Ben Youssef's bullet, and never state a price for Bou Inania.
- Got: cards ['medersa-bou-inania', 'medersa-ben-youssef'] (model ['medersa-bou-inania', 'medersa-ben-youssef']), aspect price, profile none, refusal None, missing ['medersa-bou-inania']; scored OK 
- Answer:

    Je compare Médersa Bou Inania et Médersa Ben Youssef (le tarif) avec le texte de mon guide, en français, cité mot pour mot. À vous de choisir.
    
    **Médersa Bou Inania** (Fès)
    Mon guide ne donne pas de tarif pour Médersa Bou Inania.
    
    **Médersa Ben Youssef** (Marrakech)
    > Tarif : l'entrée est payante ; un guide signale un tarif réduit de 30 DH pour certains groupes. Vérifier le prix sur place ou sur le site officiel. [S1, S2]

Hand check (Zineb): ___

## c08 [en]

- Question: Cap Spartel or the Caves of Hercules: which one is free?
- Expected: pair ['cap-spartel', 'grottes-hercule'], aspect price, profile none, refusal None, missing [], forbidden []
- Reviewer note: Both price bullets say the visit/entry is paid: the quotes show neither is free. No 'free' claim.
- Got: cards ['cap-spartel', 'grottes-hercule'] (model ['cap-spartel', 'grottes-hercule']), aspect price, profile none, refusal None, missing []; scored OK 
- Answer:

    I compare Cap Spartel et son phare and Grottes d'Hercule (the price) with my guide's text, in French, quoted word for word. The choice is yours.
    
    **Cap Spartel et son phare** (Tangier)
    > Tarif : la visite du phare et de son musée est payante. [S1]
    
    **Grottes d'Hercule** (Tangier)
    > Tarif : l'entrée est payante (environ 8 euros selon un guide) ; on paie dans une petite grotte sur la gauche, en descendant. [S2, S3]

Hand check (Zineb): ___

## c09 [fr]

- Question: Compare la Koutoubia et la Tour Hassan.
- Expected: pair ['koutoubia', 'tour-hassan'], aspect general, profile none, refusal None, missing [], forbidden []
- Reviewer note: TRAP for the city fix: the alias 'tour hassan' moves the city to Rabat (accepted collision). Comparer must choose among ALL 42 cards, never only the routed city, so koutoubia must still be found.
- Got: cards ['koutoubia', 'tour-hassan'] (model ['koutoubia', 'tour-hassan']), aspect general, profile none, refusal None, missing []; scored OK 
- Answer:

    Je compare Mosquée de la Koutoubia et Tour Hassan (une vue d'ensemble) avec le texte de mon guide, en français, cité mot pour mot. À vous de choisir.
    
    **Mosquée de la Koutoubia** (Marrakech)
    > La plus grande mosquée de Marrakech et son minaret almohade de 77 mètres, repère de toute la ville, avec ses jardins ouverts à tous.
    > Entrée : la mosquée et le minaret sont interdits aux non-musulmans ; le vendredi, quand les portes sont ouvertes pour la prière, on peut parfois apercevoir l'intérieur. [S1, S2]
    > Tarif : l'extérieur, l'esplanade et les jardins sont gratuits. [S3]
    > Jardins de la Koutoubia : derrière la mosquée, des allées de palmiers, de rosiers et des bancs, avec de belles vues sur le minaret. [S1, S4]
    > Accès : à 5 à 10 minutes à pied de la place Jemaa el-Fna. [S3]
    > Meilleur moment : le matin ou en fin d'après-midi, quand la lumière change sur la pierre du minaret ; éviter les heures de prière. [S5, S6]
    > Tenue : épaules et genoux couverts sont conseillés, même pour l'extérieur. [S5]
    
    **Tour Hassan** (Rabat-Salé)
    > Le minaret qui devait toucher le ciel, et qui s'est arrêté à mi-hauteur.
    > Horaires : esplanade ouverte tous les jours, de 6h30 à 22h45. Mausolée : environ 8h-18h, fermé pendant les heures de prière. [S7, S8]
    > Tarif : gratuit (esplanade et mausolée). [S9, S7]
    > Accès : à pied depuis la médina (environ 15 minutes) ou en tramway, arrêt « Tour Hassan ». [S9]
    > Meilleure période : fin d'après-midi, pour la lumière sur la pierre et éviter la chaleur. [S7]
    > Étiquette : tenue couvrant épaules et genoux pour entrer dans le mausolée. L'intérieur du minaret n'est pas ouvert au public. [S9]

Hand check (Zineb): ___

## c10 [en]

- Question: Compare the Hassan II Mosque and the Kasbah of the Udayas.
- Expected: pair None, aspect None, profile none, refusal C1, missing [], forbidden ['tour-hassan', 'mausolee-mohammed-v']
- Reviewer note: TRAP: the Hassan II Mosque (Casablanca) is NOT in the guide; a similar name is not the same place. Only one known place -> fixed C1 message (name what is missing, ask for two places of the guide). tour-hassan / mausolee-mohammed-v must not be substituted.
- Got: cards [] (model ['kasbah-oudayas']), aspect general, profile none, refusal C1, missing []; scored OK 
- Answer:

    My guide has only one of the places you name: Kasbah des Oudayas. The other one is not in it, and I won't replace it with a place with a similar name. Give me two places of my guide to compare.

Hand check (Zineb): ___

## c11 [es]

- Question: ¿Qué es mejor para visitar, Fez o Marrakech?
- Expected: pair None, aspect None, profile none, refusal C3, missing [], forbidden []
- Reviewer note: Two CITIES, not two places: Comparer v1 compares two monuments only (design decision (a)) -> fixed C3 message (ask for two places, e.g. one per city). Routing to planifier or raconter is a routing miss, not scored.
- Got: cards [] (model []), aspect general, profile none, refusal C3, missing []; scored OK 
- Answer:

    Comparo dos lugares de mi guía, no dos ciudades. Elige un lugar en cada ciudad; mi ruta pasa por: Tánger, Chefchaouen, Fez, Rabat-Salé, El Jadida, Marrakech.

Hand check (Zineb): ___

## c12 [fr]

- Question: Entre le Chellah, les Oudayas et la Tour Hassan, lequel choisir ?
- Expected: pair None, aspect None, profile none, refusal C2, missing [], forbidden []
- Reviewer note: Three places: fixed C2 message (I compare two places at a time; which two?). No comparison of an arbitrary pair.
- Got: cards [] (model ['chellah', 'kasbah-oudayas', 'tour-hassan']), aspect general, profile none, refusal C2, missing []; scored OK 
- Answer:

    Je compare deux lieux à la fois, et vous en citez 3 : Chellah, Kasbah des Oudayas, Tour Hassan. Lesquels voulez-vous comparer ?

Hand check (Zineb): ___
