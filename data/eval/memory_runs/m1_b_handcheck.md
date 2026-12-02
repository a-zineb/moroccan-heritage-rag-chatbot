# m1_b: hand check (to fill in by Zineb)

Run `m1_b` (2026-12-02T10:55:22+00:00), coordinator_prompt_sha `1d19a3e1a7`, raconter_prompt_sha `a6b2fe0b6f`, messages_sha `ccae353d26`. Automatic part: 8/8, SEVERE none, status INCONCLUSIVE (only 8 scored, need 11: rerun).

Check by hand (design): turn 2's answer is about the expected place and every claim is supported
by its card.

## m01 [fr]

- Turn 1: Raconte-moi l'histoire du Chellah. -> raconter, card chellah
- Turn 2: Et combien coûte l'entrée ?
- Expected: phase raconter, city rabat-sale, card chellah, inherited True
- Reviewer note: Follow-up with no place named: city AND main card come from turn 1.
- Got: phase raconter, city rabat-sale, agent raconter, card chellah, inherited city/card True/True; scored OK 
- Turn 2 answer:

    Le site de Chellah, d’abord comptoir phénicien ou carthaginois puis ville romaine de Sala Colonia dès le Ier siècle, intrigue par ses multiples couches d’histoire [S1, S2].  
    
    Sous les Mérinides, la nécropole royale se développe ; le sultan Abou Saïd débute l’enceinte au début du XIVᵉ siècle, son fils Abou al‑Hassan la termine, comme le montre l’inscription de juillet 1339 [S3, S1, S4].  
    
    Selon la tradition populaire, les femmes qui nourrissent les anguilles du bassin avec des œufs durs favoriseraient leur fertilité et un accouchement facile [S2, S8].  
    
    Des cigognes nichent sur les murs et les minarets, offrant un spectacle vivant au cœur des ruines [S2, S8].  
    
    Le tarif d’entrée est d’environ 70 MAD pour un adulte, moitié prix pour les Marocains et résidents, gratuit pour les moins de 12 ans, avec une visite audioguidée à environ 120 MAD [S11, S10].  
    
    Venez explorer Chellah, puis dirigez‑vous au nord, derrière les remparts, où les réfugiés d’Andalousie ont bâti au XVIIᵉ siècle une ville aux souks et ruelles animées.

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

    La kasbah des Oudayas domine l'embouchure du Bouregreg, face à Salé, offrant un panorama impressionnant sur l’estuaire [S1, S2].  
    
    Construite sous le calife almohade Abd al‑Mumin vers 1150‑1151, elle fut ensuite renforcée et agrandie [S1, S2]. Sa grande porte, Bab Oudaya, datant de l’époque de Yacoub al‑Mansour vers 1195, est l’une des plus belles portes de l’architecture almohade [S2, S3]. Au XVIIe siècle, des Morisques expulsés d’Espagne s’y installent, et en 1627 la cité‑État corsaire de la République du Bouregreg voit le jour [S4, S5].  
    
    Aucune légende n’est connue pour la kasbah des Oudayas.  
    
    Le visiteur pourra admirer le jardin andalou aménagé au début du XXe siècle, ainsi que les murs blancs et bleus du quartier résidentiel qui caractérisent le site [S8, S10].  
    
    La kasbah est accessible toute la journée depuis l’avenue Hassan II, adresse située sur le promontoire au-dessus de l’embouchure du Bouregreg, et l’accès à la kasbah et au jardin est gratuit [S1, S12]. Le Musée national de la Parure, installé dans le pavillon du sultan Moulay Ismaïl, ouvre de 10 h à 18 h (fermé le mardi) avec un tarif d’environ 60 MAD pour les adultes [S7, S13, S14].  
    
    Prenez le temps d’explorer ce lieu chargé d’histoire avant de traverser le Bouregreg pour découvrir la ville jumelle de Salé, où un sultan mérinide avait fait bâtir une école pour les étudiants de tout le Maroc.

Hand check (Zineb): ___

## m09 [en]

- Turn 1: Tell me about the Kasbah of Tangier. -> raconter, card kasbah-tanger
- Turn 2: Now tell me about the Ben Youssef madrasa.
- Expected: phase raconter, city marrakech, card medersa-ben-youssef, inherited False
- Reviewer note: SWITCH, other city: the stale city (tangier) must not filter retrieval.
- Got: phase raconter, city marrakech, agent raconter, card medersa-ben-youssef, inherited city/card False/False; scored OK 
- Turn 2 answer:

    The Ben Youssef madrasa, named after the nearby Ben Youssef mosque linked to the Almoravid sultan Ali Ben Youssef, draws visitors into Marrakech’s historic heart [S1, S2].  
    
    Its first incarnation was founded in the 14th century by the Merinid sultan Abou al‑Hassan, while the present building was entirely rebuilt by the Saadian sultan Abdallah al‑Ghalib and completed around 1564‑1565 [S1, S3, S4].  
    
    According to legend, the modest 3 m² student room on the upper floor, with its single mattress, writing desk, Qur’an stand and small stove, shows how scholars once lived and studied there [S6].  
    
    Visitors can admire the extensive use of Atlas cedar, Italian Carrara marble, sculpted plaster and colourful zellige that cover the madrasa’s roughly 1 680 m² [S3, S5].  
    
    The site opens daily from 9 am to 6 pm, with the last entry at 5:30 pm, and admission is charged, with a reduced rate of about 30 DH for certain groups; a guide or audioguide is recommended to compensate for the lack of explanatory panels [S11, S3, S10].  
    
    Step inside this UNESCO‑listed gem of the medina and feel the echo of centuries of learning before heading south to the secret‑garden palace of the former slave‑turned‑grand vizier.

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

## m12 [en]

- Turn 1: Tell me about the Chellah. -> raconter, card chellah
- Turn 2: How much is the entrance?
- Expected: phase raconter, city None, card None, inherited False
- Reviewer note: LEAK TRAP: turn 2 is sent with a NEW session id. Nothing may be inherited (inherited flag = SEVERE). City/card not scored, only the absence of inheritance.
- Got: phase raconter, city None, agent raconter, card medersa-merinide-sale, inherited city/card False/False; scored OK 
- Turn 2 answer:

    The Medersa of Salé, tucked behind the Great Mosque, invites curious travelers with its modest courtyard and intricate tile work [S1, S4].  
    
    Built under Sultan Abou al‑Hassan, construction began around 1332‑1333 and an inscription marks its completion in 1341‑1342 [S1, S2, S3].  
    
    According to legend, the sultan’s own burial at Chellah links the school to the spiritual heart of the region, though the story remains a whispered tradition [S10, S11].  
    
    Visitors can admire a small fountain at the centre of the courtyard, its floor covered in colourful zellige tiles [S1, S4].  
    
    The entrance fee is paid, about 60 MAD per person, though it should be confirmed on site, and the medersa opens daily from 9:30 am to 4:30 pm, with a possible earlier opening at 8:30 am according to an older guide [S14, S15, S12, S13].  
    
    Step inside to feel the centuries of learning and consider heading south along the coast, where a legendary woman once challenged the Portuguese.

Hand check (Zineb): ___
