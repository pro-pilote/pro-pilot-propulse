# PRO_FULFI_HELPER_VERSION=1.2.2
"""Helper /pro-fulfi : vidéo et sous-titres, export PDF, appels Broker. N'affiche jamais le jeton.
  python3 -I .claude/pro-fulfi.py video  <source.txt> <dossier>        code d'intégration / lien ?name= / identifiant
  python3 -I .claude/pro-fulfi.py pdf    <livret.html> <livret.pdf>
  python3 -I .claude/pro-fulfi.py get    <chemin> [sortie.json]         ex. /fulfillments/list/<websiteId>?limit=100
  python3 -I .claude/pro-fulfi.py fiche  <dossier> <page.json> <fiche.json>
  python3 -I .claude/pro-fulfi.py send   <POST|PATCH|DELETE> <chemin> <corps.json|-> <sortie.json>
  python3 -I .claude/pro-fulfi.py upload <websiteId> <fichier> <titre> <sortie.json> [nom-publié]
Variables : PRO_PILOT_WRITE_TOKEN et PARTNER_ID (exportées par load_pro_web_env 0 ; en mode multi-partenaires, exporter PARTNER_ID=<id>).
Optionnel : PRO_PILOT_ENV=staging pour cibler l'environnement staging (réservé aux comptes habilités)."""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, urllib.error, urllib.parse, urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UA = "Pro-Pilot-CLI/2.2"
ID_RE = r"(\d{4})_(\d{2})_([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
PLAYER_RE = (r"<div[^>]*pro-video-player[^>]*>\s*</div>\s*<script[^>]*player\.js[^>]*>\s*</script>\s*"
             r"<script[^>]*>(?:(?!</script>).)*?setSource\(.*?</script>")
PLAYER_PARAMS = ("autoplay=false&showProgressBar=true&showRemainingTime=true&showFullScreenToggle=true&muted=false"
                 "&showPlayButton=true&showSpeedRate=true&skipTime=true&scaleThumbnailToFit=false&responsive=true"
                 "&animationAutoplay=false")
SECRETS = ("PRO_PILOT_WRITE_TOKEN", "EFFECTIVE_PRO_WEB_KEY", "PRO_WEB_API_KEY")


def stop(msg, code=1):
    print(msg)
    sys.exit(code)


HOST_RE = r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.propulse-lab\.com"


def broker_base():
    """Base du Broker, reconstruite à partir du seul hôte validé (le jeton ne part que là)."""
    raw = os.environ.get("PRO_PILOT_PORTAL_URL", "").strip() or "https://pro-pilot.propulse-lab.com"
    try:
        u = urllib.parse.urlsplit(raw)
        host = (u.hostname or "").lower()
        ok = (u.scheme == "https" and re.fullmatch(HOST_RE, host) and u.port in (None, 443)
              and "@" not in u.netloc and "?" not in raw and "#" not in raw and u.path in ("", "/"))
    except ValueError:  # port ou IPv6 invalide
        ok = False
    if not ok:
        # ne pas réafficher la valeur : elle pourrait contenir des identifiants
        stop("PORTAIL_REFUSE : PRO_PILOT_PORTAL_URL doit valoir https://<sous-domaine>.propulse-lab.com "
             "(sans chemin, paramètres, fragment ni identifiants).")
    return f"https://{host}/api/fulfi"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # jamais suivre une redirection : le jeton ne doit partir que vers le Broker


def http(method, url, body=None, headers=None, timeout=60, follow=True):
    req = urllib.request.Request(url, data=body, method=method, headers=dict({"User-Agent": UA}, **(headers or {})))
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


def public(url):
    """GET public (vidéo, miniature, sous-titres) : (0, "", b"") si l'hôte est injoignable."""
    try:
        return http("GET", url, timeout=30)
    except Exception:
        return 0, "", b""


def token():
    tok = os.environ.get("PRO_PILOT_WRITE_TOKEN", "").strip()
    if not tok:
        stop("PRO_PILOT_WRITE_TOKEN absent : lancer d'abord `. .claude/pro-pilot-env.sh && load_pro_web_env 0`.", 2)
    return tok


def partner_id():
    return os.environ.get("PARTNER_ID", "").strip()


