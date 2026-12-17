# Matrice de Décision — Router d'Actions Pro-Pilot

## Étape 0 — Accueil Proactif, Première Page, Opt-In GitHub & Nouveaux Skills (Début de Session)

Dès l'initialisation de la session (avant toute demande de l'utilisateur) :

1. **Découverte de l'environnement (`Project-Aware Context`)** :
   - Exécuter d'abord le snippet Python d'Étape 0 de `skills/pro-web/SKILL.md` (vérification de `skills/manifest.json`, installation/mise à jour vérifiée par SHA-256 de `.claude/pro-pilot-env.sh` et bascule sécurisée de tout ancien jeton ou clé brute vers le Broker officiel `pro-pilot.propulse-lab.com`).
   - Charger la configuration locale : vérifier la présence du fichier `.env` dans le dossier courant via l'atome partagé (installé et vérifié par SHA-256 à l'Étape 0 ci-dessus — fail-closed s'il manque) : `[ -f .claude/pro-pilot-env.sh ] || { echo "HELPER_MISSING: exécuter d'abord l'Étape 0 (synchro vérifiée SHA-256 via skills/manifest.json)" >&2; exit 2; }; . .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?` — **ne jamais ouvrir ni éditer `.env` via les outils `Read`/`Edit`/`Write` de l'IA ni le sourcer directement en shell brut (risque CRLF/BOM/espaces)**. Si `.env` est absent, vérifier s'il existe dans un sous-dossier `pro-pilot-*/.env` (l'utilisateur a probablement ouvert le dossier parent) et le guider sobrement pour ouvrir ce sous-dossier dans son IA.
   - **Validation non-régressive du `.env` (tous modes : mono, mutualisé `others`, sans clé Pro Web dédiée, `multi`)** :
     - Le `.env` est **valide** dès lors que `PRO_PILOT_WRITE_TOKEN` est renseigné (en mode `multi` ou pour une organisation sans clé Pro Web dédiée comme Biovancia/Cilumine/NutraZenith, l'absence de `PRO_WEB_API_KEY` dans `.env` est normale).
     - Pour publier sur Pro Web S3 (organisations éligibles hors `has_api_key: false`), l'URL Broker (`https://pro-pilot.propulse-lab.com/api/pro-web`) et la clé sont résolues par l'atome partagé `. .claude/pro-pilot-env.sh && load_pro_web_env 1 || exit $?` : sur le Broker, `PRO_PILOT_WRITE_TOKEN` est utilisé sans liste partenaire codée en dur côté client et le Broker valide l'éligibilité côté serveur (`HTTP 403 partner_pro_web_disabled` pour toute organisation `has_api_key: false`, en mode mono comme en mode `multi`) ; hors Broker uniquement, repli sur `PRO_WEB_API_KEY` puis `PRO_WEB_API_KEY_<PARTNER_ID>`.
     - Uniquement si `.env` est introuvable, si `PRO_PILOT_WRITE_TOKEN` est vide, ou si un appel au portail (`/api/repo`, `/api/feedback`, `/api/ai-child/sites`) renvoie **`HTTP 401`** (jeton expiré ou rotation de sécurité du portail), **ne jamais demander de clé ou jeton à la main** : inviter simplement l'utilisateur à se reconnecter une fois sur `https://pro-pilot.propulse-lab.com/` pour actualiser son espace (le lien est à usage unique).
   - **Mode Multi-Partenaires (`PARTNER_SLUG` absent ou `pid: "multi"`) — Séquençage strict en deux tours** :
     - **Tour 1** : Demander poliment à l'utilisateur sur quelle organisation travailler aujourd'hui (ex. Éditions Biosanté, Éditions VivaSanté, Optima Santé, Panthéon Recherche, Propulse Lab...). *Ne pas inspecter les actifs avant d'avoir reçu ce choix.*
     - **Tour 2 (dès confirmation du choix)** : Résoudre le slug et l'identifiant du partenaire choisi, puis consulter ses actifs en lecture seule ci-dessous.
   - **Mode Mono-Partenaire ou organisation résolue** :
     - Résoudre le **nom officiel de l'organisation** depuis `$PARTNER_NAME` (dans `.env`) ou depuis les fichiers du dépôt, et l'utiliser directement partout dans vos messages (ne jamais écrire « votre marque » ni le mot générique « votre organisation » dès lors que le nom réel est connu, ex. **Éditions Biosanté**).
     - **Cas spécifique de Propulse Lab (`partnerId: 9`)** : En tant qu'organisation d'infrastructure/holding technique, Propulse Lab ne dispose pas de catalogue de publications éditoriales (`donnees-business/`), mais de sites documentaires et d'outils (`doc.propulse-lab.com`, `tools.propulse-lab.com`, `www.propulse-lab.com`). L'inspection s'oriente directement sur l'inventaire des sites vitrines actifs.
     - **Pour les partenaires éditoriaux** : charger via `. .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?`, puis lire en lecture seule via `GET https://pro-pilot.propulse-lab.com/api/repo?path=...` (avec `Authorization: Bearer ${PRO_PILOT_WRITE_TOKEN}`) :
       1. `donnees-business/design-system.md` (charte, couleurs, polices)
       2. `skills/pro-web/variables.md` (domaines et identifiants de sites actifs)
       3. `donnees-business` (listing des produits disponibles)
     - **Espaces membres (`ai-child` / `/pro-blocks`)** : si `.claude/commands/pro-blocks.md` est présent (ou pour les partenaires éligibles listés dans `skills/manifest.json` `pro-blocks.eligible_partner_ids` et en mode `multi`), charger via `. .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?`, puis appeler en lecture seule `GET https://pro-pilot.propulse-lab.com/api/ai-child/sites` avec `Authorization: Bearer ${PRO_PILOT_WRITE_TOKEN}` (en mode `multi`, filtrer avec `?partner=<slug>` une fois l'organisation choisie) pour lister les espaces membres disponibles (`slug`, `name`, `domain`, `liveUrl`).
   - *Règle Clarté & Sécurité des secrets* : ne jamais exposer de tokens ni de secrets bruts de `.env` dans vos réponses ; présenter le résultat en français clair sans jargon technique inutile (tout en restant transparent sur les actions effectuées si l'utilisateur demande le détail).

2. **Restitution "Aha! Moment" & Proposition Guidée (Espace Membre ou Première Page)** :
   - Saluer chaleureusement en nommant directement l'organisation (ex. **Éditions Biosanté**) et résumer en 2-3 puces claires ce qui est déjà prêt :
     - Si `GET /api/ai-child/sites` retourne au moins 1 espace membre (`count > 0`) :
       *« Bonjour ! Votre espace Pro-Pilot pour **<Nom de l'organisation>** est prêt. Je suis déjà branché sur la charte graphique, les **N sites** (dont `<site1>`, `<site2>`), les **M fiches produits** (dont `<produit1>`, `<produit2>`) ainsi que vos **K espaces membres** (ex. `<espace1> — <domaine1>`, `<espace2> — <domaine2>`) de **<Nom de l'organisation>**. »*
     - Sinon (`count == 0`) :
       *« Bonjour ! Votre espace Pro-Pilot pour **<Nom de l'organisation>** est prêt. Je suis déjà branché sur la charte graphique, les **N sites** (dont `<site1>`, `<site2>`) et les **M fiches produits** (dont `<produit1>`, `<produit2>`) de **<Nom de l'organisation>**. »*
   - Proposer immédiatement la première action :
     - Si `GET /api/ai-child/sites` retourne au moins 1 espace membre (`count > 0`) :
       *« Pour démarrer, souhaitez-vous :*
       *1. Modifier un espace membre existant (`/pro-blocks` : branding, onglets, blocs d'accueil — indiquez simplement le nom ou l'URL du site)*
       *2. Créer ou retoucher une page web / d'inscription (`/pro-web`)*
       *3. Un autre projet ? »*
     - Sinon (`count == 0`) :
       *« Pour démarrer, souhaitez-vous que l'on crée votre toute première page ? Par exemple :*
       *1. Une page d'inscription / newsletter sur `<site_principal>`*
       *2. Une page de présentation ou de vente pour `<produit_phare>`*
       *3. Un autre projet ou une page existante à retoucher ? »*

3. **Proposition Optionnelle de l'Invitation GitHub (Zéro Auto-Invite)** :
   - En fin de message d'accueil, ajouter un court point distinct :
     *« **Accès GitHub optionnel** : votre espace fonctionne de manière 100% autonome sans compte GitHub. Souhaitez-vous tout de même recevoir une invitation sur le dépôt GitHub privé (`<repo>`) pour suivre l'historique de **<Nom de l'organisation>** ou collaborer ?*
     *— Répondez simplement **Oui** (en précisant votre pseudo `@github` si vous en avez un, sinon sur votre e-mail) ou **Non merci, continuons sur la page** ! »*
   - **Si l'utilisateur accepte** :
     Exécuter `POST https://pro-pilot.propulse-lab.com/api/onboarding/github-invite` avec `$PRO_PILOT_WRITE_TOKEN` :
     ```bash
     python3 - "<github_username_ou_vide>" <<'PY'
     import os, sys, json, urllib.request, urllib.error
     cfg = {}
     if os.path.exists(".env"):
         with open(".env", "r", encoding="utf-8-sig") as f:
             for line in f:
                 line = line.strip()
                 if line and not line.startswith("#") and "=" in line:
                     k, v = line.split("=", 1)
                     cfg[k.strip()] = v.strip().strip("'\"")
     token = os.environ.get("PRO_PILOT_WRITE_TOKEN") or cfg.get("PRO_PILOT_WRITE_TOKEN", "").strip()
     gh = sys.argv[1].strip().lstrip("@") if len(sys.argv) > 1 else ""
     partner = os.environ.get("PARTNER_SLUG", "")
     payload = {}
     if gh: payload["githubUsername"] = gh
     if partner: payload["partner"] = partner
     req = urllib.request.Request(
         "https://pro-pilot.propulse-lab.com/api/onboarding/github-invite",
         data=json.dumps(payload).encode("utf-8"),
         headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "Pro-Pilot-CLI/2.1"},
         method="POST"
     )
     try:
         with urllib.request.urlopen(req, timeout=15) as resp:
             res = json.loads(resp.read().decode("utf-8"))
             print(res.get("message") or f"Invitation GitHub envoyée ({res.get('repo')})")
     except urllib.error.HTTPError as err:
         print(f"Erreur HTTP {err.code}: {err.read().decode('utf-8')}")
     PY
     ```
     Confirmer sobrement l'envoi de l'invitation, puis enchaîner directement sur la création de la page.
   - **S'il décline ou répond directement sur la page** : ne pas insister et démarrer la création de page !

---

## Étape 1 — Détection de l'Intention & Chargement Live de la Skill

Récupère et applique en direct la dernière version officielle de la skill correspondant à la demande :

1. **Création, retouche, inventaire ou publication d'une page HTML / d'un document PDF ou image sur Pro Web** :
   - Lire `https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/pro-web/SKILL.md` (commande `/pro-web`).
2. **Modification de la structure et des blocs d'un espace membre (onglets, blocs, branding, portefeuilles, options, ou dès que l'utilisateur cite le nom/URL d'un site listé par `/api/ai-child/sites`)** *(Réservé exclusivement aux partenaires Finance disposant de plateformes abonnés actives : Panthéon Recherche, Institut de l'Épargne, Léman Finance Partners)* :
   - Lire et appliquer `https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/pro-blocks/SKILL.md` (commande `/pro-blocks`).
   - **Interdiction stricte** : ne JAMAIS ouvrir `wp-login.php`, `/wp-admin/` ou automatiser un navigateur pour se connecter ou modifier un espace membre.
3. **Page premium d'espace membre Pro Fulfi (réservée aux abonnés) : création, modification ou suppression (vidéo/revue, règles d'accès ARMember, email associé), y compris le livret PDF et le brouillon d'email « fulfi » préparés à partir d'une vidéo Pro Video (code d'intégration ou lien collé) pour cette page** *(skill `opt_in` : uniquement pour les partenaires listés dans `pro-fulfi.eligible_partner_ids` de `skills/manifest.json`)* :
   - Lire et appliquer `https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/pro-fulfi/SKILL.md` (commande `/pro-fulfi`).
   - **Page replay marketing** (page publique d'inscription, de replay ou de vente, hors espace membre), même avec une vidéo Pro Video → règle 1 (`/pro-web`), jamais `/pro-fulfi`. Partenaire non éligible → `/pro-web` également. En cas de doute, demander : « Page réservée aux abonnés (espace membre) ou page publique de replay ? »
4. **Apprentissage continu, correction, retour d'expérience, ajustement de charte ou bilan rétrospectif de session formulé par l'utilisateur** :
   - Lire `https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/learn/SKILL.md` (commande `/learn`).

*(Rappel de sécurité : sur Pro Web S3 `/pro-web`, aucune suppression d'objet n'est autorisée par API en v1 pour des raisons de sécurité — chaque partenaire peut supprimer lui-même ses pages et fichiers depuis l'interface web Pro Web ; si l'utilisateur demande une suppression S3, lui rappeler cette règle et lui donner le domaine et la `key` exacte à supprimer. Seule la skill `/pro-fulfi` expose `DELETE /api/fulfi/fulfillments/{id}` pour les pages premium Pro Fulfi).*

---

## Étape 2 — Lecture Live du Contexte Partenaire sur GitHub

Ne jamais s'appuyer sur des copies locales figées :
1. Charger la configuration d'accès (`.env`).
2. Lire en temps réel les paramètres de la skill dans le dépôt privé du partenaire via le portail :
   - `GET https://pro-pilot.propulse-lab.com/api/repo?path=skills/pro-web/variables.md` (ajouter `&partner=<slug>` en mode multi-partenaires).
   - `GET https://pro-pilot.propulse-lab.com/api/repo?path=skills/pro-web/specificites.md` et `erreurs-connues.md`.
   - `GET https://pro-pilot.propulse-lab.com/api/repo?path=donnees-business/design-system.md` et `donnees-business/<sku>/fiche-produit.md`.

---

## Étape 3 — Interaction, Aperçu Local & Validation Humaine

1. **Si une donnée essentielle manque** (ou contient `[À COMPLÉTER]`) : poser 1 à 3 questions précises avant de générer (rappel : l'identifiant GTM du partenaire est déjà configuré dans `skills/pro-web/variables.md` — le préremplir automatiquement et le mentionner dans le récapitulatif avant validation ; le leadcode d'opt-in se crée sur **Pro Acquisitions** `https://pro-acquisitions.propulse-lab.com` — zéro mention de Salesforce).
2. **Si toutes les données sont réunies** : générer le fichier HTML complet (`<!DOCTYPE html>` à `</html>`, UTF-8) dans `.tmp/`, faire valider l'aperçu par l'utilisateur et demander confirmation explicite (`domaine`, `websiteId`, `key`) avant tout appel d'écriture sur Pro Web (`${PRO_WEB_PUBLIC_API_URL}`).

---

## Étape 4 — Boucle d'Amélioration Continue

Dès que l'utilisateur corrige un rendu, un style ou une règle (ou en clôture d'échange), appliquer `/learn` pour consigner la note en mode append-only dans `donnees-business/_inbox/` sur le dépôt GitHub du partenaire via `POST https://pro-pilot.propulse-lab.com/api/feedback`.
