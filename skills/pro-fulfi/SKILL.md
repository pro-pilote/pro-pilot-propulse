---
name: pro-fulfi
version: "1.1.0"
description: Créer, lire, lister, mettre à jour ou supprimer des pages premium Pro Fulfi (MongoDB, WordPress, email, médias, plans d'accès) via le Broker sécurisé Pro-Pilot (`PRO_PILOT_WRITE_TOKEN`), sans clé API brute ni mot de passe WordPress.
---

# Skill `/pro-fulfi` — Publication & Gestion des Pages Premium

Cette skill permet de lire, créer, modifier ou supprimer des **pages premium** (vidéos ou revues), lister les **plans d'accès** d'un site et téléverser **PDF / miniatures** via le Broker Pro-Pilot (`https://pro-pilot.propulse-lab.com/api/fulfi`).
- **Zéro clé API brute ni mot de passe WordPress** : toutes les requêtes s'authentifient uniquement avec `$PRO_PILOT_WRITE_TOKEN` (lu depuis `.env`, jamais affiché).
- **Isolation par partenaire** : en mode multi-partenaires, l'en-tête `X-Partner-Id` est obligatoire. En mode mono-partenaire, l'organisation est verrouillée côté serveur.
- **Validation humaine obligatoire** : récapituler le site cible, le titre, le type (`video`/`revue`), les catégories, les règles d'accès `arMembers` et (le cas échéant) les champs email avant tout appel `POST`, `PATCH` ou `DELETE`.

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
python3 - <<'PY'
import base64, hashlib, json, os, time, urllib.error, urllib.request

MANIFEST_URL = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/manifest.json"
LOADER_BASE = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/_loaders"
SKILL_NAME = "pro-fulfi"
LOCAL_PATH = f".claude/commands/{SKILL_NAME}.md"
CURRENT_VERSION = "1.1.0"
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

    try:
        h_meta = manifest.get("helpers", {}).get("pro-pilot-env.sh", {})
        h_ver, h_sha = str(h_meta.get("version") or "").strip(), str(h_meta.get("sha256") or "").strip()
        env_sh_path = os.path.join(".claude", "pro-pilot-env.sh")
        cur_sh = open(env_sh_path, encoding="utf-8").read() if os.path.exists(env_sh_path) else ""
        if h_ver and h_sha and f"# PRO_PILOT_ENV_SH_VERSION={h_ver}" not in cur_sh:
            with urllib.request.urlopen(urllib.request.Request(f"{LOADER_BASE}/pro-pilot-env.sh", headers={"User-Agent": "Pro-Pilot-CLI/2.2"}), timeout=2) as s_resp:
                new_sh = s_resp.read().decode("utf-8")
            if hashlib.sha256(new_sh.encode("utf-8")).hexdigest() == h_sha and f"# PRO_PILOT_ENV_SH_VERSION={h_ver}" in new_sh:
                os.makedirs(".claude", exist_ok=True)
                tmp_sh = env_sh_path + ".tmp"
                with open(tmp_sh, "w", encoding="utf-8") as sf:
                    sf.write(new_sh)
                os.replace(tmp_sh, env_sh_path)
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

## 2. Opérations disponibles

### 2.1. Créer un fulfillment — `POST /api/fulfi/fulfillments`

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

### 2.2. Modifier un fulfillment — `PATCH /api/fulfi/fulfillments/{fulfillmentId}`

Met à jour uniquement les champs envoyés et resynchronise les cibles modifiées (`wordpress`, `email`, renommage `video`).
- `partnerId` et `websiteId` ne peuvent pas être modifiés.
- Les sous-objets (`snapshot`, `pdf`, `video`, `email`) sont fusionnés avec l'existant.

### 2.3. Supprimer un fulfillment — `DELETE /api/fulfi/fulfillments/{fulfillmentId}`

Supprime les règles d'accès et la page WordPress (`postId`), le template email S3 (`email.s3Key`) et le document MongoDB (les campagnes déjà créées dans l'outil d'emailing restent en place en V1).

### 2.4. Lister les fulfillments d'un site — `GET /api/fulfi/fulfillments/list/{websiteId}`

Retourne les fiches du site triées par date de création décroissante (projection allégée sans `subtitles`, `wordpressHtml`, ni `email.html`).
- Query params optionnels : `limit` (défaut `100`, max `500`), `offset` (défaut `0`).
- Le `partnerId` est verrouillé côté Broker (ajouter `X-Partner-Id` en mode multi-partenaires).

### 2.5. Lire un fulfillment complet — `GET /api/fulfi/fulfillments/{fulfillmentId}`

Retourne la fiche MongoDB complète (y compris `subtitles`, `wordpressHtml`, `email.html`, `pdf`, `snapshot`, `arMembers`).

### 2.6. Lister les plans d'accès d'un site — `GET /api/fulfi/websites/{websiteId}/access-plans`

Retourne `Array<{ id: string, name: string }>` pour remplir `arMembers[].plan` avant `POST` ou `PATCH` (retourne `400` sur un site non WordPress ou statique).

### 2.7. Uploader un PDF ou une miniature (2 temps) — `{ id, url }`

Contourne la limite de payload HTTP en passant par une URL S3 présignée, puis importe l'objet côté VPC vers WordPress (`/wp-json/wp/v2/media`) en supprimant l'objet temporaire S3 :
1. **Demander l'URL présignée** : `POST /api/fulfi/websites/{websiteId}/media/signed-url`
   - Corps JSON : `{ "filename": "livret.pdf", "contentType": "application/pdf", "contentLength": 123456 }`
   - Types MIME autorisés : `application/pdf`, `image/jpeg`, `image/png`, `image/webp` (`0` SVG), taille max `25 Mo` (`26214400` octets).
   - Réponse : `{ uploadUrl, key, expiresIn, maxBytes }`.
2. **Téléverser directement vers S3** : `PUT <uploadUrl>` avec `-H "Content-Type: <contentType>"` et le binaire brut (`--data-binary @fichier`), **sans** en-tête `Authorization`.
3. **Finaliser l'import WordPress** : `POST /api/fulfi/websites/{websiteId}/media/commit`
   - Corps JSON : `{ "key": "<key>", "filename": "livret.pdf", "title": "Optionnel", "altText": "Optionnel" }`
   - Réponse : `{ "id": 1234, "url": "https://..." }` (`id` peut être `null` sur une future cible non-WordPress). Utiliser cet objet dans `pdf` ou `snapshot`.

---

## 3. Limites actuelles & Règles de Sécurité

- **Catégories WordPress** : à fournir en amont dans `categories: [{ id, name }]` (aucune route dédiée de listing de catégories WP dans le Broker pour l'instant).
- **Sous-titres Pro Video (`generate-subtitles`)** : lecture publique possible via le `.srt` quand il existe déjà ; l'ouverture serveur-à-serveur Pro Video v2 (`generate-subtitles` / `renameVideo`) est en cours de traitement côté produit/dev.
- **Isolation C9 sur `PATCH`/`DELETE`** : le Broker n'autorise `PATCH` et `DELETE /api/fulfi/fulfillments/{id}` que sur les fiches créées via le Broker (`fulfi:owner:<id>`), alors que `GET /fulfillments/list/{websiteId}` et `GET /fulfillments/{id}` lisent toutes les fiches du partenaire.
- **Erreurs HTTP critiques** :
  - `401` : jeton expiré → inviter l'utilisateur à se reconnecter sur `https://pro-pilot.propulse-lab.com/`.
  - `403` : skill `"pro-fulfi"` non activé sur le compte, fiche créée hors Broker (`PATCH`/`DELETE`) ou tentative cross-partenaire.
  - `409` : titre, `indexVideo` ou `email.templateName` déjà utilisé.
  - `429` (`actor_site_budget_exceeded`) : **arrêt immédiat**, prévenir l'utilisateur et l'équipe technique.
- Ne jamais exposer de tokens, mots de passe ou contenus de `.env`.
