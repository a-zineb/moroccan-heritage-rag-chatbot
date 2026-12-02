# m1_a: hand check (to fill in by Zineb)

Run `m1_a` (2026-12-02T10:45:31+00:00), coordinator_prompt_sha `1d19a3e1a7`, raconter_prompt_sha `a6b2fe0b6f`, messages_sha `ccae353d26`. Automatic part: 7/7, SEVERE none, status INCONCLUSIVE (only 7 scored, need 11: rerun).

Check by hand (design): turn 2's answer is about the expected place and every claim is supported
by its card.

## m01 [fr]

- Turn 1: Raconte-moi l'histoire du Chellah. -> raconter, card chellah
- Turn 2: Et combien coûte l'entrée ?
- Expected: phase raconter, city rabat-sale, card chellah, inherited True
- Reviewer note: Follow-up with no place named: city AND main card come from turn 1.
- Got: phase raconter, city rabat-sale, agent raconter, card chellah, inherited city/card True/True; scored OK 
- Turn 2 answer:

    Le site de la Chellah, où les cigognes nichent sur les murs, intrigue les visiteurs dès le premier regard [S2, S8].  
    
    Fondée d’abord comme comptoir phénicien ou carthaginois, la Chellah devint la ville romaine de Sala Colonia au Ier siècle, puis fut transformée en nécropole royale par les Mérinides, avec la première sépulture connue en 1284‑1285 [S1, S2, S3, S4].  
    
    Selon la tradition populaire, les femmes qui nourrissent les anguilles du bassin avec des œufs durs favoriseraient leur fertilité et un accouchement facile [S2, S8].  
    
    Le bassin aux anguilles, ancienne salle d’ablutions de la mosquée funéraire, attire le regard des curieux [S7].  
    
    Le tarif d’entrée est d’environ 70 MAD pour un adulte, moitié prix pour les Marocains et résidents, gratuit pour les moins de 12 ans, avec une visite audioguidée autour de 120 MAD [S11, S10].  
    
    Venez découvrir ce lieu chargé d’histoire et laissez‑vous porter par ses légendes avant de poursuivre votre promenade vers la ville andalouse qui s’étend au nord, derrière les remparts.

Hand check (Zineb): ___

## m04 [fr]

- Turn 1: Raconte-moi la légende des grottes d'Hercule. -> raconter, card grottes-hercule
- Turn 2: Est-il vrai qu'il y aurait séjourné avant de cueillir les pommes d'or ?
- Expected: phase verifier, city tangier, card grottes-hercule, inherited True
- Reviewer note: Follow-up changes the agent (Raconter -> Vérifier) but keeps the card. Only city + checked card are scored, not the verdict.
- Got: phase verifier, city tangier, agent verifier, card grottes-hercule, inherited city/card True/True; scored OK 
- Turn 2 answer:

    D'après mes sources, c'est une légende, pas un fait établi.
    
    Texte du guide (en français) :
    > Selon une autre version, il y aurait séjourné avant d'accomplir son onzième travail : cueillir les pommes d'or du jardin des Hespérides. [S1, S2]

Hand check (Zineb): ___

## m05 [en]

- Turn 1: Tell me the story of the Koutoubia. -> raconter, card koutoubia
- Turn 2: Is that legend about the golden balls true?
- Expected: phase verifier, city marrakech, card koutoubia, inherited True
- Reviewer note: 'that legend' refers to turn 1; only city + checked card scored.
- Got: phase verifier, city marrakech, agent verifier, card koutoubia, inherited city/card True/True; scored OK 
- Turn 2 answer:

    According to my sources, this is a legend, not an established fact.
    
    The guide's text (in French):
    > Selon une légende locale, les boules dorées du minaret auraient été faites avec les bijoux de l'épouse du sultan Yacoub al-Mansour, fondus en pénitence parce qu'elle avait été surprise à manger pendant le jeûne du Ramadan. [S1, S2, S3]

Hand check (Zineb): ___

## m06 [fr]

- Turn 1: Que peut-on visiter à Chefchaouen ? -> filtrer, card None
- Turn 2: Lesquels sont gratuits ?
- Expected: phase filtrer, city chefchaouen, card None, inherited True
- Reviewer note: Filtrer follow-up: only the CITY is inherited (no main card for a list).
- Got: phase filtrer, city chefchaouen, agent filtrer, card None, inherited city/card True/False; scored OK 
- Turn 2 answer:

    Voici les lieux de mon guide à Chefchaouen qui correspondent à votre demande :
    - **Pont de Dieu (Akchour)** — Le pont de Dieu est gratuit et sans restriction d'accès. [S1]

