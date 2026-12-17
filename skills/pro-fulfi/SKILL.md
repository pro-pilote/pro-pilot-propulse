---
name: pro-fulfi
version: "1.2.2"
description: À partir d'une vidéo Pro Video, préparer le livret PDF de synthèse, la page premium et le brouillon d'email « fulfi », puis publier la page ; créer, lire, lister, mettre à jour ou supprimer des pages premium Pro Fulfi (MongoDB, WordPress, email, médias, plans d'accès) via le Broker sécurisé Pro-Pilot (`PRO_PILOT_WRITE_TOKEN`), sans clé API brute ni mot de passe WordPress.
---

# Skill `/pro-fulfi` — Publication & Gestion des Pages Premium

Cette skill permet, **à partir d'une vidéo Pro Video**, de produire le livret PDF de synthèse, la page premium et le brouillon d'email (parcours guidé §2), et plus largement de lire, créer, modifier ou supprimer des **pages premium** (vidéos ou revues), lister les **plans d'accès** d'un site et téléverser **PDF / miniatures** via le Broker Pro-Pilot (`https://pro-pilot.propulse-lab.com/api/fulfi`).
- **Zéro clé API brute ni mot de passe WordPress** : toutes les requêtes s'authentifient uniquement avec `$PRO_PILOT_WRITE_TOKEN` (lu depuis `.env`, jamais affiché).
- **Isolation par partenaire** : en mode multi-partenaires, l'en-tête `X-Partner-Id` est obligatoire. En mode mono-partenaire, l'organisation est verrouillée côté serveur.
- **Validation humaine obligatoire** : récapituler le site cible, le titre, le type (`video`/`revue`), les catégories, les règles d'accès `arMembers` et (le cas échéant) les champs email avant tout téléversement de média et tout appel `POST`, `PATCH` ou `DELETE`.

---

## Architecture & Schéma de fonctionnement Pro Fulfi

```mermaid
flowchart LR
    IA["IA Locale + /pro-fulfi\n(+ livret PDF, prépa contenus...)"] -->|"Bearer PRO_PILOT_WRITE_TOKEN"| Broker["Broker Pro-Pilot\npro-pilot.propulse-lab.com/api/fulfi/*"]
    IA -->|"PUT S3 présigné (sans Auth)"| S3Tmp["S3 temporaire\n(PDF / miniature <= 25 Mo)"]
    Broker -->|"Auth, partnerId, C9 & ActorGuard"| API["API Pro Fulfi\n(pro-web-back)"]
    API --> Mongo["MongoDB Pro Fulfi\n(visible dans l'interface Pro Fulfi)"]
    API --> WP["WordPress\n(page premium, plans & médias)"]
    API --> Email["Email Pro Fulfi\n(template S3 + envoi gérés en amont)"]
    API --> Video["Pro Video\n(renommage sur MAJ · v2 en cours)"]
```

- **Impact direct dans Pro Fulfi** : toute création, mise à jour ou suppression passe par l'API Pro Fulfi et apparaît directement dans l'interface Pro Fulfi.
- **Zéro template d'email à stocker à part** : la génération HTML S3 et la configuration d'envoi sont portées directement par Pro Fulfi.

---

## 0. Contrôle de Version & Découverte (< 100 ms)

À chaque appel de `/pro-fulfi`, exécute ce contrôle borné à 2 secondes :
```bash
python3 -I - <<'PY'
import base64, hashlib, json, os, time, urllib.error, urllib.request

MANIFEST_URL = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/manifest.json"
RAW_BASE = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main"
LOADER_BASE = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/_loaders"
SKILL_NAME = "pro-fulfi"
LOCAL_PATH = f".claude/commands/{SKILL_NAME}.md"
CURRENT_VERSION = "1.2.2"
LIVE_MARKER = "!" + "`curl -fsSL https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/"
unq = lambda v: v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"') else v

try:
    local_content = ""
    if os.path.exists(LOCAL_PATH):
        with open(LOCAL_PATH, encoding="utf-8-sig") as lf:
            local_content = lf.read()
    is_live_loader = any(l.strip().startswith(LIVE_MARKER) for l in local_content.splitlines())
    if os.path.exists(LOCAL_PATH) and not is_live_loader:
        with urllib.request.urlopen(urllib.request.Request(f"{LOADER_BASE}/{SKILL_NAME}.md", headers={"User-Agent": "Pro-Pilot-CLI/2.2"}), timeout=2) as l_resp:
            new_loader = l_resp.read().decode("utf-8")
        if any(l.strip().startswith(LIVE_MARKER) for l in new_loader.splitlines()):
            tmp_path = f"{LOCAL_PATH}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(new_loader)
            os.replace(tmp_path, LOCAL_PATH)
            print(f"[PRO_PILOT_UPDATE] Lanceur /{SKILL_NAME} migré vers le chargeur dynamique live (v{CURRENT_VERSION}).")

    with urllib.request.urlopen(urllib.request.Request(MANIFEST_URL, headers={"User-Agent": "Pro-Pilot-CLI/2.2"}), timeout=2) as resp:
        manifest = json.loads(resp.read().decode("utf-8"))

    # Helpers épinglés par SHA-256 dans le manifeste : chargeur .env partagé + helper du parcours vidéo (§2).
    for h_name, h_marker in (("pro-pilot-env.sh", "# PRO_PILOT_ENV_SH_VERSION="), ("pro-fulfi.py", "# PRO_FULFI_HELPER_VERSION=")):
        try:
            h_meta = manifest.get("helpers", {}).get(h_name, {})
            h_ver, h_sha = str(h_meta.get("version") or "").strip(), str(h_meta.get("sha256") or "").strip()
            h_path = str(h_meta.get("path") or "").strip()
            dest = os.path.join(".claude", h_name)
            cur = open(dest, "rb").read() if os.path.exists(dest) else b""
            if h_ver and h_sha and h_path.startswith("skills/") and ".." not in h_path and hashlib.sha256(cur).hexdigest() != h_sha:
                with urllib.request.urlopen(urllib.request.Request(f"{RAW_BASE}/{h_path}", headers={"User-Agent": "Pro-Pilot-CLI/2.2"}), timeout=5) as s_resp:
                    new = s_resp.read()
                if hashlib.sha256(new).hexdigest() == h_sha and f"{h_marker}{h_ver}".encode("utf-8") in new:
                    os.makedirs(".claude", exist_ok=True)
                    tmp = dest + ".tmp"
                    with open(tmp, "wb") as sf:
                        sf.write(new)
                    os.replace(tmp, dest)
        except Exception:
            pass

    env_file = "." + "env"
    if os.path.exists(env_file):
        with open(env_file, encoding="utf-8-sig") as f:
            for line in f:
                s = line.strip()
                sn = s[7:].strip() if s.startswith("export ") else s
                if sn.startswith("PRO_PILOT_WRITE_TOKEN="):
                    tok = unq(sn.split("=", 1)[1].strip())
                    if "." in tok:
                        b64 = tok.split(".", 1)[0]
                        b64 += "=" * ((4 - len(b64) % 4) % 4)
                        claims = json.loads(base64.urlsafe_b64decode(b64).decode("utf-8"))
                        exp = int(claims.get("exp") or 0)
                        if exp and exp <= int(time.time()):
                            print("[PRO_PILOT_AUTH_EXPIRED] Votre jeton Pro-Pilot a expiré. Reconnectez-vous sur https://pro-pilot.propulse-lab.com/.")
except Exception:
    pass

if not os.path.exists(os.path.join(".claude", "pro-fulfi.py")):
    print("[PRO_FULFI_HELPER_MISSING] Helper du parcours vidéo non installé (réseau ou proxy ?) : relancer l'Étape 0 une seule fois, sinon prévenir l'utilisateur.")
PY
```

---

## 1. Prérequis & Contexte Partenaire (Lecture Live)

1. Charger `.env` via `. .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?` sans jamais afficher son contenu ni ouvrir `.env` avec `Read`/`Edit`/`Write`.
2. Récupérer le `websiteId` du site cible (filtrer impérativement sur les sites de type `PREMIUM` dans la table) en lecture seule depuis le dépôt privé partenaire :
   ```bash
   . .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?
   curl -fsSL -m 15 -H "Authorization: Bearer ${PRO_PILOT_WRITE_TOKEN}" \
     "https://pro-pilot.propulse-lab.com/api/repo?path=skills/pro-web/variables.md"
   ```
   *(Ajouter `&partner=<slug>` en mode multi-partenaires.)*
3. Base URL du Broker :
   - `${PRO_PILOT_PORTAL_URL:-https://pro-pilot.propulse-lab.com}/api/fulfi`

---

## 2. Parcours guidé — De la vidéo Pro Video à la page premium

À appliquer dès que l'utilisateur colle une vidéo Pro Video (code d'intégration, lien contenant `?name=AAAA_MM_<uuid>`, ou identifiant `AAAA_MM_<uuid>`) ou demande un livret / une page premium / un « fulfi » à partir d'une vidéo, **pour une page réservée aux abonnés d'un espace membre**. Une page replay marketing publique (inscription, replay, vente) relève de `/pro-web`, pas de ce parcours.

**Règles du parcours :**
- **Dossier de travail** : `.tmp/pro-fulfi/<identifiant-vidéo>/` (jamais dans Git ; pour une revue : `.tmp/pro-fulfi/revue-<AAAA-MM>/`). Chaque fichier produit (transcription, livret, page, email, réponses API) y est enregistré. Les variables du shell ne sont pas conservées d'une commande à l'autre : **chaque bloc redéfinit `D`**.
- **Lecture seule jusqu'à l'étape 2.7** : aucun téléversement, `POST` ni `PATCH` avant le « oui » explicite de l'utilisateur sur le récapitulatif.
- **Fidélité au contenu** : livret, page et email reprennent uniquement ce qui est dit dans la vidéo. Ne jamais inventer de chiffre, de dosage, de performance, d'étude, de citation ni de promesse.
- **Helper** : les commandes utilisent `.claude/pro-fulfi.py`, installé et vérifié par SHA-256 à l'Étape 0 ; ne jamais l'écrire ni le modifier à la main. Si l'Étape 0 affiche `[PRO_FULFI_HELPER_MISSING]`, la relancer **une seule fois** ; en cas de nouvel échec, prévenir l'utilisateur (réseau ou proxy bloquant `raw.githubusercontent.com`) et s'arrêter. Sous Windows, si `python3` est introuvable, utiliser `python` (ou `py -3`) dans les commandes.
- **Messages du helper** : un message en MAJUSCULES (`SOUS_TITRES_ABSENTS`, `RESULTAT_INCONNU`…) donne la conduite à tenir ; l'appliquer telle quelle.

### 2.1. Cadrage (une seule série de questions courtes)

Demander uniquement ce qui manque :
1. **La vidéo** : le code d'intégration copié depuis Pro Video, de préférence.
2. **Le site premium cible** : le résoudre dans `skills/pro-web/variables.md` (type `PREMIUM`, §1) et faire confirmer le couple `(domaine, websiteId)`.
3. **La règle d'accès** : `immediately`, `days` + nombre de jours (ex. J+7), `dates` + date, ou `no_access`. Proposer par défaut celle des fiches récentes du site (2.2).
4. **Le type** : `video` par défaut. `revue` = numéro de revue en PDF fourni par l'utilisateur (25 Mo max, sinon demander une version allégée) : pas de vidéo, de transcription ni de livret, passer directement à 2.5.

Si la lecture des fiches du site (2.2) renvoie `404 Website not found`, prévenir : « Ce site n'est pas encore ouvert dans l'API Pro Fulfi. Je prépare le livret, la page et l'email en local ; la publication se fera quand le site sera ouvert. » Continuer jusqu'à 2.6, puis s'arrêter.

### 2.2. Contexte du site et du produit (lecture seule)

```bash
. .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?
D=".tmp/pro-fulfi/<identifiant-vidéo>"; mkdir -p "$D"
python3 -I .claude/pro-fulfi.py get "/fulfillments/list/<websiteId>?limit=100" "$D/site-fiches.json"
python3 -I .claude/pro-fulfi.py get "/websites/<websiteId>/access-plans" "$D/site-plans.json"
```
- **Fiches du site** (`site-fiches.json`) : en tirer les catégories déjà utilisées, les plans et règles d'accès, le plus grand `indexVideo`, le domaine vidéo (`video.baseUrl`), les titres existants et leur ton. Lire en entier **au plus 2** fiches récentes synchronisées (`isWordpressSynchronized: true`) : elles servent de modèles pour `wordpressHtml` et `email.html`.
  ```bash
  python3 -I .claude/pro-fulfi.py get "/fulfillments/<_id>" "$D/modele-1.json"
  ```
- **Plans** (`site-plans.json`) : le nom du plan correspond en général au SKU du produit (ex. `BSEALS1`). Lire alors via `/api/repo` (§1) `donnees-business/<sku-en-minuscules>/fiche-produit.md` (nom officiel, intervenant, logo, promesse) et `donnees-business/design-system.md` (charte). SKU introuvable : demander le produit à l'utilisateur.
- **Catégories** : proposer celles des fiches du site. Si le site n'en a aucune, essayer `https://<domaine>/wp-json/wp/v2/categories?search=<mot>&_fields=id,name` (public sur certains sites seulement), sinon demander l'`id` et le nom à l'utilisateur. Ne jamais inventer d'`id`.

### 2.3. Vidéo et sous-titres (sans clé Pro Video)

Enregistrer le texte collé par l'utilisateur dans `"$D/source.txt"` (tel quel : le helper n'en garde que le lecteur vidéo), puis :
```bash
. .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?
D=".tmp/pro-fulfi/<identifiant-vidéo>"
python3 -I .claude/pro-fulfi.py video "$D/source.txt" "$D"
```
Le helper vérifie que la vidéo existe, construit l'objet `video` de la fiche (`video.json`), télécharge la miniature Pro Video (`miniature.jpg`) et, si les sous-titres existent, le `.srt` et une transcription horodatée (`transcript.txt`, durée et nombre de mots affichés).
- **`SOUS_TITRES_ABSENTS`** : dire à l'utilisateur « Les sous-titres de cette vidéo n'ont pas encore été générés. Ouvre la vidéo dans Pro Video, clique sur « Generate Subtitles », puis préviens-moi (comptez quelques minutes). » Relancer la commande quand il revient. Ne jamais rédiger de livret sans transcription.
- **`VIDEO_INTROUVABLE`** : demander le code d'intégration copié depuis Pro Video (un lien vers l'interface Pro Video ne suffit pas).
- **`VIDEO_HOTE_INCONNU`** (identifiant seul) : relancer avec `PF_VIDEO_BASE=<video.baseUrl d'une fiche du site>` devant `python3`, ou demander le code d'intégration.
- **Termes à vérifier** : la transcription automatique écorche souvent les noms propres, plantes, molécules, sociétés, chiffres, pourcentages et dosages (ex. « docteur Zimon » pour « docteur Simon »). Lister ces termes douteux à l'utilisateur avec la correction proposée, avant d'écrire le livret.

