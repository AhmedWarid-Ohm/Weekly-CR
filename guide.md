# Guide — Standup Automatique

Application qui lit tes commits git chaque matin et génère ton standup + tes rapports CR automatiquement.

---

## Ce que ça fait automatiquement

| Heure | Action |
|---|---|
| **Lun–Ven 09h00** | Lit les commits d'hier dans tes projets git → sauvegarde les tâches → crée le fichier CR du jour |
| **Vendredi 15h00** | Affiche le récap de toute la semaine (à lire dans le meeting) |
| **Vendredi 15h30** | Génère le rapport markdown de la semaine |

**Tu n'as rien à faire manuellement.** Une fenêtre s'ouvre automatiquement chaque matin.

---

## 1) Configuration des projets

Ouvre `config/settings.json` et renseigne tes projets :

```json
{
  "projects": ["B2B", "EC"],
  "watched_repos": [
    {"path": "C:/laragon/www/B2B/mon-projet", "project": "B2B"},
    {"path": "C:/laragon/www/Back-EC-V2",     "project": "EC"}
  ],
  "git_author": "ton-prenom"
}
```

- `watched_repos` : chemin vers chaque repo git à surveiller
- `git_author` : ton prénom ou email git pour filtrer uniquement tes commits
- Tu peux ajouter autant de repos que tu veux dans la liste

---

## 2) Activer les tâches automatiques (une seule fois)

Ouvre **PowerShell en administrateur** (`Win + X` → Terminal administrateur) et lance :

```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\ohm-service-k\Desktop\Weekly-CR\scripts\register_tasks.ps1"
```

Résultat attendu :
```
Taches planifiees creees avec succes :
  - WeeklyCR-AutoDaily      lun-ven  09h00  (standup automatique du matin)
  - WeeklyCR-FridayStandup  vendredi 15h00  (recap de la semaine)
  - WeeklyCR-DailyPrompt    lun-ven  15h00  (saisie manuelle)
  - WeeklyCR-WeeklySummary  vendredi 15h30  (rapport markdown)
```

Pour vérifier que les tâches sont bien enregistrées :
```powershell
schtasks /query /fo TABLE | findstr WeeklyCR
```

---

## 3) Fichiers générés

```
reports/
  2026-04-01/
    cr-daily-2026-04-01.md                 ← CR du jour (créé chaque matin)
  2026-04-03/   ← vendredi
    cr-daily-2026-04-03.md
    cr-weekly-2026-03-30-to-2026-04-03.md  ← CR de la semaine

data/
  entries.json                             ← toutes les tâches sauvegardées
```

---

## 4) Format du standup quotidien

Chaque matin une fenêtre affiche :

```
========================================================
  DAILY STANDUP — MERCREDI 1 AVRIL 2026
========================================================

Ce que j'ai fait :

  • [B2B] auth/webhook: accepte le format natif Salesforce
           (salesforce-webhook.service.ts, ...)

Blocages : Aucun pour l'instant.

--------------------------------------------------------
```

Tu lis ça dans ton daily meeting, c'est tout.

---

## 5) Format du récap vendredi

```
========================================================
  RÉCAP SEMAINE — Lundi 30 Mars → Vendredi 3 Avril
========================================================

Voici ce sur quoi j'ai travaillé cette semaine :

【 Lundi 30/3 】
  • [B2B] consumption: ajout query getMeters + enrichissement pdlsBySite

【 Mardi 31/3 】
  • [B2B] auth/webhook: support signature Salesforce native + mode bypass

【 Mercredi 1/4 】
  • [B2B] auth/webhook: accepte le format natif Salesforce

【 Jeudi 2/4 】
  • (aucune tâche enregistrée)

【 Vendredi 3/4 】
  • ...

--------------------------------------------------------
  Total : 3 tâche(s) sur 1 projet(s) cette semaine.
--------------------------------------------------------
```

---

## 6) Commandes manuelles (si besoin)

```powershell
# Voir les commits d'hier sans rien sauvegarder
.venv\Scripts\python.exe -m weekly_cr auto-daily --dry-run

# Sauvegarder les commits d'hier
.venv\Scripts\python.exe -m weekly_cr auto-daily

# Sauvegarder les commits d'une date précise
.venv\Scripts\python.exe -m weekly_cr auto-daily --date 2026-04-01

# Afficher le standup du jour
.venv\Scripts\python.exe -m weekly_cr standup

# Afficher le récap de la semaine
.venv\Scripts\python.exe -m weekly_cr standup --weekly
```
