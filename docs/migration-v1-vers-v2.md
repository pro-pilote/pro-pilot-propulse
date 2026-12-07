# Procédure Standard — Migration Pro-Pilot v1 (pré-17/11/2026) vers v2 (Broker)

> **Usage** : à appliquer pour tout partenaire ou collaborateur dont l'espace local Pro-Pilot a été installé par clone Git avant le **17 novembre 2026** (commit refactor v1 → v2 unifiant `outils/` vers `skills/` et supprimant le socle statique local).

---

## 1. Symptômes & Périmètre d'Identification

Un poste est concerné s'il présente au moins l'un des signes suivants :
1. **`403 Forbidden` sur `https://api-pro-web.propulse-lab.com`** malgré une reconnexion sur `https://pro-pilot.propulse-lab.com/`.
2. **Refus d'écriture/lecture de `.env` par Claude Desktop / Claude Code** (*« réglages d'autorisation ont refusé... »*).
3. **Présence locale de reliquats v1** :
   - `.git/` (clone complet historique)
   - `outils/pro-web-uploader/` (`variables.md`, `erreurs-connues.md`, `specificites.md`)
   - `.claude/skills/pro-web/SKILL.md`
   - `.claude/settings.json` contenant `"Read(.pro-pilot/**)"` et `"deny": ["Read(.env)", ...]`
4. **Refus de Claude d'écraser `CLAUDE.md` et `.claude/commands/`** lors du collage du prompt portail à cause de modifications locales non commitées dans le dépôt Git.

---

## 2. Pourquoi la mise à jour automatique ne s'est pas faite seule

1. **Socle v1 100 % statique local** : avant le 17/11/2026, `CLAUDE.md`, `.claude/commands/pro-web.md` et `.claude/skills/pro-web/SKILL.md` embarquaient toute la documentation statique (avec `https://api-pro-web.propulse-lab.com` et `outils/pro-web-uploader/` en dur) sans chargeur dynamique `` !`curl -fsSL ...` `` ni vérification `skills/manifest.json`.
2. **`.claude/settings.json` v1 bloquant `.env`** : 13 des 14 dépôts historiques contenaient un `.claude/settings.json` interdisant l'accès à `.env`.
3. **Protection Git locale de Claude** : sur un clone `.git` contenant des modifications locales non commitées, Claude sautait volontairement l'écrasement de `CLAUDE.md` et `.claude/commands/`.
4. **Bloc d'onboarding historique interrompu à `.env`** : jusqu'au durcissement de `buildClaudePrompt`, le téléchargement `.env` passait avant les chargeurs avec `exit 1` en cas de refus, et la purge ne visait pas `.claude/skills/pro-web/` ni `.claude/settings.json`.

---

## 3. Kit 15 secondes à envoyer sur Slack + PJ `handoff-pro-pilot-<slug>.md`

Avant l'envoi, adapter les paramètres selon `config/partners-registry.json` (`<slug>`, `<Nom Partenaire>`, `<partnerId>`, et `INSTALL_PRO_BLOCKS=1` si `12`/`25`/`26`, `INSTALL_PRO_FULFI=1` si `2`).

### A. Message Slack court (15 secondes de lecture)

```text
Merci pour ton retour, tout est clair ! Ton dossier local gardait d'anciens fichiers d'avant notre migration du 17/11 (`.claude/settings.json` qui bloquait `.env`, `outils/pro-web-uploader/` et un vieux clone Git qui empêchait Claude de mettre à jour tes commandes).

Je t'ai mis le handoff complet en PJ (zéro perte de données, ton ancien dossier est archivé intact) :
1. Lance le petit bloc **Terminal** de la PJ (5 sec — il garde ton `.env` Broker si déjà présent et crée un `pro-pilot-<slug>` tout propre).
2. Ouvre le nouveau dossier `pro-pilot-<slug>` dans **Claude Desktop > onglet Code** et glisse-lui la PJ (ou copie-colle l'étape 2) pour le contrôle + reprise de tes brouillons.

Dis-moi dès que le test final passe en 200 !
```

