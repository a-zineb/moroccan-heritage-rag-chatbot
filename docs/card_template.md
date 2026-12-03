# Modèle de fiche monument

Chaque monument = un fichier Markdown dans `data/knowledge_base/<ville>/<id>.md`.
Le haut du fichier (entre les `---`) contient les métadonnées, utilisées pour filtrer
la recherche et afficher la carte. Le bas contient le texte, découpé en sections.

---

## Règles d'écriture

1. **Vos propres mots.** Ne jamais copier un texte de Wikipédia, d'un guide ou d'un site.
2. **Deux sources pour chaque fait important** (date, personnage, événement). Une source suffit pour une légende, puisqu'on la présente comme une légende.
3. **Faits et légendes séparés.** Un fait va dans `## Faits`, une légende dans `## Légendes`. Si les historiens ne sont pas d'accord, l'écrire dans `## Faits` avec « selon… / d'autres pensent… ».
4. **Chaque fait cite ses sources** avec leur numéro : `[S1]`, `[S1, S2]`.
5. **Infos pratiques datées.** Horaires et tarifs changent : renseigner `last_verified`.
6. **Ton neutre et respectueux** sur la religion, l'histoire et la politique. Pas de clichés folkloriques.
7. **Images libres de droits uniquement** (Wikimedia Commons ou vos propres photos), avec auteur et licence.

---

## Champs des métadonnées

| Champ | Obligatoire | Description |
|---|---|---|
| `id` | oui | Identifiant unique, minuscules et tirets : `tour-hassan` |
| `name` | oui | Nom du monument, en français |
| `city` | oui | Une des 6 villes : `tangier`, `chefchaouen`, `fes`, `rabat-sale`, `el-jadida`, `marrakech` |
| `activities` | oui | Un ou plusieurs : `histoire_monuments`, `gastronomie`, `artisanat`, `nature`, `spiritualite`, `culture_festivals` |
| `profiles` | oui | Un ou plusieurs : `famille`, `couple`, `aventurier`, `passionne_histoire` |
| `latitude`, `longitude` | oui | Coordonnées pour la carte |
| `preview` | oui | Une phrase d'accroche (aperçu au survol sur la carte) |
| `leads_to` | non | `id` de la fiche suivante dans le parcours |
| `bridge` | si `leads_to` | Phrase qui fait le lien vers la suite |
| `image` | non | Nom du fichier image |
| `image_credit`, `image_license`, `image_source` | si `image` | Auteur ("Auteur, via Wikimedia Commons"), licence libre (CC0, domaine public, CC BY, CC BY-SA) + lien, page Commons du fichier |
| `sources` | oui | Liste numérotée des sources |
| `last_verified` | oui | Date de vérification des infos pratiques |

---

## Fiche vide à copier

```markdown
---
id:
name:
city:
activities: []
profiles: []
latitude:
longitude:
preview: ""
leads_to:
bridge: ""
image:
image_credit:
image_license:
image_source:
sources:
  - id: S1
    title: ""
    url: ""
  - id: S2
    title: ""
    url: ""
last_verified:
---

## Faits
- Fait 1. [S1, S2]
- Fait 2. [S1]

## Légendes
- Légende (présentée comme telle). [S2]

## Infos pratiques
- Horaires :
- Tarif :
- Accès :
- Meilleure période :
- Étiquette :
```

---

## Exemple (structure seulement)

Les faits ci-dessous viennent de nos premières recherches. Les infos pratiques et les
sources marquées `[À VÉRIFIER]` doivent être complétées avant d'intégrer la fiche.

```markdown
---
id: kasbah-oudayas
name: Kasbah des Oudayas
city: rabat-sale
activities: [histoire_monuments]
profiles: [passionne_histoire, couple, famille]
latitude: [À VÉRIFIER]
longitude: [À VÉRIFIER]
preview: "Des exilés devenus corsaires, et une république au bord du fleuve."
leads_to: [id de la fiche suivante, El Jadida]
bridge: "Plus au sud sur la côte, une femme devient légende."
image: [À VÉRIFIER]
image_credit: [À VÉRIFIER]
image_license: [À VÉRIFIER]
image_source: [À VÉRIFIER]
sources:
  - id: S1
    title: "Republic of Salé — Wikipedia"
    url: "https://en.wikipedia.org/wiki/Republic_of_Sal%C3%A9"
  - id: S2
    title: "The corsair state of Rabat-Salé — UK National Archives"
    url: "https://www.nationalarchives.gov.uk/explore-the-collection/stories/the-corsair-state-of-rabat-sal%C3%A9/"
last_verified: [À VÉRIFIER]
---

## Faits
- La kasbah domine l'embouchure du Bouregreg, face à Salé. [S1]
- Des Morisques expulsés d'Espagne en 1609-1610 se sont installés à Rabat et Salé. [S1, S2]
- En 1627, Rabat et Salé ont formé une cité-État corsaire, la République du Bouregreg. [S1]

## Légendes
- (aucune pour cette fiche)

## Infos pratiques
- Horaires : [À VÉRIFIER]
- Tarif : [À VÉRIFIER]
- Accès : [À VÉRIFIER]
- Meilleure période : [À VÉRIFIER]
- Étiquette : [À VÉRIFIER]
```