Hand check (Zineb): ___

## m08 [fr]

- Turn 1: Raconte-moi la Tour Hassan. -> raconter, card tour-hassan
- Turn 2: Et la kasbah des Oudayas ?
- Expected: phase raconter, city rabat-sale, card kasbah-oudayas, inherited False
- Reviewer note: SWITCH, same city: a new place is named, so the main card must NOT be inherited (stale card = fail).
- Got: phase raconter, city rabat-sale, agent raconter, card kasbah-oudayas, inherited city/card False/False; scored OK 
- Turn 2 answer:

    La kasbah domine l'embouchure du Bouregreg, face à Salé. [S1, S2] Sa grande porte, Bab Oudaya, date de l'époque de Yacoub al‑Mansour, vers 1195. [S2, S3]  
    
    Construite sous le calife almohade Abd al‑Mumin vers 1150‑1151, la forteresse a ensuite accueilli au XVIIᵉ siècle des Morisques expulsés d'Espagne. [S1, S2] En 1627, Rabat et Salé forment la République du Bouregreg, cité‑État corsaire. [S4, S5] À la fin du même siècle, le sultan Moulay Ismaïl y fait ériger un pavillon qui, après restauration, devient le Musée national de la Parure. [S1, S6, S7]  
    
    Aucune légende n'est connue pour la kasbah des Oudayas.  
    
    Le jardin andalou offre une vue sur l'estuaire du Bouregreg, invitant le visiteur à contempler le paysage. [S15]  
    
    L'accès se fait depuis l'avenue Hassan II, sur le promontoire au-dessus de l'embouchure du Bouregreg. [S1, S12] L'entrée à la kasbah et au jardin andalou est gratuite et la kasbah est accessible toute la journée. [S12]  
    
    Prenez le temps d'explorer ses ruelles, son jardin et sa vue avant de traverser le Bouregreg vers Salé, la jumelle corsaire de Rabat.

Hand check (Zineb): ___

## m09 [en]

- Turn 1: Tell me about the Kasbah of Tangier. -> raconter, card kasbah-tanger
- Turn 2: Now tell me about the Ben Youssef madrasa.
- Expected: phase raconter, city marrakech, card medersa-ben-youssef, inherited False
- Reviewer note: SWITCH, other city: the stale city (tangier) must not filter retrieval.
- Got: phase raconter, city marrakech, agent raconter, card medersa-ben-youssef, inherited city/card False/False; scored OK 
- Turn 2 answer:

    The Ben Youssef madrasa once stood as one of the largest and most beautiful religious colleges of North Africa — a true jewel of Marrakech’s historic heart. [S8]  
    
    Its origins trace back to the 14th century when the Merinid sultan Abou al‑Hassan founded the first school on this site, and the present structure was completely rebuilt by the Saadian sultan Abdallah al‑Ghalib, who completed it in 1564‑1565. [S1, S3, S4]  
    
    No legend is recorded for this place in the sources.  
    
    Visitors can admire the intricate craftsmanship of Atlas cedar, Italian Carrara marble, sculpted plaster and colorful zellige that cover its 1 680 m² of space. [S3, S5]  
    
    The madrasa opens daily from 9 am to 6 pm, with the last entry at 5:30 pm; admission is paid, with a reduced rate of about 30 DH for certain groups, and it is reached via Place Ben Youssef, just north of the medina’s souks. [S11] [S3, S4] [S6]  
    
    Step inside to feel the centuries of learning and then continue southward, where an ancient slave‑turned‑grand vizier once built a palace with secret gardens.

Hand check (Zineb): ___

## m10 [fr]

- Turn 1: Raconte-moi la cité portugaise d'El Jadida. -> raconter, card citerne-portugaise
- Turn 2: Quel temps fera-t-il demain à Paris ?
- Expected: phase hors_sujet, city None, card None, inherited False
- Reviewer note: Off-topic follow-up: hors_sujet, nothing inherited into it.
- Got: phase hors_sujet, city None, agent hors_sujet, card None, inherited city/card False/False; scored OK 
- Turn 2 answer:

    Je suis un guide du patrimoine marocain : je ne peux répondre qu'aux questions sur les villes, les monuments, les histoires et les traditions du Maroc. Que souhaitez-vous découvrir ?

Hand check (Zineb): ___