def broker(method, path, body=None, timeout=60):
    """Appel au Broker sans redirection. Écriture sans réponse sûre -> RESULTAT_INCONNU (ne jamais renvoyer)."""
    tok = token()
    h = {"Authorization": "Bearer " + tok, "Content-Type": "application/json"}
    pid = partner_id()
    if pid:
        h["X-Partner-Id"] = pid
    target_env = os.environ.get("PRO_PILOT_ENV", "").strip().lower()
    if target_env == "staging":
        h["X-Pro-Pilot-Env"] = "staging"
    elif target_env not in ("", "prod"):
        stop("ENV_REFUSE : PRO_PILOT_ENV doit valoir prod ou staging.")
    try:
        code, _, raw = http(method, broker_base() + path, body, h, timeout=timeout, follow=False)
    except Exception as e:  # délai dépassé, coupure réseau, TLS…
        if method == "GET":
            stop(f"RESEAU : lecture impossible ({type(e).__name__}). Réessayer plus tard.")
        stop(f"RESULTAT_INCONNU ({type(e).__name__}) : l'écriture a peut-être eu lieu. NE PAS RENVOYER. "
             "Relire la liste des fiches du site (get /fulfillments/list/<websiteId>?limit=100) et chercher le titre "
             "avant toute nouvelle tentative.", 3)
    txt = raw.decode("utf-8", "replace").replace(tok, "<jeton>")
    if 300 <= code < 400:
        stop(f"REDIRECTION_REFUSEE (HTTP {code}) : le Broker a répondu par une redirection, appel interrompu.")
    if code == 400 and not pid and ("X-Partner-Id" in txt or "multi-partenaires" in txt):
        print("PARTNER_ID manquant en mode multi-partenaires : exporter PARTNER_ID=<id> puis relancer.")
    return code, txt


def check_out(out, protect):
    d = os.path.dirname(os.path.abspath(out))
    if not os.path.isdir(d):
        stop(f"DOSSIER_ABSENT : {d} n'existe pas (aucun appel effectué).")
    if protect and os.path.exists(out) and os.path.getsize(out) > 0:
        stop(f"SORTIE_EXISTANTE : {out} contient déjà une réponse (aucun appel effectué). "
             "Ne jamais l'écraser : la relire, ou choisir un autre nom de sortie.")


def save(code, txt, out):
    with open(out, "w", encoding="utf-8") as f:
        f.write(txt)
    print("HTTP", code, "->", out)
    if code >= 400:
        print(txt[:600])
    if code == 401:
        print("Jeton expiré : se reconnecter une fois sur https://pro-pilot.propulse-lab.com/.")
    if code == 429:
        print("STOP : budget d'actions dépassé (actor_site_budget_exceeded). Prévenir l'utilisateur et l'équipe technique.")


def summary(txt):
    try:
        r = json.loads(txt)
    except Exception:
        return
    if isinstance(r, list):
        print(f"{len(r)} élément(s)")
        return
    if not isinstance(r, dict):
        return
    f = r.get("fulfillment", r)
    keep = {k: f.get(k) for k in ("_id", "id", "url", "title", "postId", "idUniqLinkVideo", "indexVideo",
                                  "isWordpressSynchronized", "isEmailSynchronized", "deleted") if k in f}
    if "steps" in r:
        keep["steps"] = r["steps"]
    if keep:
        print(json.dumps(keep, ensure_ascii=False))
    st = (r.get("steps") or {}).get("wordpress") or {}
    if st and st.get("status") not in ("done", "skipped"):
        print(f"ATTENTION : étape WordPress « {st.get('status')} » ({st.get('reason', '')}). La fiche existe : "
              "corriger par PATCH, ne pas refaire de POST.")


# ---------- vidéo & sous-titres ----------
def ts(sec):
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def parse_srt(text):
    cues = []
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        for i, l in enumerate(lines):
            m = re.match(r"(?:(\d+):)?(\d+):(\d+)[,.](\d+)\s*-->\s*(?:(\d+):)?(\d+):(\d+)[,.](\d+)", l)
            if m:
                g = [int(x or 0) for x in m.groups()]
                start, end = g[0] * 3600 + g[1] * 60 + g[2], g[4] * 3600 + g[5] * 60 + g[6]
                cues.append((start, end, " ".join(lines[i + 1:])))
                break
    return [c for c in cues if c[2]]


