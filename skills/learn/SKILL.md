---
name: learn
version: "2.2.11"
description: Apprentissage continu, enregistrement immédiat de règles et bilan rétrospectif complet de session dans donnees-business/_inbox/ sur GitHub via le portail Pro-Pilot.
---

# Skill `/learn` — Apprentissage Continu & Bilan Rétrospectif de Session

Cette skill permet de capitaliser sur l'expérience, d'enregistrer des préférences, corrections, règles éditoriales ou graphiques et d'effectuer le bilan complet d'une session de travail. Les enseignements sont enregistrés directement sur le dépôt GitHub privé du partenaire dans `donnees-business/_inbox/` sans manipulation Git manuelle ni conflit d'écriture.


---

## 0. Contrôle de Version Ultra-Rapide (< 100 ms) & Nouveaux Skills

À chaque appel de `/learn`, exécute ce snippet Python compact borné à 2 secondes (dégradation gracieuse hors-ligne sans bloquer l'action) :
```bash
python3 - <<'PY'
import base64, hashlib, json, os, time, urllib.error, urllib.request

MANIFEST_URL = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/manifest.json"
LOADER_BASE = "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/_loaders"
SKILL_NAME = "learn"
LOCAL_PATH = f".claude/commands/{SKILL_NAME}.md"
CURRENT_VERSION = "2.2.11"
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

    # 3. Nettoyage des anciens lanceurs dépréciés (Mac & Windows)
    for old_cmd in ("fin", "feedback"):
        old_p = os.path.join(".claude", "commands", f"{old_cmd}.md")
        if os.path.exists(old_p):
            try:
                os.remove(old_p)
            except OSError:
                pass
except Exception:
    pass
PY
```
- Si une mise à jour est signalée, elle est appliquée immédiatement de façon atomique.
- Si un nouveau skill stable est détecté, signale-le sobrement à l'utilisateur et propose-lui de le télécharger.

---

## 1. Deux Modes d'Utilisation

### Mode A : Enregistrement Inline (`/learn <règle ou correction>`)
Utilisé **en cours de travail** dès qu'une règle précise, une correction de style, une valeur de paramètre ou une préférence doit être retenue pour les prochaines fois :
- Exemples :
  - `/learn Toujours utiliser le vert émeraude #00C853 pour les boutons CTA de cette marque.`
  - `/learn Ne jamais afficher le bandeau de réassurance sur la vue mobile.`
  - `/learn Le logo officiel dans le header est logo-white.svg et non logo.png.`
- **Action de l'IA** : Rédiger une note concise ciblée, catégorisée et mappée vers le bon fichier cible.

### Mode B : Clôture & Bilan Rétrospectif de Session (`/learn` ou `/learn bilan`)
Utilisé **à la fin d'une session de travail**.
> **Règle absolue pour l'IA** : Tu **DOIS** parcourir l'intégralité du fil de discussion depuis le **premier message** de la session jusqu'au dernier. Tu ne dois pas te contenter des derniers échanges.

Tu dois extraire et structurer l'ensemble des enseignements de la session selon les 4 paniers obligatoires :

| Panier | Ce qui doit être scanné & extrait | Fichier cible de consolidation |
|---|---|---|
| **1. Corrections & Refus** | Toutes les rectifications faites par l'utilisateur (*« non pas ça », « aligne à gauche », « retire cette mention », « ce n'est pas la bonne formulation »*). | `skills/<skill>/erreurs-connues.md` |
| **2. Design & Identité** | Couleurs hexadécimales adoptées, logo retenu, espacements, typographies, styles de blocs validés. | `donnees-business/design-system.md` |
| **3. Copywriting & Métier** | Formulations éditoriales clés, mentions légales exigées, conditions de l'offre, arguments validés. | `skills/<skill>/specificites.md` / `donnees-business/<sku>/fiche-produit.md` |
| **4. Technique & Paramètres** | Variables d'environnement ajustées, slugs de sites, endpoints d'API, contournements de bugs validés. | `skills/<skill>/variables.md` |

Chaque point extrait doit mentionner :
- Le contexte (ce qui a été demandé / rencontré).
- La décision ou la correction actée.
- La recommandation concrète pour les futures sessions.

---

## 2. Enregistrement via le Portail Pro-Pilot (`POST /api/feedback`)