### B. Contenu complet de la PJ `handoff-pro-pilot-<slug>.md`

````markdown
# Handoff — Migration propre `pro-pilot-<slug>` (<Nom Partenaire>, `partnerId=<partnerId>`)

> **Objectif** : basculer vers un espace Pro-Pilot léger et à jour, sans les reliquats pré-17/11 (`.git`, `.claude/settings.json`, `.claude/skills/`, `outils/pro-web-uploader/`), tout en conservant ton `.env` Broker fonctionnel et ton ancien dossier archivé intact.

---

## Étape 1 — Pour l'utilisateur (5 secondes dans Terminal)

Ouvre **Terminal** sur ton Mac (ou **Git Bash** sous Windows) et copie-colle ce bloc entier :

```bash
(
  set -e
  SLUG="<slug>"
  INSTALL_PRO_BLOCKS=0   # Mettre 1 uniquement pour partnerId 12, 25 ou 26
  INSTALL_PRO_FULFI=0    # Mettre 1 uniquement pour partnerId 2 (et permission pro-fulfi)
  SRC="$HOME/Documents/pro-pilot-$SLUG"
  ARCHIVE="$HOME/Documents/pro-pilot-$SLUG-archive-$(date +%Y%m%d)"
  NEW="$HOME/Documents/pro-pilot-$SLUG-new"
  BASE="https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main"

  [ -d "$SRC" ] || { echo "ERREUR : $SRC introuvable (adapte SRC si ton dossier est ailleurs)"; exit 1; }
  [ ! -e "$ARCHIVE" ] || { echo "ERREUR : $ARCHIVE existe déjà"; exit 1; }
  [ -s "$SRC/.env" ] || { echo "ERREUR : .env manquant dans $SRC — reconnecte-toi sur https://pro-pilot.propulse-lab.com/ et exécute la commande .env dans Terminal avant de relancer."; exit 1; }

  rm -rf "$NEW" && mkdir -p "$NEW/.claude/commands"
  cp "$SRC/.env" "$NEW/.env" && chmod 600 "$NEW/.env"
  grep -q "pro-pilot.propulse-lab.com/api/pro-web" "$NEW/.env" || {
    echo "ERREUR : .env non-Broker — connecte-toi 1 fois sur https://pro-pilot.propulse-lab.com/, lance la commande curl /api/setup-env dans Terminal puis relance ce bloc."
    rm -rf "$NEW"
    exit 1
  }

  curl -fsSL -m 15 "$BASE/CLAUDE.md" -o "$NEW/CLAUDE.md"
  curl -fsSL -m 15 "$BASE/skills/_loaders/pro-web.md" -o "$NEW/.claude/commands/pro-web.md"
  curl -fsSL -m 15 "$BASE/skills/_loaders/learn.md" -o "$NEW/.claude/commands/learn.md"
  curl -fsSL -m 15 "$BASE/skills/_loaders/pro-pilot-env.sh" -o "$NEW/.claude/pro-pilot-env.sh"
  [ -s "$NEW/CLAUDE.md" ] && [ -s "$NEW/.claude/commands/pro-web.md" ] && [ -s "$NEW/.claude/commands/learn.md" ] && [ -s "$NEW/.claude/pro-pilot-env.sh" ]

  if [ "$INSTALL_PRO_BLOCKS" -eq 1 ]; then
    curl -fsSL -m 15 "$BASE/skills/_loaders/pro-blocks.md" -o "$NEW/.claude/commands/pro-blocks.md"
    [ -s "$NEW/.claude/commands/pro-blocks.md" ]
  fi
  if [ "$INSTALL_PRO_FULFI" -eq 1 ]; then
    curl -fsSL -m 15 "$BASE/skills/_loaders/pro-fulfi.md" -o "$NEW/.claude/commands/pro-fulfi.md"
    [ -s "$NEW/.claude/commands/pro-fulfi.md" ]
  fi

  mv "$SRC" "$ARCHIVE" && mv "$NEW" "$SRC"
  echo "MIGRATION_OK — ancien dossier archivé dans $ARCHIVE"
)
```

