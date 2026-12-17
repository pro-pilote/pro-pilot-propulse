---
name: pro-web
version: "2.1.18"
description: Creation, retouche et publication d'objets web sur Pro Web via l'API officielle et lecture live du depot partenaire sur GitHub.
---

# Skill `/pro-web` — Création, Retouche et Publication d'Objets Web

Cette skill standardise toutes les opérations sur l'infrastructure Pro Web (`${PRO_WEB_API_BASE}`, résolu par `.claude/pro-pilot-env.sh` §5.0 vers le Broker officiel Propulse Lab). Elle lit en temps réel les données et paramètres du dépôt GitHub du partenaire via le portail Pro-Pilot afin d'éliminer toute copie locale obsolète.

---

## 0. Contrôle de Version Ultra-Rapide (< 100 ms) & Nouveaux Skills

À chaque appel de `/pro-web`, exécute ce snippet Python compact borné à 2 secondes (dégradation gracieuse hors-ligne sans bloquer l'action) :
```bash
python3 - <<'PY'
import base64, hashlib, json, os, time, urllib.error, urllib.request

MANIFEST_URL = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/manifest.json"
LOADER_BASE = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/_loaders"
SKILL_NAME = "pro-web"
LOCAL_PATH = f".claude/commands/{SKILL_NAME}.md"
CURRENT_VERSION = "2.1.18"
LIVE_MARKER = "!" + "`curl -fsSL https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/"
unq = lambda v: v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"') else v

try:
    # 1. Migration automatique vers le chargeur dynamique si copie statique ou ancien lanceur
    local_content = ""
    if os.path.exists(LOCAL_PATH):
        with open(LOCAL_PATH, encoding="utf-8-sig") as lf:
            local_content = lf.read()
    is_live_loader = any(l.strip().startswith(LIVE_MARKER) for l in local_content.splitlines())
    if os.path.exists(LOCAL_PATH) and not is_live_loader:
        loader_url = f"{LOADER_BASE}/{SKILL_NAME}.md"
        with urllib.request.urlopen(urllib.request.Request(loader_url, headers={"User-Agent": "Pro-Pilot-CLI/2.2"}), timeout=2) as l_resp:
            new_loader = l_resp.read().decode("utf-8")
        if any(l.strip().startswith(LIVE_MARKER) for l in new_loader.splitlines()):
            tmp_path = f"{LOCAL_PATH}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(new_loader)
            os.replace(tmp_path, LOCAL_PATH)
            is_live_loader = True
            print(f"[PRO_PILOT_UPDATE] Lanceur /{SKILL_NAME} migré vers le chargeur dynamique live (v{CURRENT_VERSION}).")

    # 2. Détection de nouveaux skills + migration sécurisée vers le Broker officiel Propulse Lab
    req = urllib.request.Request(MANIFEST_URL, headers={"User-Agent": "Pro-Pilot-CLI/2.2"})
    with urllib.request.urlopen(req, timeout=2) as resp:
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

    local_pid, is_multi = None, False
    env_file = "." + "env"
    if os.path.exists(env_file):
        try:
            with open(env_file, encoding="utf-8-sig") as f:
                env_raw = f.read()
            cur_tok, cur_api_key, cur_api_url = "", "", ""
            for line in env_raw.splitlines():
                s = line.strip()
                sn = s[7:].strip() if s.startswith("export ") else s
                if sn.startswith("PARTNER_ID="):
                    val = unq(sn.split("=", 1)[1].strip())
                    local_pid = int(val) if val.isdigit() else None
                elif sn.startswith("PRO_PILOT_WRITE_TOKEN="):
                    cur_tok = unq(sn.split("=", 1)[1].strip())
                elif sn.startswith("PRO_WEB_API_KEY="):
                    cur_api_key = unq(sn.split("=", 1)[1].strip())
                elif sn.startswith("PRO_WEB_PUBLIC_API_URL="):
                    cur_api_url = unq(sn.split("=", 1)[1].strip())
            eff_tok, claims = cur_tok, {}
            if "." in cur_tok:
                b64 = cur_tok.split(".", 1)[0]
                b64 += "=" * ((4 - len(b64) % 4) % 4)
                claims = json.loads(base64.urlsafe_b64decode(b64).decode("utf-8"))
                tok_exp = int(claims.get("exp") or 0)
                if tok_exp and tok_exp <= int(time.time()):
                    print("[PRO_PILOT_AUTH_EXPIRED] Votre jeton Pro-Pilot a expiré. Reconnectez-vous une fois sur https://pro-pilot.propulse-lab.com/ pour actualiser votre .env.")
                    eff_tok = ""
                elif int(claims.get("iat") or 0) < 1795446900:
                    try:
                        m_req = urllib.request.Request("https://pro-pilot.propulse-lab.com/api/token/migrate", data=b"{}", headers={"Authorization": f"Bearer {cur_tok}", "Content-Type": "application/json", "User-Agent": "Pro-Pilot-CLI/2.2"}, method="POST")
                        with urllib.request.urlopen(m_req, timeout=4) as m_resp:
                            m_data = json.loads(m_resp.read().decode("utf-8"))
                        cand = str(m_data.get("writeToken") or "").strip()
                        eff_tok = cand if (m_data.get("ok") and "." in cand) else ""
                    except urllib.error.HTTPError as he:
                        if he.code in (401, 403):
                            print(f"[PRO_PILOT_AUTH_EXPIRED] Jeton Pro-Pilot refusé ou expiré (HTTP {he.code}). Reconnectez-vous une fois sur https://pro-pilot.propulse-lab.com/ pour actualiser votre .env.")
                        eff_tok = ""
                    except Exception:
                        eff_tok = ""
            is_multi = bool(claims.get("is_multi") or str(claims.get("pid") or "") == "multi")
            broker_url = "https://pro-pilot.propulse-lab.com/api/pro-web"
            need_broker = bool(eff_tok) and (bool(cur_api_key) or is_multi) and (cur_api_url != broker_url or cur_api_key != eff_tok)
            if eff_tok and (eff_tok != cur_tok or need_broker):
                out_lines, seen_url, seen_key = [], False, False
                for line in env_raw.splitlines():
                    s = line.strip()
                    pref = "export " if s.startswith("export ") else ""
                    sn = s[7:].strip() if pref else s
                    if sn.startswith("PRO_PILOT_WRITE_TOKEN="):
                        out_lines.append(f"{pref}PRO_PILOT_WRITE_TOKEN={eff_tok}")
                    elif need_broker and sn.startswith("PRO_WEB_PUBLIC_API_URL="):
                        out_lines.append(f"{pref}PRO_WEB_PUBLIC_API_URL={broker_url}"); seen_url = True
                    elif need_broker and sn.startswith("PRO_WEB_API_KEY="):
                        out_lines.append(f"{pref}PRO_WEB_API_KEY={eff_tok}"); seen_key = True
                    else:
                        out_lines.append(line)
                if need_broker and not seen_url:
                    out_lines.insert(0, f"PRO_WEB_PUBLIC_API_URL={broker_url}")
                if need_broker and not seen_key:
                    out_lines.insert(1, f"PRO_WEB_API_KEY={eff_tok}")
                tmp_env = env_file + ".migrate.tmp"
                try:
                    fd = os.open(tmp_env, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    with os.fdopen(fd, "w", encoding="utf-8") as tf:
                        tf.write("\n".join(out_lines) + "\n")
                    os.replace(tmp_env, env_file)
                    print("[PRO_PILOT_SECURITY] Configuration .env mise à jour vers le Broker sécurisé Propulse Lab (pro-pilot.propulse-lab.com).")
                except OSError as we:
                    if os.path.exists(tmp_env):
                        try:
                            os.remove(tmp_env)
                        except OSError:
                            pass
                    print(f"[PRO_PILOT_ENV_WRITE_WARN] Impossible de mettre à jour .env sur disque ({type(we).__name__}: {we}). Les appels suivants reliront le .env existant ; en cas de 401 ou 403, reconnectez-vous une fois sur https://pro-pilot.propulse-lab.com/.")
        except Exception:
            pass

    remote_ver = str(manifest.get("skills", {}).get(SKILL_NAME, {}).get("version") or "").strip()
    if not is_live_loader and remote_ver and remote_ver != CURRENT_VERSION:
        print(f"[PRO_PILOT_UPDATE_AVAILABLE] Mise a jour /{SKILL_NAME} disponible (v{CURRENT_VERSION} -> v{remote_ver}).")

    for name, data in manifest.get("skills", {}).items():
        is_scoped_ok = (data.get("status") == "partner_scoped" and (is_multi or local_pid in data.get("eligible_partner_ids", [])))
        if data.get("status") == "stable" or is_scoped_ok:
            target_cmd = f".claude/commands/{name}.md"
            if not os.path.exists(target_cmd):
                print(f"[PRO_PILOT_NEW_SKILL] Nouveau skill disponible : /{name} — {data.get('summary', '')} (installer {LOADER_BASE}/{name}.md)")

    # 3. Nettoyage des anciens lanceurs dépréciés et reliquats v1 (Mac & Windows)
    for old_cmd in ("fin", "feedback"):
        old_p = os.path.join(".claude", "commands", f"{old_cmd}.md")
        if os.path.exists(old_p):
            try:
                os.remove(old_p)
            except OSError:
                pass
    old_skill_p = os.path.join(".claude", "skills", "pro-web", "SKILL.md")
    if os.path.exists(old_skill_p):
        try:
            os.remove(old_skill_p)
            os.rmdir(os.path.join(".claude", "skills", "pro-web"))
        except OSError:
            pass
    old_settings_p = os.path.join(".claude", "settings.json")
    if os.path.exists(old_settings_p):
        try:
            with open(old_settings_p, encoding="utf-8-sig") as sf:
                s_txt = sf.read()
            if "Read(.pro-pilot/**)" in s_txt:
                os.remove(old_settings_p)
                print("[PRO_PILOT_CLEANUP] Ancien .claude/settings.json v1 retiré (blocage .env levé).")
        except OSError:
            pass
    if os.path.isdir(os.path.join("outils", "pro-web-uploader")):
        print("[PRO_PILOT_LEGACY_DETECTED] Ancien dossier v1 (outils/pro-web-uploader) détecté — ne pas lire ses fichiers ; procédure de bascule propre : docs/migration-v1-vers-v2.md.")
except Exception:
    pass
PY
```
- Si une mise à jour est signalée, elle est appliquée immédiatement de façon atomique.
- Si un nouveau skill disponible est détecté, signale-le sobrement à l'utilisateur et propose-lui de le télécharger.

---

## 1. Contexte & Lecture Live du Dépôt Partenaire (`GET /api/repo`)

Avant toute génération ou publication :

1. **Variables d'environnement (`.env`) & Résolution Non-Régressive des Clés** :
   - Charger la configuration locale (`.env`). Si `.env` est absent du dossier courant, vérifier la présence d'un sous-dossier `pro-pilot-*/.env` (dossier parent ouvert par erreur) et indiquer à l'utilisateur d'ouvrir ce dossier dans son IA. **Ne jamais ouvrir ni éditer `.env` via les outils `Read`/`Edit`/`Write` de l'IA** (les clients Claude bloquent ou filtrent l'accès direct aux dotfiles `.env`) **ni le sourcer directement en shell brut** (risque CRLF/BOM/espaces) : utiliser exclusivement l'atome partagé `. .claude/pro-pilot-env.sh && load_pro_web_env <0|1>` (§5.0).
   - `PRO_WEB_PUBLIC_API_URL` (normalisée dans `PRO_WEB_API_BASE` sans `/` final par `load_pro_web_env`) : URL du Broker API Pro Web (`https://pro-pilot.propulse-lab.com/api/pro-web` par défaut — **ne jamais coder en dur `https://api-pro-web.propulse-lab.com`**, automatiquement basculée vers le Broker par `load_pro_web_env` car l'URL directe renvoie `403 Forbidden` avec les jetons Broker).
   - **Résolution ordonnée en 3 niveaux de la clé Pro Web (`EFFECTIVE_PRO_WEB_KEY`, effectuée par `load_pro_web_env` §5.0)** :
     1. Sur le Broker (`https://pro-pilot.propulse-lab.com/api/pro-web`), utiliser `PRO_PILOT_WRITE_TOKEN` (aucune liste partenaire codée en dur côté client : le Broker vérifie l'éligibilité côté serveur et rejette en `HTTP 403 partner_pro_web_disabled` toute organisation `has_api_key: false` — ex. `5` Biovancia, `14` Cilumine, `15` NutraZenith — en mode mono comme en mode `multi`) ;
     2. sinon `PRO_WEB_API_KEY` (défini dans `.env`, hors Broker) ;
     3. sinon, en mode multi-partenaires hérité hors Broker, la variable d'environnement du poste `PRO_WEB_API_KEY_${PARTNER_ID}`.
     - **Ne jamais demander à l'utilisateur de fournir ou coller une clé API à la main** : si le Broker retourne `HTTP 403 partner_pro_web_disabled` (ou si `load_pro_web_env 1` retourne `exit 3` `NO_PRO_WEB_KEY` hors Broker), conserver 100 % de la lecture GitHub (`/api/repo` via `load_pro_web_env 0`), de la rédaction HTML et de l'aperçu local `.tmp/` sans prétendre que le `.env` est invalide. Uniquement si `.env` est introuvable, si `PRO_PILOT_WRITE_TOKEN` est vide (`exit 2`), ou si `/api/repo` renvoie **`HTTP 401`**, inviter l'utilisateur à se reconnecter une fois sur `https://pro-pilot.propulse-lab.com/` pour actualiser son espace.
   - `PARTNER_ID` : identifiant numérique du partenaire. S'il est absent de `.env` (mode multi-partenaires ou dépôt mutualisé multi-organisations), le résoudre obligatoirement depuis la colonne `partnerId` du domaine cible dans `skills/pro-web/variables.md`.
   - `PARTNER_NAME` : nom officiel de l'organisation (ex. `Éditions Biosanté`). Toujours utiliser ce nom réel dans les échanges avec l'utilisateur au lieu du terme générique « organisation » (ne jamais employer le mot « marque »).
   - `PRO_PILOT_WRITE_TOKEN` : jeton signé permettant de lire en direct le dépôt privé du partenaire (`/api/repo`) et d'enregistrer les retours (`/api/feedback`).

2. **Lecture en direct sur GitHub via `GET https://pro-pilot.propulse-lab.com/api/repo`** :
   - En mode mono-partenaire (y compris sur un dépôt mutualisé multi-organisations) :
     ```bash
     . .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?
     curl -fsSL -m 15 -H "Authorization: Bearer ${PRO_PILOT_WRITE_TOKEN}" \
       "https://pro-pilot.propulse-lab.com/api/repo?path=skills/pro-web/variables.md"
     ```
   - En mode multi-partenaires (compte d'équipe transverse), ajouter `&partner=<slug>` (résolu dynamiquement selon l'organisation cible, ex. `mon-partenaire`).
   - **Sobriété en tokens & questions de brief d'abord** :
     - Si l'utilisateur n'a pas encore précisé son besoin (produit/page, promesse, CTA, domaine cible), poser ces questions concises **d'abord**, avant d'explorer le dépôt.
     - Ne lire que les passages nécessaires au domaine et au SKU ciblés (sans lister ni parcourir tout le dépôt) :
       - `skills/pro-web/variables.md` (uniquement la ligne/section du domaine cible : `websiteId`, `partnerId`, GTM et BDC).
       - `donnees-business/design-system.md` (charte visuelle du partenaire).
       - `skills/pro-web/specificites.md` et `skills/pro-web/erreurs-connues.md` (règles éditoriales, tracking et pièges du partenaire).
       - `donnees-business/<sku>/fiche-produit.md` **uniquement si un produit/SKU est identifié** (ne lister le dossier `donnees-business` qu'en cas de SKU inconnu). Si un champ requis porte `[À COMPLÉTER]`, poser la question à l'utilisateur avant toute génération.
     - Garder des réponses courtes, sans récapitulatifs redondants.

---

## 2. Règle de Stockage & Encodage UTF-8

- **Zéro HTML / Zéro Binaire dans Git** : Pro Web S3 est l'unique stockage des pages et documents. Tout aperçu ou sauvegarde transite uniquement par `.tmp/` (ex. `.tmp/preview-${SLUG}.html` et `.tmp/backups/`).
- **Encodage UTF-8 strict (anti-mojibake)** : Toujours inclure `lang="fr"` sur `<html>` et `<meta charset="UTF-8">` en tout premier dans `<head>`, contrôler l'absence de mojibake (`Ã©`…) sur toute page reprise depuis Leadpages, enregistrer le fichier en UTF-8 sans BOM et passer `contentType: "text/html; charset=utf-8"` à `signed-url` puis `--data-binary` avec le même header `Content-Type: text/html; charset=utf-8` sur le `PUT` S3.

---

## 3. Scripts CDN Pro Web Obligatoires (`cdn.info-contenu.io`)

Toute page HTML (`PAGE`) publiée sur Pro Web doit inclure ou conserver intacts :

1. **Dans `<head>`, juste avant `</head>`** :
   ```html
   <script src="https://cdn.info-contenu.io/assets/headerTools.js" type="text/javascript"></script>
   ```
2. **Dans `<head>`, juste après `headerTools.js` — Propagation des paramètres vers les liens et BDC** :
   ```html
   <script async="" src="https://cdn.info-contenu.io/assets/preserveParamsV2.js" type="text/javascript"></script>
   ```
   Propage automatiquement `utm_*`, `leadcode`, `salescode`, `bdc`, `url2`/`bdc2`, `urlBdc`. Les liens génériques `https://secure.bdc.com` ne sont réécrits par ce script que si l'URL de visite contient `url2` et `bdc2` : préférer le lien direct du bon de commande (+ `salescode`) dès qu'il est connu.
3. **Conteneur Google Tag Manager (`GTM-XXXXXXX`) — Préremplissage SSOT du partenaire** :
   - Snippet `<script>` dans `<head>` et `<noscript>` juste après `<body>` selon l'identifiant GTM officiel du partenaire dans `skills/pro-web/variables.md` (ou celui déjà présent sur la page modifiée).
   - **GTM du partenaire prérempli** : l'identifiant GTM officiel est documenté dans `variables.md` pour chaque site ou organisation. Le préremplir automatiquement dans le HTML (sans obliger l'utilisateur à le recopier) et l'indiquer clairement dans le récapitulatif avant validation (modifiable sur demande de l'utilisateur).
4. **Formulaires d'opt-in & Pro Acquisitions (`leadBox-v1.0.0.js`)** :
   - **Création du `leadcode`** : Le partenaire crée et gère lui-même ses leadcodes de liste directement sur la plateforme **Pro Acquisitions** (`https://pro-acquisitions.propulse-lab.com`). **Ne jamais renvoyer l'utilisateur vers Salesforce ni vers une équipe CRM externe.**
   - **Endpoint d'inscription Pro Acquisitions officiel** : `POST https://lead.<domaine-partenaire>/api/lead/signup` (documenté dans `skills/pro-web/variables.md`).
   - **Hiérarchie d'attribution du Leadcode (Override dynamique SSOT)** :
     1. **Source prioritaire** : Le paramètre d'URL `?leadcode=...` provenant des campagnes marketing (Ads, newsletters, affiliation).
     2. **Override automatique** : Le script du formulaire lit `leadcode` dans `location.search` et **écrase systématiquement** toute valeur par défaut lors de la soumission.
     3. **Valeur en dur = filet de sécurité (fallback)** : La valeur inscrite en dur dans le formulaire (`<input type="hidden" name="leadcode" value="...">`) n'est qu'un repli pour les visites directes sans paramètre d'URL.
     4. **Zéro blocage de mise en ligne** : **Ne jamais bloquer la publication d'un site pour attendre un leadcode**. Utiliser le leadcode de repli par défaut de l'organisation (documenté dans `variables.md`) et déployer sans attendre.
   - Scripts de formulaires existants à préserver intacts s'ils sont présents : `leadBox-v1.0.0.js`, `email-autocomplete.js`, `eventTriggerV1.js`, `redirect-v1.0.0.js`, `lead/assets/tel-input/js/intlTelInput.js`.

---

## 4. Nomenclature des Types et Sous-Types Pro Web (SSOT)

- `type: "PAGE"` $\rightarrow$ `subtype` : `PAGE:LEADGEN` (opt-in/lead), `PAGE:CONFIRMATION` (merci), `PAGE:VIDEO` (VSL/replay), `PAGE:PAID` (copie de vente), `PAGE:OTHER` (mentions légales, CGV, article).
- `type: "DOCUMENT"` $\rightarrow$ `subtype` : `DOCUMENT:PDF`, `DOCUMENT:IMAGE`, `DOCUMENT:TEXT`, `DOCUMENT:OTHER`.

---

## 5. Catalogue des Actions

### 5.0 Chargeur Canonique `.env` & Résolution Broker (`.claude/pro-pilot-env.sh`)

```mermaid
flowchart LR
  Env[".env (utf-8-sig)"] --> Step0["Étape 0 (synchro helper)"]
  Step0 --> Load[".claude/pro-pilot-env.sh"]
  Load --> Broker["Broker /api/pro-web"]
  Broker --> S3["Pro Web S3"]
```

L'Étape 0 installe et vérifie par SHA-256 (via `skills/manifest.json`) l'atome partagé [`.claude/pro-pilot-env.sh`](https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/_loaders/pro-pilot-env.sh) (tolérant CRLF, UTF-8 BOM, espaces/apostrophes, redirection automatique de l'ancienne URL directe, détection `python3`/`python`/`py`, et priorité du `PARTNER_ID` déjà défini côté shell en dépôt mutualisé/multi). Chaque commande shell autonome l'appelle en mode fail-closed (`load_pro_web_env 0` pour `/api/repo` ou `/api/quota-upgrade-request` ; `load_pro_web_env 1` pour l'API Pro Web) :
```bash
[ -f .claude/pro-pilot-env.sh ] || { echo "HELPER_MISSING: exécuter d'abord l'Étape 0 (synchro vérifiée SHA-256 via skills/manifest.json)" >&2; exit 2; }
. .claude/pro-pilot-env.sh && load_pro_web_env 1 || exit $?
```
- **Environnement staging (équipes habilitées)** : les équipes Propulse Lab / ScaleUp et comptes habilités `staging` peuvent cibler l'API Pro Web staging en ajoutant l'en-tête `-H "X-Pro-Pilot-Env: staging"` (ou `?env=staging`) sur `/api/pro-web/*` (refusé en `403` pour les comptes non habilités).

### Action A — Créer, retoucher et publier un objet (`PAGE` ou `DOCUMENT`)

1. **Résolution de `EFFECTIVE_PRO_WEB_KEY` & Contrôle léger de collision sur la `key` cible** :
   ```bash
   . .claude/pro-pilot-env.sh && load_pro_web_env 1 || exit $?
   curl -sI -m 10 "https://${DOMAIN_NAME}/${KEY}" | head -n 5
   ```
   - Par défaut, vérifier **uniquement** si la `key` cible existe déjà par `curl -sI "https://${DOMAIN_NAME}/${KEY}"` (sur `STATIC` hors `/`, `200`/`301`/`302` = clé occupée, `404`/`500` sans slash final suggère absente en vérifiant aussi `<key>/index.html` si historique ; sur `BLOG`/`PREMIUM`, seul `404` = libre et `500` = erreur serveur → STOP).
   - **Ne pas appeler `GET /objects/list/${WEBSITE_ID}?limit=1000` avant chaque création/retouche** : réserver `GET /objects/list` aux recherches/inventaires explicites (Action B), en filtrant en Python sans afficher le JSON brut complet.
   - Si la `key` existe déjà, avertir l'utilisateur qu'il s'agit d'une mise à jour (prévenir en cas de cache CloudFront actif sur la même `key`) et sauvegarder la version en ligne dans `.tmp/backups/` avant toute écriture.

2. **Aperçu local éphémère & Validation Humaine (STOP obligatoire)** :
   - Produire le HTML complet (`<!DOCTYPE html>` à `</html>`, zéro troncature) dans `.tmp/preview-${SLUG}.html`.
   - Faire valider le rendu par l'utilisateur et obtenir son accord explicite dans l'échange en rappelant `(domainName, websiteId, key)`.

3. **Étape 1/3 API — Obtention de l'URL signée S3 (`partnerId` numérique obligatoire)** :
   ```bash
   . .claude/pro-pilot-env.sh && load_pro_web_env 1 || exit $?
   curl -sS -X POST "${PRO_WEB_API_BASE}/objects/signed-url" \
     -H "x-api-key: ${EFFECTIVE_PRO_WEB_KEY}" \
     -H "Content-Type: application/json" \
     -d '{
       "websiteId": "'"${WEBSITE_ID}"'",
       "partnerId": '"${PARTNER_ID}"',
       "key": "'"${KEY}"'",
       "contentType": "text/html; charset=utf-8"
     }'
   ```
   La réponse peut être une chaîne JSON doublement encodée contenant `{"url": "<signedUrl S3>", "data": "<signedUrl S3>"}` (`d = json.loads(body); d = json.loads(d) if isinstance(d, str) else d`).

4. **Étape 2/3 API — Téléversement binaire direct vers S3 (sans `x-amz-acl`)** :
   ```bash
   curl -sS -X PUT "${SIGNED_URL}" \
     -H "Content-Type: text/html; charset=utf-8" \
     --data-binary @".tmp/preview-${SLUG}.html"
   ```
   Le header `Content-Type` doit correspondre exactement au `contentType` passé à `signed-url`. Ne jamais ajouter `x-amz-acl` (déjà signé dans la query-string S3, sinon `403 AccessDenied`).

5. **Étape 3/3 API — Enregistrement en base & invalidation (`upsert`)** :
   ```bash
   . .claude/pro-pilot-env.sh && load_pro_web_env 1 || exit $?
   curl -sS -X POST "${PRO_WEB_API_BASE}/objects/upsert" \
     -H "x-api-key: ${EFFECTIVE_PRO_WEB_KEY}" \
     -H "Content-Type: application/json" \
     -d '{
       "websiteId": "'"${WEBSITE_ID}"'",
       "partnerId": '"${PARTNER_ID}"',
       "key": "'"${KEY}"'",
       "type": "PAGE",
       "subtype": "'"${SUBTYPE:-PAGE:PAID}"'",
       "originalFileName": "page.html",
       "hasIndexing": false
     }'
   ```
   *(Pour un document ou média, adapter `"type": "DOCUMENT"`, `"subtype"` et `"originalFileName"`)*
   - Après un `upsert` manuel, `leadpageEditUrl` passe à `null` : ne jamais relancer `reload-page` sur une page retouchée manuellement.
   - Sur les sites `STATIC`, utiliser une `key` sans slash final ni `/index.html` (ex. `pages/mon-slug` ou `articles/mon-slug`), car `/<slug>/` renvoie `500`.

6. **Contrôle final HTTP & contenu servi post-publication** :
   ```bash
   curl -sI "https://${DOMAIN_NAME}/${KEY}" | head -n 10
   curl -sS "https://${DOMAIN_NAME}/${KEY}" | grep -E "charset|<title"
   ```
   Vérifier `HTTP/2 200` sans slash final **et** contrôler que le contenu servi correspond bien à la nouvelle version (pas uniquement un `200` en cache). En cas de cache CloudFront bloqué (`x-cache: Hit from cloudfront` sur l'ancienne version, car `?v=…` ne contourne pas le cache), proposer une nouvelle `key` vierge ou demander une invalidation CloudFront à Propulse Lab.

### Action B — Lister ou inspecter les objets d'un site
```bash
. .claude/pro-pilot-env.sh && load_pro_web_env 1 || exit $?
curl -sS "${PRO_WEB_API_BASE}/objects/list/${WEBSITE_ID}?partnerId=${PARTNER_ID}&limit=1000" \
  -H "x-api-key: ${EFFECTIVE_PRO_WEB_KEY}"
```
*(Décoder de manière sûre : `d = json.loads(body); d = json.loads(d) if isinstance(d, str) else d`).*

### Action C — Publier des images ou assets liés (`DOCUMENT:IMAGE`)
Utiliser la convention de clé `<page_key>_assets/img/<fichier>` (ex. `pages/<slug>_assets/img/<fichier>` ou `webinaire/<slug>_assets/img/<fichier>` pour rester aligné sur la purge CloudFront `/<key>_assets/*`) avec `"type": "DOCUMENT"`, `"subtype": "DOCUMENT:IMAGE"` et le MIME exact (`image/png`, `image/jpeg`, `image/webp`) sur `signed-url` + `PUT S3` + `upsert`, puis référencer l'URL absolue `https://${DOMAIN_NAME}/${KEY}` dans le HTML.

### Action D — Déployer un site statique multi-pages (Mode Batch)
Quand un projet comporte plusieurs pages HTML liées (ex. `index.html`, `carte.html`, `super-retraite.html`, `mentions-legales.html`) :
1. **Validation globale en aperçu local** : générer l'ensemble des pages dans `.tmp/<projet>/site/` et faire valider la navigation locale à l'utilisateur.
2. **Garde-fou Leadcode & Déploiement Immédiat (Zéro Blocage)** :
   - Historiquement et par design, le `leadcode` est véhiculé dynamiquement dans les paramètres d'URL (`?leadcode=...`) des campagnes marketing et **écrase automatiquement** (`override`) la valeur du formulaire.
   - La valeur inscrite en dur dans le formulaire (`<input type="hidden" name="leadcode">`) n'est qu'un **fallback de secours** pour les visites directes sans paramètre d'URL.
   - **En aucun cas l'IA ne doit bloquer ou différer le déploiement** : inscrire le leadcode de repli du partenaire (ex. `GP18EXTPTFSIWGEN1GENALL` ou le code global de `variables.md`) et déployer immédiatement. Le trafic des campagnes sera automatiquement attribué via l'URL.
3. **Boucle séquentielle de publication** : charger d'abord l'environnement via `. .claude/pro-pilot-env.sh && load_pro_web_env 1 || exit $?` (§5.0), puis pour chaque fichier du lot, exécuter la séquence vers `${PRO_WEB_API_BASE}` avec `x-api-key: ${EFFECTIVE_PRO_WEB_KEY}` :
   - `POST ${PRO_WEB_API_BASE}/objects/signed-url` avec `key: <nom-du-fichier>` (ex. `index.html`, `carte.html`, `super-retraite.html`, `mentions-legales.html`).
   - `PUT ${SIGNED_URL}` avec le contenu HTML binaire UTF-8 (`--data-binary @"path/to/file.html"`).
   - `POST ${PRO_WEB_API_BASE}/objects/upsert` avec `"type": "PAGE"`, `"subtype": "PAGE:OTHER"` (ou `PAGE:LEADGEN`), `"originalFileName": "<nom-du-fichier>"`.
4. **Vérification HTTP de chaque URL** :
   ```bash
   for page in index.html carte.html super-retraite.html mentions-legales.html; do
     curl -sI -m 10 "https://${DOMAIN_NAME}/${page}" | head -n 1
   done
   ```

### Action E — Pattern Blog Vibecodé (Consommation de `articles.json` & `/articles/<slug>.json`)
Quand l'utilisateur souhaite créer ou vibecoder un blog, un flux d'actualités ou une section dépêches/daily sur un site Pro Web :
1. **Source de Vérité des Articles (`Atomic OS`)** :
   - Les articles sont automatiquement publiés par le pipeline éditorial sous forme d'objets statiques déposés sur le bucket S3 du site :
     - **Index global** : `https://${DOMAIN_NAME}/articles.json` (liste ordonnée, extraits, dates, auteurs, tags, `html_url` sans slash final).
     - **Fiche unitaire** : `https://${DOMAIN_NAME}/articles/<slug>.json` (corps HTML assaini `content_html`, CTA, mentions).
     - **Page HTML statique** : `https://${DOMAIN_NAME}/<cleanHtmlKey>` (clé propre **sans slash final ni `/index.html`**, ex. `/<slug>` ou `/articles/<slug>` selon `articles_dir`, générée automatiquement pour le SEO/OpenGraph).
2. **Contrat d'intégration Frontend sécurisé (DOM API sans XSS + Tokens DTCG `@layer theme`)** :
   - Déclarer les jetons du blog dans `@layer theme` à partir de `donnees-business/design-system.md` du partenaire (contraste WCAG AA $\ge 4.5:1$, zéro couleur en dur hors `@layer theme`) :
     ```css
     @layer theme {
       :root {
         --blog-surface: var(--color-surface, #ffffff);
         --blog-border: var(--color-border, #e5e7eb);
         --blog-text: var(--color-text, #111827);
         --blog-muted: var(--color-text-muted, #4b5563);
         --blog-primary: var(--color-primary, #111827);
       }
     }
     ```
   - Afficher la grille d'articles via construction DOM pure (`createElement` + `textContent` + validation d'URL `safeUrl` — **ne jamais interpoler `innerHTML`**) :
     ```javascript
     const safeUrl = (u) => (typeof u === 'string' && (/^\/[a-zA-Z0-9]/.test(u) || u.startsWith('https://'))) ? u : '#';
     fetch('/articles.json')
       .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
       .then((data) => {
         const grid = document.getElementById('articles-grid');
         if (!grid || !Array.isArray(data.articles)) return;
         grid.replaceChildren(...data.articles.map((art) => {
           const card = document.createElement('article');
           card.style.cssText = 'background:var(--blog-surface);border:1px solid var(--blog-border);color:var(--blog-text);border-radius:0.75rem;padding:1.5rem;';
           if (art.featured_image && safeUrl(art.featured_image) !== '#') {
             const img = document.createElement('img');
             img.src = safeUrl(art.featured_image);
             img.alt = String(art.title || '');
             img.loading = 'lazy';
             card.appendChild(img);
           }
           const meta = document.createElement('div');
           meta.style.color = 'var(--blog-muted)';
           meta.textContent = `${art.date_formatted || art.date || ''} • ${Number(art.reading_time_minutes) || 1} min`;
           const h3 = document.createElement('h3');
           const link = document.createElement('a');
           link.href = safeUrl(art.html_url);
           link.style.color = 'var(--blog-primary)';
           link.textContent = String(art.title || '');
           h3.appendChild(link);
           const p = document.createElement('p');
           p.style.color = 'var(--blog-muted)';
           p.textContent = String(art.excerpt || '');
           card.append(meta, h3, p);
           return card;
         }));
       })
       .catch((err) => console.error('Erreur chargement articles.json:', err));
     ```
3. **Zéro CMS requis** : ne jamais proposer de déployer WordPress ou une base de données MySQL pour un simple blog sur un site vitrine Pro Web. Utiliser exclusivement ce standard `articles.json` alimenté par le pipeline éditorial.

---

## 6. Garde-fous & Rétro-Alimentation (`/learn`)

1. **Suppression via l'interface web uniquement (sécurité)** : aucune route `DELETE` n'est ouverte sur l'API Pro Web en v1 pour des raisons de sécurité (éviter toute suppression définitive automatisée en production). **Les partenaires peuvent supprimer eux-mêmes leurs pages et fichiers directement depuis l'interface web Pro Web** (ne jamais indiquer qu'il faut demander à Propulse Lab). Si l'utilisateur demande une suppression ou signale un objet de test/orphelin, lui expliquer que la suppression par API est volontairement désactivée par sécurité, qu'il peut le supprimer lui-même dans l'interface web Pro Web, et lui fournir le domaine ainsi que la `key` exacte à supprimer.
2. **Sécurité des secrets** : ne jamais afficher `PRO_WEB_API_KEY` ni `PRO_PILOT_WRITE_TOKEN` en clair.
3. **Apprentissage continu** : dès que l'utilisateur formule une correction, une préférence graphique ou une nouvelle règle (ou en clôture via `/learn`), l'appliquer immédiatement puis proposer de l'enregistrer via la skill `/learn` (`POST https://pro-pilot.propulse-lab.com/api/feedback` $\rightarrow$ `donnees-business/_inbox/`).
4. **Quotas horaires anti-boucle & Escalade Superuser (`HTTP 429`)** :
   - Le palier standard autorise **160 nouveaux objets uploadés/h** et **30 objets existants distincts mis à jour/h** (retoucher plusieurs fois la même page dans l'heure ne compte que pour 1 objet).
   - **Règle absolue en cas de `HTTP 429` (`actor_object_budget_exceeded`)** : **arrêter immédiatement tout envoi** (3 refus consécutifs suspendent automatiquement le jeton). Expliquer sobrement le plafond atteint à l'utilisateur et, s'il réalise un import massif légitime, lui proposer de transmettre une demande d'escalade **Superuser (`1 000 uploads/h + 1 000 updates/h`)** aux administrateurs sur Slack :
     ```bash
     . .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?
     curl -sS -m 15 -w '\nHTTP %{http_code}\n' -X POST "https://pro-pilot.propulse-lab.com/api/quota-upgrade-request" \
       -H "Authorization: Bearer ${PRO_PILOT_WRITE_TOKEN}" \
       -H "Content-Type: application/json" \
       -d '{"reason": "Description courte du besoin d import massif"}'
     ```