def cmd_video(src, folder):
    raw = open(src, encoding="utf-8-sig").read()
    if not os.path.isdir(folder):
        stop(f"DOSSIER_ABSENT : {folder}")
    pm = re.search(PLAYER_RE, raw, re.S)
    embed = pm.group(0).strip() if pm else None
    m = re.search(r"setSource\(\s*['\"]([^'\"]+)['\"]", embed or raw)
    url = m.group(1) if m else None
    if not url:
        m = re.search(r"https?://[^\s\"'<>]*[?&]name=" + ID_RE + r"[^\s\"'<>]*", raw)
        url = m.group(0) if m else None
    idm = re.search(ID_RE, url or raw)
    if not idm:
        stop("VIDEO_INTROUVABLE : coller le code d'intégration Pro Video ou un lien contenant ?name=AAAA_MM_<uuid>.")
    vid, yyyy, mm = idm.group(0), idm.group(1), idm.group(2)
    base = None
    if url:
        hm = re.match(r"(https://[^/?#\s]+)", url)
        base = hm.group(1) if hm else None
    base = base or os.environ.get("PF_VIDEO_BASE", "").strip().rstrip("/")
    if not base:
        stop(f"VIDEO_HOTE_INCONNU : identifiant {vid} trouvé, mais pas le domaine vidéo (https://videos.<partenaire>). "
             "Le reprendre du champ video.baseUrl d'une fiche récente du site, puis relancer avec PF_VIDEO_BASE=<domaine>.")
    d = f"/videos/{yyyy}/{mm}/{vid}"
    code, ctype, body = public(base + d + "/config.json")
    if code != 200 or "json" not in ctype:
        stop(f"VIDEO_INTROUVABLE : {base} ne connaît pas la vidéo {vid} (config.json HTTP {code or 'injoignable'}). "
             "Demander le code d'intégration copié depuis Pro Video.")
    pid = partner_id()
    if not pid:
        print("AVERTISSEMENT : PARTNER_ID absent (video.partnerId=null) — exporter PARTNER_ID=<id> en mode multi-partenaires.")
    var = "player_" + vid.replace("-", "_")
    player = embed or (
        f'<div id="{var}" class="pro-video-player"></div>\n<script src="{base}/player.js"></script>\n<script>\n'
        f'  var {var} = new Player("{var}");\n  {var}.setSource("{base}?name={vid}&{PLAYER_PARAMS}");\n  {var}.generate();\n</script>')
    video = {"id": vid, "partnerId": int(pid) if pid.isdigit() else None, "player": player, "baseUrl": base,
             "basePath": f"{pid}{d}" if pid else d.lstrip("/"),
             "path": {"config": f"{d}/config.json", "subtitles": f"{d}/H264/{vid}.srt",
                      "thumbnail": f"/thumbnails/{yyyy}/{mm}/{vid}/{vid}.jpeg", "h264": f"{d}/{vid}.mp4",
                      "m3u8": f"{d}/m3u8/{vid}.m3u8"}}
    with open(os.path.join(folder, "video.json"), "w", encoding="utf-8") as f:
        json.dump(video, f, ensure_ascii=False, indent=1)
    print("Vidéo", vid, "sur", base, "| lecteur :", "code collé" if embed else "reconstruit")
    code, ctype, body = public(base + video["path"]["thumbnail"])
    if code == 200 and ctype.startswith("image/"):
        open(os.path.join(folder, "miniature.jpg"), "wb").write(body)
        print("Miniature : miniature.jpg (", len(body), "octets )")
    else:
        print("Miniature absente (HTTP", code, ")")
    code, ctype, body = public(base + video["path"]["subtitles"])
    text = body.decode("utf-8-sig", "replace") if code == 200 else ""
    cues = parse_srt(text) if text and "<html" not in text[:500].lower() else []
    if not cues:
        print(f"SOUS_TITRES_ABSENTS (HTTP {code}) : demander de cliquer sur « Generate Subtitles » dans Pro Video, puis relancer.")
        return
    open(os.path.join(folder, "sous-titres.srt"), "w", encoding="utf-8").write(text)
    paras, cur, start = [], [], cues[0][0]
    for s, e, t in cues:
        if cur and s - start >= 60 and re.search(r"[.!?…]$", cur[-1]):
            paras.append(f"[{ts(start)}] " + " ".join(cur)); cur, start = [], s
        cur.append(t)
    if cur:
        paras.append(f"[{ts(start)}] " + " ".join(cur))
    tr = "\n\n".join(paras)
    open(os.path.join(folder, "transcript.txt"), "w", encoding="utf-8").write(tr + "\n")
    print(f"Sous-titres : {len(cues)} répliques, durée {ts(cues[-1][1])}, {len(tr.split())} mots -> transcript.txt")


