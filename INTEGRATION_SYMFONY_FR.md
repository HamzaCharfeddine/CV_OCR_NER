# Documentation Intégration
## API Analyse de CV - Version 1.0

---

## Vue d'Ensemble

Construire une API qui permet d'extraire automatiquement les informations structurées d'un CV au format PDF.


### Structure de la Réponse (Succès)

```json
{
  "success": true,
  "data": {
    "personal_info": {
      "name": "Jean Dupont",
      "email": "jean.dupont@email.com",
      "location": "Paris, France"
    },
    "education": [
      {
        "degree": "Master Informatique",
        "institution": "Université Paris-Saclay",
        "graduation_year": "2020"
      },
      {
        "degree": "Licence Informatique",
        "institution": "Université Paris Diderot",
        "graduation_year": "2018"
      }
    ],
    "experience": [
      {
        "position": "Développeur Backend",
        "company": "Société XYZ",
        "duration": "2 ans"
      },
      {
        "position": "Stagiaire Développeur",
        "company": "Entreprise ABC"
      }
    ],
    "skills": [
      "Python",
      "SQL",
      "Docker",
      "Git",
      "Machine Learning"
    ]
  },
  "metadata": {
    "filename": "cv_jean_dupont.pdf",
    "text_length": 2456,
    "raw_entity_count": 34
  }
}
```

### 2.5 Description des Champs

#### `personal_info` (object)
- **`name`** (string|null): Nom complet du candidat
- **`email`** (string|null): Adresse email
- **`location`** (string|null): Localisation (ville, pays)

#### `education` (array)
Liste des formations. Chaque élément peut contenir:
- **`degree`** (string, optionnel): Intitulé du diplôme
- **`institution`** (string, optionnel): Nom de l'établissement
- **`graduation_year`** (string, optionnel): Année d'obtention

⚠️ **Note:** Certains champs peuvent être absents si non détectés dans le CV.

#### `experience` (array)
Liste des expériences professionnelles. Chaque élément peut contenir:
- **`position`** (string, optionnel): Intitulé du poste
- **`company`** (string, optionnel): Nom de l'entreprise
- **`duration`** (string, optionnel): Durée (ex: "3 ans")

#### `skills` (array)
Liste des compétences (array de strings).

#### `metadata` (object)
Informations techniques:
- **`filename`**: Nom du fichier uploadé
- **`text_length`**: Nombre de caractères extraits
- **`raw_entity_count`**: Nombre d'entités brutes détectées