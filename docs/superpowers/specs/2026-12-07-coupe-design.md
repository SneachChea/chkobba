# La coupe en début de manche

Le joueur qui ne distribue pas regarde la carte de coupe avant la donne.
S’il la garde, il reçoit deux cartes de plus ; s’il la pose, elle devient
l’une des quatre cartes de la table. Chaque main finit avec trois cartes.
Le joueur qui a coupé joue en premier et les rôles alternent à la manche suivante.

Le moteur attend la décision avant de distribuer, plutôt que de proposer une
carte après une donne déjà faite. Une table avec trois cartes de même valeur
entraîne une nouvelle coupe par le même joueur, sans avancer le score ni la manche.
L’IA choisit selon son niveau : Facile au hasard, Moyen et Difficile selon la
valeur stratégique de la seule carte tirée ; sa face est visible par l’humain
seulement si l’IA la pose sur la table.