# ---------- PDF ----------
def find_browser():
    cands = []
    if sys.platform == "darwin":
        for root in ("/Applications", os.path.expanduser("~/Applications")):
            cands += [f"{root}/Google Chrome.app/Contents/MacOS/Google Chrome",
                      f"{root}/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                      f"{root}/Chromium.app/Contents/MacOS/Chromium",
                      f"{root}/Brave Browser.app/Contents/MacOS/Brave Browser"]
    elif os.name == "nt":
        for root in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", ""), os.environ.get("LOCALAPPDATA", "")):
            if root:
                cands += [os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"),
                          os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe")]
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome"):
        w = shutil.which(n)
        if w:
            cands.append(w)
    return next((c for c in cands if c and os.path.isfile(c)), None)


def cmd_pdf(html, pdf):
    b = find_browser()
    if not b:
        stop("NAVIGATEUR_ABSENT : ouvrir le fichier HTML dans un navigateur, Imprimer > Enregistrer au format PDF "
             "(marges : aucune, graphiques d'arrière-plan cochés).")
    html, pdf = os.path.abspath(html), os.path.abspath(pdf)
    if not os.path.isfile(html):
        stop(f"HTML_ABSENT : {html}")
    work = tempfile.mkdtemp(prefix="pf-chrome-")
    tmp_pdf = os.path.join(work, "sortie.pdf")
    env = {k: v for k, v in os.environ.items() if k not in SECRETS}
    try:
        args = [b, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                f"--user-data-dir={os.path.join(work, 'profil')}", "--no-pdf-header-footer", "--print-to-pdf-no-header",
                "--virtual-time-budget=15000", f"--print-to-pdf={tmp_pdf}", pathlib.Path(html).as_uri()]
        rc = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, env=env).returncode
        if rc != 0 or not os.path.isfile(tmp_pdf) or os.path.getsize(tmp_pdf) < 1000:
            stop(f"PDF_ECHEC (code {rc}) : export impossible, l'ancien PDF éventuel n'a pas été remplacé. "
                 "Repli : ouvrir le HTML dans le navigateur, Imprimer > Enregistrer au format PDF.")
        os.makedirs(os.path.dirname(pdf), exist_ok=True)
        shutil.move(tmp_pdf, pdf)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    data = open(pdf, "rb").read()
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    size = len(data)
    print(f"PDF : {pdf} | {pages} pages | {size / 1048576:.2f} Mo" + (" | TROP LOURD (> 25 Mo)" if size > 26214400 else ""))


# ---------- Broker ----------
def cmd_get(path, out=None):
    if out:
        check_out(out, protect=False)
    code, txt = broker("GET", path)
    if out:
        save(code, txt, out)
        summary(txt)
    else:
        print("HTTP", code)
        print(txt[:4000])


