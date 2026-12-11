# PRO_PILOT_ENV_SH_VERSION=1.0.3
# Chargeur canonique .env & résolution Broker Pro-Pilot (POSIX sh / bash / zsh)
load_pro_web_env() {
  _pp_req_key="${1:-1}"
  _pp_os="$(uname -s 2>/dev/null || echo unknown)"
  _pp_has_clt=0
  _pp_clt_path=""
  if [ "$_pp_os" = "Darwin" ]; then
    _pp_clt_path="$(xcode-select -p 2>/dev/null || true)"
    if [ -n "$_pp_clt_path" ] && [ -x "$_pp_clt_path/usr/bin/python3" ]; then
      _pp_has_clt=1
    fi
  fi
  _pp_py=""
  for _pp_cand in \
    "$(command -v python3 2>/dev/null || true)" \
    "$(command -v python 2>/dev/null || true)" \
    "$(command -v py 2>/dev/null || true)" \
    "/opt/homebrew/bin/python3" \
    "/usr/local/bin/python3" \
    "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"
  do
    [ -n "$_pp_cand" ] || continue
    if [ "$_pp_os" = "Darwin" ] && [ "$_pp_has_clt" = "0" ]; then
      case "$_pp_cand" in /usr/bin/python*) continue ;; esac
    fi
    if [ -x "$_pp_cand" ] && "$_pp_cand" -c 'import sys; sys.exit(0)' >/dev/null 2>&1; then
      _pp_py="$_pp_cand"
      break
    fi
  done
  if [ -z "$_pp_py" ]; then
    echo "PYTHON_MISSING: Python requis pour charger .env." >&2
    unset _pp_req_key _pp_py _pp_os _pp_has_clt _pp_clt_path _pp_cand
    return 2
  fi
  _pp_exports="$(CALLER_PARTNER_ID="${PARTNER_ID:-}" REQUIRE_PRO_WEB_KEY="$_pp_req_key" "$_pp_py" - <<'PY'
import os, shlex, sys

BROKER_URL = "https://pro-pilot.propulse-lab.com/api/pro-web"
req_key = os.environ.get("REQUIRE_PRO_WEB_KEY", "1") == "1"
env_file = "." + "env"
if not os.path.exists(env_file):
    print("ENV_MISSING: fichier .env introuvable dans le dossier courant.", file=sys.stderr)
    sys.exit(2)

cfg = {}
unq = lambda v: v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"') else v
with open(env_file, "r", encoding="utf-8-sig") as f:
    for raw in f.read().splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("export "):
            s = s[7:].strip()
        if "=" in s:
            k, v = s.split("=", 1)
            cfg[k.strip()] = unq(v.strip())

write_tok = (cfg.get("PRO_PILOT_WRITE_TOKEN") or os.environ.get("PRO_PILOT_WRITE_TOKEN") or "").strip()
if not write_tok:
    print("PRO_PILOT_WRITE_TOKEN_MISSING: reconnectez-vous sur https://pro-pilot.propulse-lab.com/.", file=sys.stderr)
    sys.exit(2)

caller_pid = os.environ.get("CALLER_PARTNER_ID", "").strip()
pid = caller_pid or (cfg.get("PARTNER_ID") or "").strip()

raw_url = (cfg.get("PRO_WEB_PUBLIC_API_URL") or os.environ.get("PRO_WEB_PUBLIC_API_URL") or "").strip().rstrip("/")
if not raw_url or "api-pro-web.propulse-lab.com" in raw_url:
    api_base = BROKER_URL
else:
    api_base = raw_url

raw_key = (cfg.get("PRO_WEB_API_KEY") or os.environ.get("PRO_WEB_API_KEY") or "").strip()
is_broker = (api_base == BROKER_URL or api_base.startswith(BROKER_URL + "/"))
if is_broker:
    eff_key = write_tok
elif raw_key:
    eff_key = raw_key
elif pid:
    eff_key = os.environ.get(f"PRO_WEB_API_KEY_{pid}", "").strip()
else:
    eff_key = ""

if req_key and not eff_key:
    print("NO_PRO_WEB_KEY: organisation sans clé Pro Web dédiée (lecture /api/repo et aperçu local .tmp/ actifs uniquement).", file=sys.stderr)
    sys.exit(3)

out = {
    "PRO_PILOT_WRITE_TOKEN": write_tok,
    "PRO_WEB_API_BASE": api_base,
    "EFFECTIVE_PRO_WEB_KEY": eff_key,
}
if pid:
    out["PARTNER_ID"] = pid
for opt_k in ("PARTNER_SLUG", "PARTNER_NAME"):
    opt_v = (os.environ.get(opt_k) or cfg.get(opt_k) or "").strip()
    if opt_v:
        out[opt_k] = opt_v
for k, v in out.items():
    print(f"export {k}={shlex.quote(v)}")
PY
)"
  _pp_rc=$?
  if [ "$_pp_rc" -ne 0 ]; then
    eval "unset _pp_req_key _pp_exports _pp_py _pp_rc _pp_os _pp_has_clt _pp_clt_path _pp_cand; return $_pp_rc"
  fi
  eval "$_pp_exports"
  unset _pp_req_key _pp_exports _pp_py _pp_rc _pp_os _pp_has_clt _pp_clt_path _pp_cand
}
