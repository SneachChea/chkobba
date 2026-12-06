# Table et plis — plan d’implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan. Steps use checkbox syntax for tracking.

**But :** montrer la pioche, les plis et les chkobbas sur la table.

**Architecture :** `chkobba/gui.py` affiche l’état de `Game`. Le PNG est livré
avec `chkobba` et chargé une fois par fenêtre.

**Technique :** Python 3.10+, Tkinter et unittest, sans nouvelle dépendance.

**Conception :** `docs/superpowers/specs/2026-12-06-table-et-plis-design.md`.

## Vérifications

- [x] Ajouter des tests GUI : dos réellement chargé et marqueur
  après une chkobba de chaque joueur, puis aucun marqueur après changement de manche.
- [x] Exécuter les tests avant l’implémentation pour constater les échecs attendus.
- [x] Dans `chkobba/gui.py`, ajouter la pioche, les deux plis et leur rendu ;
  conserver la main de l’IA cachée et le jeu au clavier. Placer le PNG dans le
  paquet et ajuster la mise en page pour la taille minimale de fenêtre.
- [x] Exécuter toute la suite et vérifier que le PNG est inclus dans la roue.
- [x] Vérifier la disposition au minimum de fenêtre avec des chkobbas et deux
  rangées de cartes. La capture d’écran est indisponible sur cet affichage.
- [x] Après revue, vérifier que les deux rangées ne sont pas rognées et que
  la première carte de chkobba chevauche bien le dos du pli.