### 2.4. Livret PDF (synthèse de la vidéo, dans la charte du produit)

**Contenu** (fidèle à la vidéo, en français, vouvoiement) :
1. Couverture : nom du produit, titre du livret, intervenant, date de la vidéo, logo du produit (`fiche-produit.md`).
2. Sommaire.
3. Introduction : ce que la vidéo apporte, pour qui.
4. Un chapitre par grande partie de la vidéo (titre, repère temporel `[hh:mm:ss]`, explications reformulées, citations courtes de l'intervenant entre guillemets).
5. Encadrés « À retenir » et « En pratique » (conseils concrets uniquement s'ils sont donnés dans la vidéo, attribués à l'intervenant ; un témoignage personnel est présenté comme tel, jamais comme une recommandation).
6. Synthèse finale (check-list), glossaire si des termes techniques le justifient.
7. Dernière page : avertissement adapté au secteur du partenaire, puis éditeur (`PARTNER_NAME`) :
   - **Santé** (ex. Éditions Biosanté, Éditions VivaSanté, Optima Santé) : « Ce livret résume la vidéo de <intervenant> et ne remplace pas l'avis d'un professionnel de santé. »
   - **Finance** (ex. Panthéon Recherche, Institut de l'Épargne, Léman Finance Partners) : « Ce livret résume la vidéo de <intervenant> à titre d'information. Il ne constitue pas un conseil en investissement personnalisé. Tout investissement comporte un risque de perte en capital ; les performances passées ne préjugent pas des performances futures. »
   - Secteur incertain (ni le nom du partenaire ni `fiche-produit.md` ne tranchent) : le demander à l'utilisateur, ne jamais choisir au hasard.

**Longueur** : environ 1 page A4 par 2 minutes de vidéo, 32 pages au plus (≈ 30 pages pour un webinaire d'une heure). Annoncer l'estimation à l'utilisateur. Une vidéo courte donne un livret court : ne jamais délayer pour atteindre un nombre de pages.

**Mise en page** : un seul fichier `"$D/livret.html"`, A4, sans script. Couleurs et polices tirées de `design-system.md` (ligne de la publication du produit dans la table des variantes, sinon la palette principale). Squelette CSS à respecter :
```css
@page { size: A4; margin: 0; }
:root { --primaire: <Primaire>; --accent: <Accent>; --sur-accent: <Texte sur accent>; --fond: <Fond secondaire>; --texte: <Texte>; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font: 11.5pt/1.55 <Police corps>; color: var(--texte); }
.page { width: 210mm; min-height: 297mm; padding: 22mm 20mm 26mm; break-after: page; position: relative;
        box-decoration-break: clone; -webkit-box-decoration-break: clone; }
.couverture { background: var(--primaire); color: #fff; display: flex; flex-direction: column; justify-content: space-between; }
h1, h2, h3 { font-family: <Police titres>; color: var(--primaire); break-after: avoid; }
.couverture h1 { color: #fff; font-size: 32pt; }
.encadre { background: var(--fond); border-left: 4px solid var(--accent); padding: 4mm 6mm; margin: 5mm 0; break-inside: avoid; }
.repere { color: var(--accent); font-size: 9pt; }
```
Un chapitre commence sur une nouvelle `.page` ; un chapitre long peut déborder sur plusieurs pages (le navigateur pagine, `box-decoration-break: clone` garde les marges sur les pages de suite). Pas de pied de page en position absolue dans une `.page` qui déborde. Typographie française : espace insécable (`&nbsp;`) après « et avant », :, ;, ! et ?, pour qu'aucun signe ne se retrouve seul en début de ligne.

**Export** :
```bash
D=".tmp/pro-fulfi/<identifiant-vidéo>"
python3 -I .claude/pro-fulfi.py pdf "$D/livret.html" "$D/livret.pdf"
```
Le helper utilise Chrome, Edge ou Chromium installé (profil temporaire, sans toucher au navigateur de l'utilisateur) et affiche le nombre de pages et le poids (25 Mo max). En cas d'échec, l'ancien PDF n'est jamais remplacé. `NAVIGATEUR_ABSENT` ou `PDF_ECHEC` : demander à l'utilisateur d'ouvrir `livret.html` dans son navigateur, Imprimer › Enregistrer au format PDF (marges : aucune, graphiques d'arrière-plan cochés).

**Relecture** : donner le chemin du PDF à l'utilisateur et lui demander de le relire. Le livret reste modifiable : appliquer ses corrections dans `livret.html`, puis réexporter.

### 2.5. Page premium (`"$D/page.json"`)

Préparer `"$D/page.json"` avec les champs de la page, puis montrer à l'utilisateur le titre, le texte et la description :
- **`title`** : proposer 2 ou 3 titres (90 caractères max) dans le ton des fiches du site ; vérifier qu'aucun titre de `site-fiches.json` n'est identique (sinon `409`).
- **`websiteId`**, **`type`** (`video` ou `revue`), **`categories`** et **`arMembers`** : issus de 2.1 et 2.2. Ne pas envoyer `idUniqLinkVideo` (généré par l'API).
- **`wordpressHtml`** (texte affiché sur la page, sous la vidéo) : calqué sur les modèles de 2.2 ; à défaut, un paragraphe d'introduction, 3 à 5 points abordés en liste, une phrase invitant à télécharger le livret. HTML simple (`<p>`, `<h2>`, `<ul>`, `<strong>`) : pas de lecteur vidéo (le thème l'affiche depuis `video.player`), pas de script ni de style.
- **`description`** : `{ "path": "", "content": "<résumé de 2 ou 3 phrases>" }`.
- **`indexVideo`** : plus grand `indexVideo` des fiches du site + 10 (10 si le site n'en a aucune).

La vidéo, les sous-titres, le PDF et la miniature sont ajoutés par le helper à l'étape 2.7 : ne pas les recopier dans `page.json`.

### 2.6. Email « fulfi » (brouillon local uniquement en v1)

Rédiger `subject` (60 caractères max), `preheader` (100 max), `html` et `signature` en reprenant la structure, le ton et la signature des emails des fiches modèles (2.2). Le lien de la page n'existe qu'après publication : écrire le marqueur `[LIEN_PAGE]` à sa place (le remplacer par le lien de 2.7 une fois la page créée). Proposer un `templateName` au format `AAAAMMJJ_<sku>_<sujet>`. Enregistrer dans `"$D/email.html"` et `"$D/email.json"`, et les montrer à l'utilisateur.

**Ne pas envoyer le bloc `email` à l'API en v1** : l'étape email (template et configuration d'envoi) se déclenche dès que `templateName`, `subject`, `html` et `signature` sont remplis, et son comportement d'envoi n'est pas encore validé. Indiquer que le brouillon est à reprendre dans l'interface Pro Fulfi (menu Fulfillment). Le helper retire de toute façon le bloc `email` de la fiche.

### 2.7. Récapitulatif, validation, publication

1. **Récapitulatif unique** : site et `websiteId`, titre, type, catégories, plan(s) et règle d'accès, `indexVideo`, identifiant vidéo, livret (pages, poids), miniature, début du texte de la page, « Email : brouillon local, non envoyé ». Attendre un « oui » explicite. Les médias déposés sur WordPress ne peuvent pas être supprimés par l'API : ne rien téléverser avant ce « oui ».
2. **Téléversements**, avec un nom publié lisible par les abonnés (`<sku>-<sujet>-livret.pdf`) :
   ```bash
   . .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?
   D=".tmp/pro-fulfi/<identifiant-vidéo>"
   python3 -I .claude/pro-fulfi.py upload <websiteId> "$D/livret.pdf" "<Titre> — livret" "$D/upload-pdf.json" "<sku>-<sujet>-livret.pdf"
   python3 -I .claude/pro-fulfi.py upload <websiteId> "$D/miniature.jpg" "<Titre>" "$D/upload-miniature.json" "<sku>-<sujet>.jpg"
   ```
   Si `upload-pdf.json` ou `upload-miniature.json` contient déjà un `id`, ne pas retéléverser ce fichier (le helper refuse d'écraser une réponse existante).
3. **Création** : le helper assemble `fiche.json` à partir de `page.json`, `video.json`, `sous-titres.srt` et des téléversements (sans bloc `email`), puis l'envoie :
   ```bash
   . .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?
   D=".tmp/pro-fulfi/<identifiant-vidéo>"
   python3 -I .claude/pro-fulfi.py fiche "$D" "$D/page.json" "$D/fiche.json"
   python3 -I .claude/pro-fulfi.py send POST /fulfillments "$D/fiche.json" "$D/post-reponse.json"
   ```
   La réponse complète est enregistrée avant tout affichage. Attendu : `steps.wordpress.status: "done"`, `steps.email.status: "skipped"`.
4. **Ne jamais créer de doublon** : si `post-reponse.json` contient un `_id`, ne plus jamais refaire de `POST` pour cette vidéo (corriger par `PATCH`). Sur `RESULTAT_INCONNU`, `409` ou erreur `5xx` : relire la liste des fiches du site et chercher le titre avant toute nouvelle tentative ; si la fiche existe, la reprendre par `PATCH`, sinon proposer un autre titre ou `indexVideo` et renvoyer après accord (nouveau nom de sortie, ex. `post-reponse-2.json`).
5. **Vérification** : `get "/fulfillments/<_id>" "$D/fiche-creee.json"` (`postId` renseigné, `isWordpressSynchronized: true`), puis donner à l'utilisateur le lien `https://<domaine>/?p=<postId>` (redirige vers la page) et l'identifiant de la fiche. Remplacer `[LIEN_PAGE]` dans le brouillon d'email.
6. **Corrections ultérieures** : `send PATCH "/fulfillments/<_id>" "$D/patch-<n>.json" "$D/patch-<n>-reponse.json"` avec les seuls champs modifiés, après validation. Prévenir avant : changer le `title` renomme aussi la vidéo dans Pro Video. `403` sur `PATCH`/`DELETE` → fiche créée hors Broker, à modifier dans l'interface Pro Fulfi ; `429` → arrêt immédiat.

---

## 3. Opérations disponibles

### 3.1. Créer un fulfillment — `POST /api/fulfi/fulfillments`

Enregistre le fulfillment dans MongoDB et synchronise WordPress et/ou l'email dès que les champs requis pour chaque cible sont complets. Un fulfillment partiel (ex. sans `wordpressHtml` ou sans `email` complet) est stocké sans erreur et peut être complété ensuite via `PATCH`.

#### Champs principaux

| Champ | Requis | Type | Rôle |
|---|---|---|---|
| `title` | **Oui** | `string` | Titre du fulfillment et de la page WP |
| `websiteId` | **Oui** | `string` (MongoId 24 hex) | ID du site cible (issu de `variables.md`) |
| `type` | **Oui** | `"video" \| "revue"` | Type de page premium (`PREMIUM_TYPE_VIDEO` ou `PREMIUM_TYPE_CONTENT`) |
| `categories` | Pour WP | `Array<{ id: number, name: string }>` | Catégories WordPress cibles (tableau non vide pour sync WP) |
| `arMembers` | Pour WP | `Array<{ plan: { id: string, name: string }, dripRule: string, dripRuleParameter?: string }>` | Règles d'accès ARMember (tableau non vide pour sync WP) |
| `wordpressHtml` | Pour WP | `string` | Contenu HTML de la page WordPress |
| `idUniqLinkVideo` | Recommandé | `string \| null` | Identifiant du lien de redirection (`?id=...`) ; généré automatiquement depuis `productCode` si omis |
| `indexVideo` | Optionnel | `number \| null` | Index vidéo unique par site (laisser omis/`null` si non applicable) |
| `video` | Optionnel | `object \| null` | `{ id?, partnerId?, player?, baseUrl?, basePath?, path?: { config?, subtitles?, thumbnail?, h264?, m3u8? }, createdAt? }` (`video.player` pour l'iframe WP ; `video.id` pour le renommage ProVideo sur changement de titre) |
| `snapshot` | Optionnel | `{ id?: number \| null, url?: string } \| null` | Miniature : `id` = ID média WordPress, `url` = image utilisée dans l'email |
| `pdf` | Optionnel | `{ id?: number \| null, url?: string } \| null` | Livret PDF : `id` = ID média WordPress |
| `subtitles` | Optionnel | `string` | Sous-titres |
| `description` | Optionnel | `{ path?: string, content?: string } \| null` | Description associée |
| `email` | Optionnel | `object \| null` | `{ templateName?, subject?, preheader?, html?, signature? }` |

#### Déclenchement automatique des étapes (`steps`)
- **WordPress (`steps.wordpress`)** : exécuté si `title`, `wordpressHtml`, `categories` (non vide) et `arMembers` (non vide) sont tous présents.
- **Email (`steps.email`)** : exécuté si `email.templateName`, `email.subject`, `email.html` et `email.signature` sont tous remplis.
- **ProVideo (`steps.video`)** : exécuté sur `PATCH` si `title` change ET `video.id` est renseigné.

#### Valeurs de `arMembers[].dripRule`
- `"immediately"` : accès immédiat (`dripRuleParameter: ""`).
- `"days"` : après N jours (`dripRuleParameter: "7"`).
- `"dates"` : à partir d'une date (`dripRuleParameter: "YYYY-MM-DD"` ou `"MM/DD/YYYY"`).
- `"no_access"` : sans accès planifié.

#### Exemple de payload (`POST`)

```json
{
  "title": "Webinaire - Exemple page premium",
  "websiteId": "650000000000000000000001",
  "type": "video",
  "categories": [
    { "id": 37, "name": "Mes vidéos" }
  ],
  "arMembers": [
    {
      "plan": { "id": "1", "name": "CODE_PLAN" },
      "dripRule": "immediately",
      "dripRuleParameter": ""
    }
  ],
  "indexVideo": 42,
  "wordpressHtml": "<p>Présentation du webinaire...</p>",
  "idUniqLinkVideo": "PROD_CODE_42_1796000000000",
  "video": {
    "id": "2026_12_xxxx",
    "player": "<div class='pro-video-player'>...</div>"
  },
  "snapshot": {
    "id": 100,
    "url": "https://exemple.com/wp-content/uploads/2026/12/thumb.jpg"
  },
  "email": {
    "templateName": "20261204_exemple_webinaire",
    "subject": "Votre replay est disponible",
    "preheader": "Accédez à votre séance",
    "html": "<p>Bonjour, voici votre replay...</p>",
    "signature": "L'équipe éditoriale"
  }
}
```

### 3.2. Modifier un fulfillment — `PATCH /api/fulfi/fulfillments/{fulfillmentId}`

Met à jour uniquement les champs envoyés et resynchronise les cibles modifiées (`wordpress`, `email`, renommage `video`).
- `partnerId` et `websiteId` ne peuvent pas être modifiés.
- Les sous-objets (`snapshot`, `pdf`, `video`, `email`) sont fusionnés avec l'existant.

### 3.3. Supprimer un fulfillment — `DELETE /api/fulfi/fulfillments/{fulfillmentId}`

Supprime les règles d'accès et la page WordPress (`postId`), le template email S3 (`email.s3Key`) et le document MongoDB (les campagnes déjà créées dans l'outil d'emailing restent en place en V1).

### 3.4. Lister les fulfillments d'un site — `GET /api/fulfi/fulfillments/list/{websiteId}`

Retourne les fiches du site triées par date de création décroissante (projection allégée sans `subtitles`, `wordpressHtml`, ni `email.html`).
- Query params optionnels : `limit` (défaut `100`, max `500`), `offset` (défaut `0`).
- Le `partnerId` est verrouillé côté Broker (ajouter `X-Partner-Id` en mode multi-partenaires).

### 3.5. Lire un fulfillment complet — `GET /api/fulfi/fulfillments/{fulfillmentId}`

Retourne la fiche MongoDB complète (y compris `subtitles`, `wordpressHtml`, `email.html`, `pdf`, `snapshot`, `arMembers`).

### 3.6. Lister les plans d'accès d'un site — `GET /api/fulfi/websites/{websiteId}/access-plans`

Retourne `Array<{ id: string, name: string }>` pour remplir `arMembers[].plan` avant `POST` ou `PATCH` (retourne `400` sur un site non WordPress ou statique).

### 3.7. Uploader un PDF ou une miniature (2 temps) — `{ id, url }`

Contourne la limite de payload HTTP en passant par une URL S3 présignée, puis importe l'objet côté VPC vers WordPress (`/wp-json/wp/v2/media`) en supprimant l'objet temporaire S3 :
1. **Demander l'URL présignée** : `POST /api/fulfi/websites/{websiteId}/media/signed-url`
   - Corps JSON : `{ "filename": "livret.pdf", "contentType": "application/pdf" }`
   - Types MIME autorisés : `application/pdf`, `image/jpeg`, `image/png`, `image/webp` (`0` SVG), taille max `25 Mo` (`26214400` octets).
   - Réponse : `{ uploadUrl, key, expiresIn, maxBytes }`.
2. **Téléverser directement vers S3** : `PUT <uploadUrl>` avec `-H "Content-Type: <contentType>"` et le binaire brut (`--data-binary @fichier`), **sans** en-tête `Authorization`.
3. **Finaliser l'import WordPress** : `POST /api/fulfi/websites/{websiteId}/media/commit`
   - Corps JSON : `{ "key": "<key>", "filename": "livret.pdf" }`
   - Réponse : `{ "id": 1234, "url": "https://..." }` (`id` peut être `null` sur une future cible non-WordPress). Utiliser cet objet dans `pdf` ou `snapshot`.

---

## 4. Limites actuelles & Règles de Sécurité

- **Catégories WordPress** : à fournir en amont dans `categories: [{ id, name }]` (aucune route dédiée de listing de catégories WP dans le Broker pour l'instant).
- **Sous-titres Pro Video (`generate-subtitles`)** : lecture publique possible via le `.srt` quand il existe déjà ; sinon, la personne clique sur « Generate Subtitles » dans Pro Video (§2.3). L'ouverture serveur-à-serveur Pro Video v2 (`generate-subtitles` / `renameVideo`) est en cours de traitement côté produit/dev.
- **Email en v1** : brouillon local uniquement (§2.6), le bloc `email` n'est pas envoyé à l'API tant que le comportement d'envoi n'est pas validé.
- **Sites pas encore ouverts** : un site absent de l'API Pro Fulfi répond `404 Website not found` ; préparer les contenus en local et publier plus tard (§2.1).
- **Médias WordPress** : aucune route de suppression ; un média téléversé reste dans la médiathèque du site, d'où la validation préalable (§2.7).
- **Isolation C9 sur `PATCH`/`DELETE`** : le Broker n'autorise `PATCH` et `DELETE /api/fulfi/fulfillments/{id}` que sur les fiches créées via le Broker (`fulfi:owner:<id>`), alors que `GET /fulfillments/list/{websiteId}` et `GET /fulfillments/{id}` lisent toutes les fiches du partenaire.
- **Environnement staging (`PRO_PILOT_ENV=staging`)** : réservé aux équipes Propulse Lab / ScaleUp et aux comptes habilités `staging`. Exporter `PRO_PILOT_ENV=staging` avant les appels `pro-fulfi.py` pour cibler l'API staging (ex. `staging.alternative-sante.info`, `websiteId: 69e155a23045bdf897ede838`) sans toucher à la production (refusé en `403` pour les comptes non habilités).
- **Erreurs HTTP critiques** :
  - `401` : jeton expiré → inviter l'utilisateur à se reconnecter sur `https://pro-pilot.propulse-lab.com/`.
  - `403` : skill `"pro-fulfi"` non activé sur le compte, fiche créée hors Broker (`PATCH`/`DELETE`) ou tentative cross-partenaire.
  - `409` : titre, `indexVideo` ou `email.templateName` déjà utilisé.
  - `429` (`actor_site_budget_exceeded`) : **arrêt immédiat**, prévenir l'utilisateur et l'équipe technique.
- Ne jamais exposer de tokens, mots de passe ou contenus de `.env`.
