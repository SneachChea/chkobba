# Coups de l’IA et cartes de chkobba

- Dans le pli, remplacer l’étiquette par une miniature inclinée de la carte :
  coins adoucis, rang, enseigne et léger chevauchement.
- L’IA révèle uniquement la carte jouée, qui glisse de sa main jusqu’à la table.
  Les cartes choisies pour la prise sont surlignées pendant la pause de lecture.
  Le coup dure environ une seconde avant de rendre la main ; une défausse
  rejoint la table normalement.
- L’alternative d’un affichage dans le journal seul ne permet pas de suivre le
  mouvement ; révéler toute la main montrerait aussi les cartes futures.
- Garder Tkinter sans dépendance supplémentaire, le calcul du coup dans le
  moteur et les commandes disponibles après l’animation.
