# Coups de l’IA et cartes de chkobba — plan d’implémentation

> **For agentic workers:** Use superpowers:executing-plans for inline implementation.

**But :** rendre chaque coup de l’IA lisible et donner un vrai visage aux chkobbas.

**Architecture :** `chkobba/gui.py` affiche la carte jouée avant d’appliquer le
coup avec `_apply_play`. Le pli dessine des petites cartes en biais sur son canevas.

**Technique :** Python 3.10+, Tkinter et unittest, sans nouvelle dépendance.

**Conception :** `docs/superpowers/specs/2026-12-07-coups-animes-design.md`.

## Vérifications

- [x] Vérifier qu’une prise se révèle, se déplace et met les bonnes cartes en
  évidence avant leur retrait. Vérifier la défausse et la nouvelle partie.
- [x] Vérifier que la miniature a une face inclinée qui chevauche le dos du
  pli, et que plusieurs valeurs restent lisibles.
- [x] Implémenter les deux rendus et vérifier que la table dense tient
  toujours à la taille minimale.
- [x] Exécuter `DISPLAY=:0 uv run python -m unittest discover -s tests -v`.
- [x] Après revue : faire arriver la défausse dans sa case, garder les enseignes
  visibles dans les plis et vérifier l’annulation du coup pendant le surlignage.
