# Mise au propre du repo (uv + README) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rendre le repo installable avec uv et son README accueillant, sans toucher au code du jeu.

**Architecture:** Aucun changement de code. Un `pyproject.toml` minimal fait du dossier un projet uv (`uv run chkobba`), le `.gitignore` existant est complété, le README est réécrit pour un humain avec uv en premier chemin.

**Tech Stack:** uv (Astral), `pyproject.toml` avec le backend `uv_build`, Tkinter.

**Spec:** design court approuvé en conversation le 2026-12-06 (pas de fichier spec distinct).

## Global Constraints

- Aucune dépendance runtime ; Python `>= 3.10` (README actuel : « 3.10 ou plus récent, testé avec 3.13 »).
- Aucune modification de `chkobba/` ni de `tests/`.
- Tout texte utilisateur en français (convention du repo).
- Commits conventionnels en français (`chore:`, `feat:`, `docs:`), un par tâche.
- `uv.lock` se commit ; il ne va PAS dans `.gitignore`.

## Review Focus

- `uv sync` échoue si le backend uv ne trouve pas le paquet à plat à la racine → vérif de la tâche 2.
- Ignorer `uv.lock` par erreur → `git check-ignore` de la tâche 1.
- README avec des commandes qui ne marchent pas → les commandes du README sont exactement celles vérifiées en tâche 2.
- Tkinter absent (Linux, Python système) → ligne de repli `python3-tk` conservée dans le README.
- Tests GUI sans affichage → variante `xvfb-run` conservée dans le README.

---

### Task 1: .gitignore complété

**Files:**
- Modify: `.gitignore`

**Interfaces:** aucun — fichier terminal.

- [ ] **Step 1: Étendre `.gitignore`** — ajouter sous les lignes existantes : `.venv/`, `venv/`, `.env`, `.coverage`, `htmlcov/`, `build/`, `dist/`, `*.egg-info/`, `.DS_Store`, `.idea/`, `.vscode/`. Ne pas toucher à `.superpowers/`, ne pas ignorer `uv.lock`.

- [ ] **Step 2: Vérifier** — `git check-ignore -v .venv uv.lock` : `.venv` ressort, `uv.lock` non. `git status --short` propre.

- [ ] **Step 3: Commit** — `git add .gitignore` puis `git commit -m "chore: gitignore pour uv et artefacts locaux"`

### Task 2: pyproject.toml (projet uv)

**Files:**
- Create: `pyproject.toml`

**Interfaces:**
- Produces: commande console `chkobba` (`chkobba.gui:main`) ; projet installable par `uv sync`.

- [ ] **Step 1: Écrire `pyproject.toml`** :

```toml
[project]
name = "chkobba"
version = "0.1.0"
description = "Jeu de Chkobba à deux joueurs contre une IA, en Python/Tkinter."
readme = "README.md"
requires-python = ">=3.10"
dependencies = []

[project.scripts]
chkobba = "chkobba.gui:main"

[build-system]
requires = ["uv_build>=0.13.13,<0.14"]
build-backend = "uv_build"

[tool.uv.build-backend]
module-name = "chkobba"
module-root = ""
```

- [ ] **Step 2: Vérifier** — installer uv si absent (`curl -LsSf https://astral.sh/uv/install.sh | sh`), puis `uv sync` (succès, crée `uv.lock` et `.venv/`), puis `uv run python -m unittest discover -s tests -v` : tous les tests passent ; `.venv/bin/chkobba` existe.

- [ ] **Step 3: Commit** — `git add pyproject.toml uv.lock` puis `git commit -m "feat: projet uv minimal"`

### Task 3: README pour humains

**Files:**
- Modify: `README.md` (réécriture complète)

**Interfaces:**
- Consumes: `uv run chkobba` de la tâche 2 ; les règles de l'ancien README, inchangées.

- [ ] **Step 1: Réécrire le README** — titre, intro de deux phrases qui donne envie ; « Démarrer (recommandé) » : `curl -LsSf https://astral.sh/uv/install.sh | sh` (Windows : `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`) puis `uv run chkobba` ; « Sans uv » : `sudo apt install python3-tk` puis `python3 -m chkobba` ; « Les règles » : les 10 points de l'ancien README repris tels quels, mieux aérés ; « L'interface » : les points existants ; « Tests » : `uv run python -m unittest discover -s tests -v` et variante `xvfb-run` ; « Structure » ; « Limites volontaires ». En français.

- [ ] **Step 2: Vérifier** — relire : chaque commande du README est celle vérifiée en tâche 2 ; aucune règle du jeu n'a changé.

- [ ] **Step 3: Commit** — `git add README.md` puis `git commit -m "docs: readme pour humains, uv en premier chemin"`
