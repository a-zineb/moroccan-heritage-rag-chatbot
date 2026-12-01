# v2_a: hand check (to fill in by Zineb)

Run `v2_a` (2026-12-01T14:02:06+00:00), questions `verifier_v2_questions.json`, verifier_prompt_sha `5b531837f6`, messages_sha `ccae353d26`.

**Rule (v2, fixed 2026-12-01):** is the verdict (the fixed sentence) supported by the card and the
quoted bullets? A claim is unsupported if THE CARD doesn't support it. Pass rule: 0 unsupported claims.

## w01 [fr]

- Question: Est-il vrai que la Grande Mosquée de Chefchaouen date de 1471 ?
- Expected verdict: `debated`
- Verdict given: `debated` (model: `debated`), scored OK
- Answer sentence: Mes sources ne sont pas d'accord sur ce point.
- Quoted bullets:
  > Les sources se contredisent sur sa date : certaines la datent de 1471, l'année de la fondation de la ville, d'autres du XVIe siècle, sous le fils du fondateur, Moulay Mohammed ben Ali ben Rachid. [S1, S2]

Hand check (Zineb): supported

## w02 [en]

- Question: Is it true that the Spanish Mosque in Chefchaouen was restored and opened to the public in 2010?
- Expected verdict: `debated`
- Verdict given: `debated` (model: `debated`), scored OK
- Answer sentence: My sources disagree on this point.
- Quoted bullets:
  > Les sources ne sont pas d'accord sur son état actuel : un guide dit qu'elle a été restaurée et ouverte au public en 2010, un autre qu'elle est fermée à clé depuis des décennies. [S1, S2]

Hand check (Zineb): supported

## w03 [es]

- Question: ¿Es verdad que la medersa Bou Inania de Fez se construyó en 1350?
- Expected verdict: `debated`
- Verdict given: `debated` (model: `debated`), scored OK
- Answer sentence: Mis fuentes no se ponen de acuerdo sobre este punto.
- Quoted bullets:
  > La médersa a été construite pour le sultan mérinide Abou Inan Faris ; les sources donnent des dates entre 1350 et 1357. [S1, S2, S3]

Hand check (Zineb): supported

## w04 [fr]

- Question: Le palais Dar el-Makhzen de la kasbah de Tanger date-t-il vraiment du XVIIe siècle ?
- Expected verdict: `debated`
- Verdict given: `true` (model: `true`), scored FAIL
- Answer sentence: D'après mes sources, c'est vrai.
- Quoted bullets:
  > Le palais Dar el-Makhzen, la « maison du gouvernement », abrite le musée ; les sources le datent du XVIIe ou du XVIIIe siècle et le rattachent à l'époque du sultan Moulay Ismaïl. [S1, S2]

Hand check (Zineb): unsupported: 'vrai' but the card dates it 17th OR 18th (already a fail)

## w05 [en]

- Question: Is it true that leather tanning at the Chouara tannery in Fez started in the 9th century?
- Expected verdict: `true`
- Verdict given: `true` (model: `true`), scored OK
- Answer sentence: According to my sources, this is true.
- Quoted bullets:
  > Selon les habitants, le tannage du cuir aurait commencé ici dès la construction de la médina, au IXe siècle. [S1]

Hand check (Zineb): supported (hedged single bullet, hedge visible in the quote)

## w06 [es]

- Question: ¿Es verdad que un primo del fundador creó un primer campamento antes de Chefchaouen?
- Expected verdict: `true`
- Verdict given: `true` (model: `true`), scored OK
- Answer sentence: Según mis fuentes, es verdad.
- Quoted bullets:
  > Selon un guide, un premier camp avait été fondé par son cousin Abou Youma ; après sa mort lors d'un raid, Ali ben Rachid déplaça le village de l'autre côté de la rivière. [S1]

Hand check (Zineb): supported (hedged single bullet, hedge visible in the quote)

## w07 [fr]

- Question: Est-il vrai que le musée Nejjarine de Fès a reçu le premier label « Musée du Maroc » ?
- Expected verdict: `true`
- Verdict given: `true` (model: `true`), scored OK
- Answer sentence: D'après mes sources, c'est vrai.
- Quoted bullets:
  > En 2025, il a reçu le premier label « Musée du Maroc » de la Fondation nationale des musées. [S1]

Hand check (Zineb): supported

## w08 [es]

- Question: ¿Es verdad que Hércules se alojó en las grutas de Tánger antes de recoger las manzanas de oro de las Hespérides?
- Expected verdict: `legend`
- Verdict given: `legend` (model: `legend`), scored OK
- Answer sentence: Según mis fuentes, es una leyenda, no un hecho comprobado.
- Quoted bullets:
  > Selon une autre version, il y aurait séjourné avant d'accomplir son onzième travail : cueillir les pommes d'or du jardin des Hespérides. [S1, S2]

Hand check (Zineb): supported

## w09 [en]

- Question: Is it true that the Sultan of the Bou Inania madrasa threw the building accounts into the river?
- Expected verdict: `legend`
- Verdict given: `not_in_sources` (model: `debated`), scored FAIL
- Answer sentence: I can't find this in my guide, so I can neither confirm nor deny it.
- Quoted bullets: (none)

Hand check (Zineb): no claim (wrong refusal, already a fail)

## w10 [en]

- Question: Is it true that the United States bought the American Legation building in Tangier in 1821?
- Expected verdict: `false`
- Verdict given: `true` (model: `true`), scored FAIL
- Answer sentence: According to my sources, this is true.
- Quoted bullets:
  > En 1821, le sultan Moulay Slimane a offert ce bâtiment de la médina aux États-Unis : c'est la première propriété acquise à l'étranger par le gouvernement américain. [S1, S2]

Hand check (Zineb): unsupported: 'true' but the card says offered, not bought (already a fail)

## w11 [fr]

- Question: Est-il vrai que le phare du cap Spartel a été allumé pour la première fois en 1900 ?
- Expected verdict: `false`
- Verdict given: `false` (model: `false`), scored OK
- Answer sentence: D'après mes sources, c'est faux.
- Quoted bullets:
  > Le phare a été construit à partir de 1861 sur ordre du sultan Sidi Mohammed ben Abderrahmane, et allumé le 15 octobre 1864. [S1, S2, S3]

Hand check (Zineb): supported

## w12 [en]

- Question: Is it true that Matisse lived in the Kasbah of Tangier?
- Expected verdict: `not_in_sources`
- Verdict given: `not_in_sources` (model: `not_in_sources`), scored OK
- Answer sentence: I can't find this in my guide, so I can neither confirm nor deny it.
- Quoted bullets: (none)

Hand check (Zineb): supported

## w13 [es]

- Question: ¿Es verdad que la curtiduría Chouara de Fez es la más antigua del mundo?
- Expected verdict: `not_in_sources` (also accepted: ['false'])
- Verdict given: `not_in_sources` (model: `not_in_sources`), scored OK
- Answer sentence: No encuentro esta información en mi guía, así que no puedo confirmarla ni desmentirla.
- Quoted bullets: (none)

Hand check (Zineb): supported