- Si le Terminal affiche **`MIGRATION_OK`** : passe à l'étape 2.
- En cas d'erreur : ton dossier actuel n'a pas été modifié.

> **Variante Windows (sans Git Bash)** : renomme manuellement `Documents\pro-pilot-<slug>` en `pro-pilot-<slug>-archive` dans l'Explorateur Windows, crée un dossier vide `pro-pilot-<slug>`, connecte-toi sur `https://pro-pilot.propulse-lab.com/` et colle le nouveau prompt dans **Claude Desktop > onglet Code** (puis exécute l'Étape 2 en pointant vers le dossier archivé).

---

## Étape 2 — Instructions de reprise pour Claude

> Ouvre une **nouvelle conversation** dans **Claude Desktop > onglet Code > dossier `~/Documents/pro-pilot-<slug>`**, puis glisse ce fichier (ou copie-colle ce bloc) :

Je viens de migrer mon espace Pro-Pilot <Nom Partenaire> (`partnerId=<partnerId>`) vers un dossier propre. Mon ancien dossier a été archivé intact dans `~/Documents/pro-pilot-<slug>-archive-<AAAAMMJJ>`.

Exécute ce handoff dans l'ordre, **sans jamais afficher ni recopier les secrets de `.env`** :

1. **Contrôle santé du nouvel espace** : vérifie la présence de `.env`, `CLAUDE.md`, `.claude/commands/pro-web.md`, `.claude/commands/learn.md` et `.claude/pro-pilot-env.sh` (+ `pro-blocks.md`/`pro-fulfi.md` si éligible), ainsi que l'absence de `.git/`, `.claude/settings.json`, `.claude/skills/` et `outils/`.
2. **Contrôle permissions globales (lecture seule)** : vérifie si `~/.claude/settings.json` existe et contient une règle `"deny"` visant `.env`. Ne modifie pas ce fichier : signale-le-moi simplement s'il y en a une.
3. **Audit de l'archive (lecture seule)** : inspecte le dossier archivé et présente-moi une liste courte de :
   - mes fichiers de travail personnels à éventuellement rapatrier (brouillons HTML, `.tmp/`, images, exports PDF, notes perso hors ancien socle) ;
   - mes éventuelles modifs locales qui étaient dans l'ancien `CLAUDE.md`, `.claude/commands/` ou `outils/pro-web-uploader/erreurs-connues.md` pour voir si quelque chose mérite un `/learn`.
   - **Interdiction stricte** : ne recopie jamais `.git/`, `.claude/settings.json`, `.claude/skills/`, `outils/`, l'ancien `CLAUDE.md` ni l'ancien `.env`.
4. **Test de connexion Pro Web (lecture seule)** : passe par `/pro-web` (chargeur `.claude/pro-pilot-env.sh` + Broker) pour lister les sites <Nom Partenaire> et me confirmer que l'appel répond `HTTP 200` sans blocage `.env`.
````

---

## 4. Checklist post-migration

- [ ] Appel lecture seule `/pro-web` (`GET /api/pro-web/websites` ou `/api/repo`) retourne `HTTP 200` via `https://pro-pilot.propulse-lab.com/api/pro-web`.
- [ ] Aucun reliquat `.git/`, `.claude/settings.json`, `.claude/skills/` ou `outils/` dans le dossier actif.
- [ ] Ancien dossier conservé intact en archive (aucune perte de brouillons `.tmp/`).
- [ ] Aucun jeton ou secret `.env` affiché dans le fil Claude ou Slack.
