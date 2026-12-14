# Aramán en chiffres
Stats de fan sur la campagne 4 de Critical Role. Données : [The Omen Archive](https://www.omenarchive.com).

## Publier
1. Créer un dépôt GitHub public et y envoyer `index.html`, `data.js`, `build.py`, `README.md` et le dossier `img/`.
2. Settings > Pages > Deploy from a branch > `main` / `(root)`.

Ne pas envoyer le fichier `.ods` (données brutes).

## Mettre à jour
`pip install pandas odfpy` puis `python build.py chemin/vers/les/ods`, et envoyer le nouveau `data.js`.

## Avatars
`img/<prénom en minuscules>.jpg` (ex. `img/thimble.jpg`). Sans image, l'initiale s'affiche.