Procède en deux étapes propres (zéro expansion shell sur les backticks, guillemets ou `$` ; sous Windows, exécuter dans Git Bash ou enregistrer le script dans `.tmp/learn_submit.py` puis lancer `python .tmp/learn_submit.py`) :

### 2a. Écrire le contenu Markdown dans `.tmp/learn_note.md`

Rédige la note Markdown complète (titre, synthèse, points par panier, fichiers cibles) dans `.tmp/learn_note.md` via ton outil d'écriture de fichier (ou en terminal avec `mkdir -p .tmp` et un heredoc quoté `cat <<'EOF' > .tmp/learn_note.md`).

### 2b. Envoyer la note via Python autonome

Renseigne `SUBJECT`, `CATEGORY` (`"editorial"` par défaut) et `PARTNER` (vide en mono-partenaire, ou `<partner_slug>` en mode multi) en tête du script ci-dessous, puis exécute-le :

```bash
python3 - <<'PY'
import glob, json, os, sys, urllib.error, urllib.request

SUBJECT = "Bilan de session"
CATEGORY = "editorial"
PARTNER = ""
NOTE_PATH = os.path.join(".tmp", "learn_note.md")
unq = lambda v: v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"') else v

cfg, env_file = {}, "." + "env"
if not os.path.exists(env_file):
    sub_envs = sorted(glob.glob("pro-pilot-*/" + env_file))
    if sub_envs:
        print(f"Erreur: fichier de configuration absent ici mais detecte dans {sub_envs[0]} — placez-vous dans ce sous-dossier avant de relancer.")
        sys.exit(1)
else:
    with open(env_file, "r", encoding="utf-8-sig") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("export "):
                s = s[7:].strip()
            if "=" in s:
                k, v = s.split("=", 1)
                cfg[k.strip()] = unq(v.strip())

token = cfg.get("PRO_PILOT_WRITE_TOKEN", "").strip() or os.environ.get("PRO_PILOT_WRITE_TOKEN", "").strip()
if not token:
    print("Erreur: PRO_PILOT_WRITE_TOKEN manquant dans .env — reconnectez-vous une fois sur https://pro-pilot.propulse-lab.com/ pour actualiser votre espace.")
    sys.exit(1)

if not os.path.exists(NOTE_PATH):
    print(f"Erreur: fichier note introuvable ({NOTE_PATH}).")
    sys.exit(1)

with open(NOTE_PATH, "r", encoding="utf-8-sig") as nf:
    content = nf.read().strip()
if not content:
    print(f"Erreur: fichier note vide ({NOTE_PATH}).")
    sys.exit(1)

partner = PARTNER.strip() or cfg.get("PARTNER_SLUG", "").strip() or os.environ.get("PARTNER_SLUG", "").strip()
payload = {"subject": SUBJECT, "content": content, "category": CATEGORY}
if partner:
    payload["partner"] = partner

req = urllib.request.Request(
    "https://pro-pilot.propulse-lab.com/api/feedback",
    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "Pro-Pilot-CLI/2.2"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=15) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        try:
            os.remove(NOTE_PATH)
        except OSError:
            pass
        print(f"Succes: {res.get('path')} enregistre sur GitHub ({res.get('repo')}) - commit {str(res.get('commitSha', ''))[:7]}")
except urllib.error.HTTPError as err:
    if err.code == 401:
        print("SESSION_EXPIRED_401: Jeton expiré ou renouvelé — reconnectez-vous une fois sur https://pro-pilot.propulse-lab.com/ pour actualiser l'espace.")
    elif err.code in (403, 423):
        print(f"Erreur HTTP {err.code}: accès ou écritures refusés ({err.read().decode('utf-8', errors='replace')}).")
    else:
        print(f"Erreur HTTP {err.code}: {err.read().decode('utf-8', errors='replace')}")
    sys.exit(1)
except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as err:
    print(f"Erreur reseau ou format reponse: {err}")
    sys.exit(1)
PY
```

---

## 3. Confirmation Utilisateur

Confirme sobrement à l'utilisateur :
- La liste concise des enseignements majeurs retenus (par catégorie).
- Le chemin d'enregistrement sur GitHub dans `donnees-business/_inbox/` retourné par l'API.
- Le rappel que ces règles seront prises en compte lors des prochaines sessions.
