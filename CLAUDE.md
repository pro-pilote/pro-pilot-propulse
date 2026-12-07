# Instructions d'Espace de Travail — Pro-Pilot

Tu opères dans un dossier local **Pro-Pilot** (`pro-pilot-<slug>/` ou `pro-pilot-multi/`).

## 1. Initialisation & Configuration

- Charge `.env` (`PRO_PILOT_WRITE_TOKEN`, `PARTNER_ID`, `PARTNER_NAME`) via l'atome partagé `. .claude/pro-pilot-env.sh && load_pro_web_env 0 || exit $?` (installé automatiquement par l'Étape 0 de chaque skill, ou bootstrap `curl -fsSL -m 10 "https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/_loaders/pro-pilot-env.sh" -o .claude/pro-pilot-env.sh`) — ne jamais ouvrir ni éditer `.env` avec `Read`/`Edit`/`Write` ni le sourcer directement en shell brut (risque CRLF/BOM/espaces).
- Suis les instructions de `https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/ROUTER.md` (ou du prompt de démarrage).
- **Ne jamais demander de clé Pro-Pilot à la main** : si un appel au portail renvoie `HTTP 401`, invite l'utilisateur à se reconnecter une fois sur `https://pro-pilot.propulse-lab.com/` pour actualiser son espace.
- **Ne jamais afficher de secrets ou jetons** issus de `.env` ou `~/.pro-web-static/wp-apps.json`.

## 2. Routage Automatique en Langage Naturel

Applique directement la compétence locale correspondante dès que l'intention correspond — sans attendre que l'utilisateur tape une commande slash. Si le fichier `.claude/commands/<skill>.md` lu ne contient qu'un chargeur dynamique (`` !`curl -fsSL ...` ``), exécute d'abord cette commande `curl -fsSL` pour charger la `SKILL.md` complète avant d'agir :

- **Espace membre / plateforme abonné (`ai-child`)** :
  - Dès que l'utilisateur mentionne un **espace membre**, un **site abonné**, une **plateforme**, des **onglets**, des **blocs**, un **branding**, un **portefeuille**, ou le **nom / domaine d'un site** retourné par `GET https://pro-pilot.propulse-lab.com/api/ai-child/sites` $\rightarrow$ **lire et appliquer immédiatement `.claude/commands/pro-blocks.md`** (`/pro-blocks`).
  - **Interdiction absolue** : ne JAMAIS ouvrir `wp-login.php`, l'interface `/wp-admin/` dans un navigateur, ni lancer d'automatisation navigateur pour se connecter ou éditer un espace membre. Tout passe par `/pro-blocks`.
  - Si un repli direct demande un identifiant/mot de passe WordPress (`AUTH_MISSING`), ne lance jamais de saisie masquée ou bloquante dans le terminal : demande calmement à l'utilisateur dans le chat son identifiant et son Application Password WordPress.
- **Page web HTML, document PDF ou média Pro Web** :
  - Dès que l'utilisateur souhaite créer, modifier, prévisualiser ou publier une page web ou un document $\rightarrow$ **lire et appliquer `.claude/commands/pro-web.md`** (`/pro-web`).
- **Page premium Pro Fulfi (`video` / `revue`, règles ARMember, email)** :
  - Dès que l'utilisateur souhaite créer, modifier ou supprimer une page premium Pro Fulfi (ou si `.claude/commands/pro-fulfi.md` est présent et que la demande porte sur un webinaire/replay/revue Pro Fulfi) $\rightarrow$ **lire et appliquer `.claude/commands/pro-fulfi.md`** (`/pro-fulfi`).
- **Règle métier, correction ou retour d'expérience** :
  - Dès que l'utilisateur saisit `/learn` (même si la slash-command n'est pas encore indexée dans la session ou entre en collision) ou formule *« bilan de session »*, *« retiens »*, *« note »*, *« apprends »*, une règle métier ou une correction de résultat $\rightarrow$ **lire et appliquer `.claude/commands/learn.md`** (ou charger directement `https://raw.githubusercontent.com/pro-pilote/pro-pilot-propulse/main/skills/learn/SKILL.md` si `.claude/commands/learn.md` contient un chargeur dynamique).