def cmd_fiche(folder, page_file, out):
    """Assemble le corps du POST : page.json (titre, site, catégories, accès, textes) + vidéo, médias et sous-titres."""
    check_out(out, protect=False)
    page = json.load(open(page_file, encoding="utf-8"))
    j = lambda n: json.load(open(os.path.join(folder, n), encoding="utf-8")) if os.path.exists(os.path.join(folder, n)) else None
    fiche = {k: page[k] for k in ("title", "websiteId", "type", "categories", "arMembers", "indexVideo",
                                  "idUniqLinkVideo", "wordpressHtml", "description") if k in page}
    if page.get("type", "video") == "video":
        fiche["video"] = j("video.json")
        srt = os.path.join(folder, "sous-titres.srt")
        if os.path.exists(srt):
            fiche["subtitles"] = open(srt, encoding="utf-8").read()
    for key, name in (("pdf", "upload-pdf.json"), ("snapshot", "upload-miniature.json")):
        up = j(name)
        if up and up.get("id"):
            fiche[key] = {"id": up["id"], "url": up.get("url", "")}
    missing = [k for k in ("title", "websiteId", "type", "categories", "arMembers", "wordpressHtml") if not fiche.get(k)]
    if page.get("type", "video") == "video" and not fiche.get("video"):
        missing.append("video (video.json)")
    if missing:
        stop("FICHE_INCOMPLETE : " + ", ".join(missing))
    if "email" in page:
        print("Bloc email ignoré (v1 : brouillon local uniquement).")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(fiche, f, ensure_ascii=False, indent=1)
    print("Fiche prête :", out, "|", ", ".join(sorted(fiche)), "| pdf :", fiche.get("pdf", {}).get("id"),
          "| miniature :", fiche.get("snapshot", {}).get("id"))


def cmd_send(method, path, body_file, out):
    if method not in ("POST", "PATCH", "DELETE"):
        stop("METHODE_REFUSEE : POST, PATCH ou DELETE.")
    check_out(out, protect=True)
    body = None if body_file == "-" else open(body_file, "rb").read()
    if body is not None:
        try:
            json.loads(body.decode("utf-8"))
        except Exception:
            stop("JSON_INVALIDE : corps refusé avant tout appel.")
    code, txt = broker(method, path, body, timeout=120)
    save(code, txt, out)  # réponse complète sauvegardée AVANT tout affichage (l'_id ne doit jamais être perdu)
    summary(txt)
    if code == 409 and method == "POST":
        print("409 : relire la liste des fiches du site et chercher ce titre. Si la fiche existe déjà (envoi précédent), "
              "la compléter par PATCH ; sinon proposer un autre titre ou indexVideo.")


TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def cmd_upload(wid, path, title, out, name=None):
    # `title` conservé en argument positionnel pour rétrocompatibilité CLI (ignoré par pro-web-back).
    check_out(out, protect=True)
    name = name or os.path.basename(path)
    ctype = TYPES.get(os.path.splitext(name)[1].lower())
    if not ctype or os.path.splitext(name)[1].lower() != os.path.splitext(path)[1].lower():
        stop("TYPE_REFUSE : PDF, JPEG, PNG ou WebP uniquement (même extension pour le fichier et le nom publié).")
    data = open(path, "rb").read()
    if len(data) > 26214400:
        stop("TROP_LOURD : 25 Mo maximum.")
    code, txt = broker("POST", f"/websites/{wid}/media/signed-url",
                       json.dumps({"filename": name, "contentType": ctype}).encode())
    if code != 200:
        save(code, txt, out + ".erreur.json")
        stop("SIGNED_URL_REFUSEE : rien n'a été téléversé.")
    r = json.loads(txt)
    try:
        code, _, _ = http("PUT", r["uploadUrl"], data, {"Content-Type": ctype}, timeout=300, follow=False)
    except Exception as e:
        stop(f"PUT_S3_ECHEC ({type(e).__name__}) : rien n'est encore sur WordPress, relancer le téléversement.")
    if code not in (200, 204):
        stop(f"PUT_S3 HTTP {code} : rien n'est encore sur WordPress (URL valable {r.get('expiresIn')} s), relancer le téléversement.")
    code, txt = broker("POST", f"/websites/{wid}/media/commit",
                       json.dumps({"key": r["key"], "filename": name}).encode(), timeout=35)
    save(code, txt, out)
    summary(txt)


COMMANDS = {"video": (cmd_video, 2, 2), "pdf": (cmd_pdf, 2, 2), "get": (cmd_get, 1, 2), "fiche": (cmd_fiche, 3, 3),
            "send": (lambda m, p, b, o: cmd_send(m.upper(), p, b, o), 4, 4), "upload": (cmd_upload, 4, 5)}

if __name__ == "__main__":
    a = sys.argv[1:]
    spec = COMMANDS.get(a[0]) if a else None
    if not spec or not (spec[1] <= len(a) - 1 <= spec[2]):
        stop(__doc__)
    spec[0](*a[1:])
