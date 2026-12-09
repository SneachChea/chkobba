# Prises lisibles : une seule animation pour les deux joueurs

- **Intent :** les transitions sont sèches (le coup humain est instantané, la
  table se redessine d'un bloc) et la prise est invivable : on ne voit ni ce
  que la carte mange, ni qui ramasse. C'est le retour utilisateur du 2026-12-09.
- **Design :** un seul animateur `_animate_play(player, card, capture)` pour les
  deux joueurs. La carte jouée quitte sa main (la case source est vidée sans
  replier la main), vole ~290 ms avec ralenti à l'arrivée (18 images à 16 ms)
  et se pose à cheval sur la proie la plus basse — vingt pixels seulement, pour
  que rang et enseigne de chaque proie restent lisibles pendant la pause — ou
  sur sa case réservée pour une défausse. La cible est recalculée à chaque
  image : la case d'une défausse (ou une table qui se remet en page) n'a sa
  géométrie qu'après le layout Tk. Les proies sont surlignées (tag `captured`)
  pendant tout le vol, pause de lecture ~650 ms, puis le groupe (carte jouée +
  proies) s'envole en accélérant jusqu'au **dos supérieur du tas** du pli du
  preneur (~240 ms, voir `_draw_stack`) ; le coup n'est appliqué au moteur
  qu'ensuite, juste avant le rafraîchissement.
- **Annulation :** comme pour l'IA actuelle, annuler (nouvelle partie, fermeture)
  pendant le vol laisse le moteur intact — `_stop_play_animation` tue la
  chaîne d'`after` et détruit les widgets volants.
- **Approches écartées :** ne décrire la prise que dans le journal (ne suit pas
  le mouvement) ; fondre les cartes (pas d'alpha par widget en Tkinter) ;
  détruire les vues prises au départ de l'envol (replie la table, on les vide
  plutôt pour garder la mise en page).
- **Non-goals :** pas de vues persistantes de la table (elle se redessine
  toujours à plat après le coup), pas de nouvelle dépendance, moteur intact.
