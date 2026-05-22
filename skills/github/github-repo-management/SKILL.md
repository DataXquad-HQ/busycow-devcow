---
name: github-repo-management
description: "Clone/create/fork repos; manage remotes, releases."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [GitHub, Repositories, Git, Releases, Secrets, Configuration]
    related_skills: [github-auth, github-pr-workflow, github-issues]
---

# GitHub Repository Management

Create, clone, fork, configure, and manage GitHub repositories. Each section shows `gh` first, then the `git` + `curl` fallback.

## Prerequisites

- Authenticated with GitHub (see `github-auth` skill)

## ⚠️ gh CLI vs Classic PAT — Critical Pitfall

The `gh` CLI may store a **fine-grained PAT** (via `gh auth login`) that lacks `repo` scope and **cannot create repositories**, even though `gh api user` succeeds. Symptoms:
- `gh repo create` → `GraphQL: Resource not accessible by personal access token`
- `gh repo create org/repo` → `GraphQL: kevinchan3322 does not have the correct permissions`

**Always verify scopes before creating repos:**
```bash
TOKEN=$(grep github.com ~/.git-credentials | sed 's|https://[^:]*:||; s|@github.com||' | tr -d '\n')
curl -si -H "Authorization: token $TOKEN" https://api.github.com/user | grep x-oauth-scopes
# Must show: repo (or at minimum public_repo for public repos)
```

**If gh CLI fails, use curl with the classic PAT from `~/.git-credentials` directly:**
```bash
TOKEN=$(grep github.com ~/.git-credentials | sed 's|https://[^:]*:||; s|@github.com||' | tr -d '\n')

# Create under personal account
curl -s -X POST \
  -H "Authorization: token $TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/user/repos \
  -d '{"name": "my-repo", "private": true, "description": "...", "auto_init": false}'

# Create under an org
curl -s -X POST \
  -H "Authorization: token $TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/orgs/MY-ORG/repos \
  -d '{"name": "my-repo", "private": true}'
```

**Re-auth gh CLI with the classic PAT:**
```bash
echo "$TOKEN" | gh auth login --hostname github.com --git-protocol https --with-token
# Note: if token lacks read:org scope, gh auth will warn but still work for repo ops
```

**Classic PAT requirement:** Must have `repo` scope (full control of private repositories). Fine-grained PATs scoped to a personal account cannot create repos in orgs even with collaborator access.
- **On this VM:** `gh` CLI uses a stored fine-grained token (limited scopes). For repo creation, use `curl` with the classic PAT from `~/.git-credentials`. See Pitfalls section.

### Setup

```bash
if command -v gh &>/dev/null && gh auth status &>/dev/null; then
  AUTH="gh"
else
  AUTH="git"
  if [ -z "$GITHUB_TOKEN" ]; then
    if [ -f ~/.hermes/.env ] && grep -q "^GITHUB_TOKEN=" ~/.hermes/.env; then
      GITHUB_TOKEN=$(grep "^GITHUB_TOKEN=" ~/.hermes/.env | head -1 | cut -d= -f2 | tr -d '\n\r')
    elif grep -q "github.com" ~/.git-credentials 2>/dev/null; then
      GITHUB_TOKEN=$(grep "github.com" ~/.git-credentials 2>/dev/null | head -1 | sed 's|https://[^:]*:\([^@]*\)@.*|\1|')
    fi
  fi
fi

# Get your GitHub username (needed for several operations)
if [ "$AUTH" = "gh" ]; then
  GH_USER=$(gh api user --jq '.login')
else
  GH_USER=$(curl -s -H "Authorization: token $GITHUB_TOKEN" https://api.github.com/user | python3 -c "import sys,json; print(json.load(sys.stdin)['login'])")
fi
```

If you're inside a repo already:

```bash
REMOTE_URL=$(git remote get-url origin)
OWNER_REPO=$(echo "$REMOTE_URL" | sed -E 's|.*github\.com[:/]||; s|\.git$||')
OWNER=$(echo "$OWNER_REPO" | cut -d/ -f1)
REPO=$(echo "$OWNER_REPO" | cut -d/ -f2)
```

---

## 1. Cloning Repositories

Cloning is pure `git` — works identically either way:

```bash
# Clone via HTTPS (works with credential helper or token-embedded URL)
git clone https://github.com/owner/repo-name.git

# Clone into a specific directory
git clone https://github.com/owner/repo-name.git ./my-local-dir

# Shallow clone (faster for large repos)
git clone --depth 1 https://github.com/owner/repo-name.git

# Clone a specific branch
git clone --branch develop https://github.com/owner/repo-name.git

# Clone via SSH (if SSH is configured)
git clone git@github.com:owner/repo-name.git
```

**With gh (shorthand):**

```bash
gh repo clone owner/repo-name
gh repo clone owner/repo-name -- --depth 1
```

## 2. Creating Repositories

**With gh:**

```bash
# Create a public repo and clone it
gh repo create my-new-project --public --clone

# Private, with description and license
gh repo create my-new-project --private --description "A useful tool" --license MIT --clone

# Under an organization
gh repo create my-org/my-new-project --public --clone

# From existing local directory
cd /path/to/existing/project
gh repo create my-project --source . --public --push
```

**With git + curl:**

```bash
# Create the remote repo via API
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/user/repos \
  -d '{
    "name": "my-new-project",
    "description": "A useful tool",
    "private": false,
    "auto_init": true,
    "license_template": "mit"
  }'

# Clone it
git clone https://github.com/$GH_USER/my-new-project.git
cd my-new-project

# -- OR -- push an existing local directory to the new repo
cd /path/to/existing/project
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/$GH_USER/my-new-project.git
git push -u origin main
```

To create under an organization:

```bash
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/orgs/my-org/repos \
  -d '{"name": "my-new-project", "private": false}'
```

### From a Template

**With gh:**

```bash
gh repo create my-new-app --template owner/template-repo --public --clone
```

**With curl:**

```bash
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/owner/template-repo/generate \
  -d '{"owner": "'"$GH_USER"'", "name": "my-new-app", "private": false}'
```

## 3. Forking Repositories

**With gh:**

```bash
gh repo fork owner/repo-name --clone
```

**With git + curl:**

```bash
# Create the fork via API
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/owner/repo-name/forks

# Wait a moment for GitHub to create it, then clone
sleep 3
git clone https://github.com/$GH_USER/repo-name.git
cd repo-name

# Add the original repo as "upstream" remote
git remote add upstream https://github.com/owner/repo-name.git
```

### Keeping a Fork in Sync

```bash
# Pure git — works everywhere
git fetch upstream
git checkout main
git merge upstream/main
git push origin main
```

**With gh (shortcut):**

```bash
gh repo sync $GH_USER/repo-name
```

## 4. Repository Information

**With gh:**

```bash
gh repo view owner/repo-name
gh repo list --limit 20
gh search repos "machine learning" --language python --sort stars
```

**With curl:**

```bash
# View repo details
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO \
  | python3 -c "
import sys, json
r = json.load(sys.stdin)
print(f\"Name: {r['full_name']}\")
print(f\"Description: {r['description']}\")
print(f\"Stars: {r['stargazers_count']}  Forks: {r['forks_count']}\")
print(f\"Default branch: {r['default_branch']}\")
print(f\"Language: {r['language']}\")"

# List your repos
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  "https://api.github.com/user/repos?per_page=20&sort=updated" \
  | python3 -c "
import sys, json
for r in json.load(sys.stdin):
    vis = 'private' if r['private'] else 'public'
    print(f\"  {r['full_name']:40}  {vis:8}  {r.get('language', ''):10}  ★{r['stargazers_count']}\")"

# Search repos
curl -s \
  "https://api.github.com/search/repositories?q=machine+learning+language:python&sort=stars&per_page=10" \
  | python3 -c "
import sys, json
for r in json.load(sys.stdin)['items']:
    print(f\"  {r['full_name']:40}  ★{r['stargazers_count']:6}  {r['description'][:60] if r['description'] else ''}\")"
```

## 5. Repository Settings

**With gh:**

```bash
gh repo edit --description "Updated description" --visibility public
gh repo edit --enable-wiki=false --enable-issues=true
gh repo edit --default-branch main
gh repo edit --add-topic "machine-learning,python"
gh repo edit --enable-auto-merge
```

**With curl:**

```bash
curl -s -X PATCH \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO \
  -d '{
    "description": "Updated description",
    "has_wiki": false,
    "has_issues": true,
    "allow_auto_merge": true
  }'

# Update topics
curl -s -X PUT \
  -H "Authorization: token $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github.mercy-preview+json" \
  https://api.github.com/repos/$OWNER/$REPO/topics \
  -d '{"names": ["machine-learning", "python", "automation"]}'
```

## 6. Branch Protection

```bash
# View current protection
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/branches/main/protection

# Set up branch protection
curl -s -X PUT \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/branches/main/protection \
  -d '{
    "required_status_checks": {
      "strict": true,
      "contexts": ["ci/test", "ci/lint"]
    },
    "enforce_admins": false,
    "required_pull_request_reviews": {
      "required_approving_review_count": 1
    },
    "restrictions": null
  }'
```

## 7. Secrets Management (GitHub Actions)

**With gh:**

```bash
gh secret set API_KEY --body "your-secret-value"
gh secret set SSH_KEY < ~/.ssh/id_rsa
gh secret list
gh secret delete API_KEY
```

**With curl:**

Secrets require encryption with the repo's public key — more involved via API:

```bash
# Get the repo's public key for encrypting secrets
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/secrets/public-key

# Encrypt and set (requires Python with PyNaCl)
python3 -c "
from base64 import b64encode
from nacl import encoding, public
import json, sys

# Get the public key
key_id = '<key_id_from_above>'
public_key = '<base64_key_from_above>'

# Encrypt
sealed = public.SealedBox(
    public.PublicKey(public_key.encode('utf-8'), encoding.Base64Encoder)
).encrypt('your-secret-value'.encode('utf-8'))
print(json.dumps({
    'encrypted_value': b64encode(sealed).decode('utf-8'),
    'key_id': key_id
}))"

# Then PUT the encrypted secret
curl -s -X PUT \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/secrets/API_KEY \
  -d '<output from python script above>'

# List secrets (names only, values hidden)
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/secrets \
  | python3 -c "
import sys, json
for s in json.load(sys.stdin)['secrets']:
    print(f\"  {s['name']:30}  updated: {s['updated_at']}\")"
```

Note: For secrets, `gh secret set` is dramatically simpler. If setting secrets is needed and `gh` isn't available, recommend installing it for just that operation.

## 8. Releases

**With gh:**

```bash
gh release create v1.0.0 --title "v1.0.0" --generate-notes
gh release create v2.0.0-rc1 --draft --prerelease --generate-notes
gh release create v1.0.0 ./dist/binary --title "v1.0.0" --notes "Release notes"
gh release list
gh release download v1.0.0 --dir ./downloads
```

**With curl:**

```bash
# Create a release
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/releases \
  -d '{
    "tag_name": "v1.0.0",
    "name": "v1.0.0",
    "body": "## Changelog\n- Feature A\n- Bug fix B",
    "draft": false,
    "prerelease": false,
    "generate_release_notes": true
  }'

# List releases
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/releases \
  | python3 -c "
import sys, json
for r in json.load(sys.stdin):
    tag = r.get('tag_name', 'no tag')
    print(f\"  {tag:15}  {r['name']:30}  {'draft' if r['draft'] else 'published'}\")"

# Upload a release asset (binary file)
RELEASE_ID=<id_from_create_response>
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  -H "Content-Type: application/octet-stream" \
  "https://uploads.github.com/repos/$OWNER/$REPO/releases/$RELEASE_ID/assets?name=binary-amd64" \
  --data-binary @./dist/binary-amd64
```

## 9. GitHub Actions Workflows

**With gh:**

```bash
gh workflow list
gh run list --limit 10
gh run view <RUN_ID>
gh run view <RUN_ID> --log-failed
gh run rerun <RUN_ID>
gh run rerun <RUN_ID> --failed
gh workflow run ci.yml --ref main
gh workflow run deploy.yml -f environment=staging
```

**With curl:**

```bash
# List workflows
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/workflows \
  | python3 -c "
import sys, json
for w in json.load(sys.stdin)['workflows']:
    print(f\"  {w['id']:10}  {w['name']:30}  {w['state']}\")"

# List recent runs
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  "https://api.github.com/repos/$OWNER/$REPO/actions/runs?per_page=10" \
  | python3 -c "
import sys, json
for r in json.load(sys.stdin)['workflow_runs']:
    print(f\"  Run {r['id']}  {r['name']:30}  {r['conclusion'] or r['status']}\")"

# Download failed run logs
RUN_ID=<run_id>
curl -s -L \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/runs/$RUN_ID/logs \
  -o /tmp/ci-logs.zip
cd /tmp && unzip -o ci-logs.zip -d ci-logs

# Re-run a failed workflow
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/runs/$RUN_ID/rerun

# Re-run only failed jobs
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/runs/$RUN_ID/rerun-failed-jobs

# Trigger a workflow manually (workflow_dispatch)
WORKFLOW_ID=<workflow_id_or_filename>
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/repos/$OWNER/$REPO/actions/workflows/$WORKFLOW_ID/dispatches \
  -d '{"ref": "main", "inputs": {"environment": "staging"}}'
```

## 10. Gists

**With gh:**

```bash
gh gist create script.py --public --desc "Useful script"
gh gist list
```

**With curl:**

```bash
# Create a gist
curl -s -X POST \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/gists \
  -d '{
    "description": "Useful script",
    "public": true,
    "files": {
      "script.py": {"content": "print(\"hello\")"}
    }
  }'

# List your gists
curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  https://api.github.com/gists \
  | python3 -c "
import sys, json
for g in json.load(sys.stdin):
    files = ', '.join(g['files'].keys())
    print(f\"  {g['id']}  {g['description'] or '(no desc)':40}  {files}\")"
```

## Pitfalls

### `gh` CLI token vs classic PAT — repo creation fails silently
`gh auth status` shows "Logged in" even when the stored token is a **fine-grained PAT** lacking the `repo` scope. Symptoms:
- `gh repo create` returns `GraphQL: Resource not accessible by personal access token (createRepository)`
- `gh repo create org/name` returns `GraphQL: kevinchan3322 does not have the correct permissions`

**Diagnosis:** Check actual scopes:
```bash
curl -si -H "Authorization: token $(cat ~/.config/gh/hosts.yml | grep oauth_token | awk '{print $2}')" \
  https://api.github.com/user | grep -i "x-oauth-scopes"
```
- Empty `x-oauth-scopes` = fine-grained token with no create rights
- `x-oauth-scopes: repo, write:packages` = classic PAT ✅

**Fix:** If a classic PAT exists in `~/.git-credentials`, use it directly via `curl`:
```bash
CLASSIC_TOKEN=$(grep github.com ~/.git-credentials | sed 's|https://[^:]*:||; s|@github.com||' | tr -d '\n')

# Create repo under personal account
curl -s -X POST \
  -H "Authorization: token $CLASSIC_TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/user/repos \
  -d '{"name": "my-repo", "private": true, "auto_init": false}'

# Create repo under org
curl -s -X POST \
  -H "Authorization: token $CLASSIC_TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/orgs/MY-ORG/repos \
  -d '{"name": "my-repo", "private": true}'
```

Also use this token for git clone when gh CLI fails:
```bash
git clone https://USERNAME:${CLASSIC_TOKEN}@github.com/owner/repo.git
```

**Note:** `gh auth login --with-token` will refuse a fine-grained token that lacks `read:org` scope — don't try to re-auth `gh` with it. Use curl directly and leave `gh` for read operations (it works fine for those).

### Org repo creation requires org owner to grant member permissions
Even with a classic PAT with `repo` scope, `POST /orgs/ORG/repos` returns 403/GraphQL permission error if the org's Member Privileges don't allow private repo creation by members. Options:
1. Org owner grants permission in **Settings → Member privileges → Repository creation → Private**
2. Or create under personal account (`/user/repos`) and transfer later

---

## Pitfalls

1. **`gh` CLI token ≠ classic PAT in `.git-credentials`** — `gh auth login` stores its own OAuth token in `~/.config/gh/hosts.yml`. This is often a fine-grained PAT with restricted scopes (e.g. `read:org` only), while the actual classic PAT with `repo` scope lives in `~/.git-credentials`. These are different tokens. When `gh repo create` returns `Resource not accessible by personal access token`, the fix is to use `curl` with the classic PAT from `.git-credentials` directly — do NOT try to re-authenticate `gh` with the classic PAT (it rejects tokens missing `read:org` scope). Pattern:
   ```bash
   CLASSIC_TOKEN=$(grep github.com ~/.git-credentials | sed 's|https://USER:||; s|@github.com||' | tr -d '\n')
   curl -s -X POST -H "Authorization: token $CLASSIC_TOKEN" \
     https://api.github.com/user/repos \
     -d '{"name": "repo-name", "private": true}'
   ```
   Verify token scopes first: `curl -si -H "Authorization: token $TOKEN" https://api.github.com/user | grep x-oauth-scopes`

2. **Fine-grained PATs cannot create repos in orgs even as collaborator** — a fine-grained PAT scoped to a personal account cannot create org repos even if the account is a collaborator. The `gh` CLI GraphQL error is `does not have the correct permissions to execute CreateRepository`. Use a classic PAT with `repo` scope instead.

3. **Org repo creation may require org-level permission grant** — if a classic PAT with `repo` scope still can't create repos in an org, the org owner needs to grant "Repository creation" permission to members under org Settings → Member privileges. Fastest workaround: create under personal account (`/user/repos`) or have the org owner create it manually and grant collaborator access.

4. **Always use `curl` for repo ops on this setup** — on the DataXquad/BusyCow environment, `gh` CLI stores a restricted token. For all repo creation/management, use curl with `CLASSIC_TOKEN` from `~/.git-credentials`. Clone URLs should embed the token: `https://USER:TOKEN@github.com/ORG/REPO.git`.

## Token Scope Pitfalls

> See `references/pat-scope-pitfalls.md` for full detail with copy-paste patterns.

**`workflow` scope required for CI files** — pushing `.github/workflows/` requires the `workflow` scope separately from `repo`. Missing it causes: `refusing to allow a Personal Access Token to create or update workflow`. Fix: add `workflow` scope to PAT, or push CI files after adding the scope.

- **`gh` CLI token ≠ `~/.git-credentials` token** — they can have different scopes. If `gh repo create` fails with `Resource not accessible`, use curl with the classic PAT from `~/.git-credentials` directly.
- **Fine-grained PATs cannot create org repos** — even as a collaborator. Use a classic PAT with `repo` scope.
- **`workflow` scope required to push `.github/workflows/`** — without it: `refusing to allow a PAT to create or update workflow`. Workaround: `git rm --cached .github/workflows/ci.yml`, push rest, add scope, push CI separately.
- **`gh repo create` requires `read:org`** — the REST API (`curl POST /user/repos`) only needs `repo` scope and is more reliable on constrained tokens.
- **Headless gh login**: `echo "$TOKEN" | gh auth login --hostname github.com --git-protocol https --with-token`

## Pitfalls

1. **Fine-grained PAT cannot create repos** — GitHub fine-grained PATs scoped to a personal account cannot create repositories even if the account owns them. `gh repo create` and `POST /user/repos` both return `Resource not accessible by personal access token`. Always use a **classic PAT** with `repo` scope for repo creation. Verify scopes: `curl -si -H "Authorization: token TOKEN" https://api.github.com/user | grep x-oauth-scopes` — empty = no repo access.

2. **Classic PAT needs `workflow` scope to push `.github/workflows/`** — pushing CI workflow files requires the `workflow` scope in addition to `repo`. Without it, `git push` is rejected with `refusing to allow a Personal Access Token to create or update workflow`. Add `workflow` scope to the PAT on GitHub.com, then push the workflow file separately.

3. **`gh auth login` validation rejects tokens missing `read:org`** — this is a warning only — the token still works for `curl`-based repo operations. Use `curl` directly when `gh` refuses the token: `curl -H "Authorization: token TOKEN" https://api.github.com/user/repos -d '{...}'`.

4. **`gh CLI` may cache a stale fine-grained token** — even after re-auth, `gh` may use the old token from `~/.config/gh/hosts.yml`. For classic PAT operations, bypass `gh` and use `curl` with the token from `~/.git-credentials`. Extract: `grep github.com ~/.git-credentials | sed 's|https://user:||; s|@github.com||'`.

5. **Org repo creation requires member privileges** — a collaborator account cannot create org repos unless the org grants "Private repository creation" to members. Workaround: create under personal account or have org owner create it.

---

## Pitfalls

1. **Fine-grained PAT cannot create repos in an org** — fine-grained PATs scoped to a personal account cannot create repositories in an org even with collaborator access. Use a **classic PAT** with `repo` scope for org repo creation. Verify scopes: `curl -si -H "Authorization: token TOKEN" https://api.github.com/user | grep x-oauth-scopes`.

2. **`gh auth login` uses whatever token was last configured** — if `gh auth login` was run with a fine-grained PAT, `gh repo create` will fail even if a better classic PAT exists in `~/.git-credentials`. To switch: `echo "<classic_token>" | gh auth login --hostname github.com --git-protocol https --with-token`. Check active token: `gh auth status`.

3. **Pushing `.github/workflows/*.yml` requires `workflow` PAT scope** — the `repo` scope alone is insufficient. If the PAT lacks `workflow`, `git push` fails with `refusing to allow a Personal Access Token to create or update workflow`. Fix: regenerate token with `repo` + `workflow` scopes. Workaround: stage CI files separately and push after adding the scope.

4. **Classic PAT in `~/.git-credentials` vs `gh` CLI token** — on this VM, the classic PAT (`ghp_YOUR_TOKEN...` with `repo` + `write:packages` scope) lives in `~/.git-credentials`. The `gh` CLI uses a separate (potentially fine-grained) token from `~/.config/gh/hosts.yml`. When `gh repo create` fails, use `curl` with the classic PAT from `~/.git-credentials` directly.

5. **`gh api` returns 404 for org repos the collaborator can't see** — `GraphQL: Could not resolve to a Repository` means the token account lacks access, not that the repo doesn't exist. Check collaborator invite acceptance.


| Action | gh | git + curl |
|--------|-----|-----------|\n| Clone | `gh repo clone o/r` | `git clone https://github.com/o/r.git` |
| Create repo | `gh repo create name --public` | `curl POST /user/repos` |
| Fork | `gh repo fork o/r --clone` | `curl POST /repos/o/r/forks` + `git clone` |
| Repo info | `gh repo view o/r` | `curl GET /repos/o/r` |
| Edit settings | `gh repo edit --...` | `curl PATCH /repos/o/r` |
| Create release | `gh release create v1.0` | `curl POST /repos/o/r/releases` |
| List workflows | `gh workflow list` | `curl GET /repos/o/r/actions/workflows` |
| Rerun CI | `gh run rerun ID` | `curl POST /repos/o/r/actions/runs/ID/rerun` |
| Set secret | `gh secret set KEY` | `curl PUT /repos/o/r/actions/secrets/KEY` (+ encryption) |

## Pitfalls

1. **`gh` CLI token ≠ `~/.git-credentials` token** — the `gh` CLI stores its own OAuth token in `~/.config/gh/hosts.yml`. This token may have different scopes than the classic PAT stored in `~/.git-credentials`. When `gh repo create` fails with "Resource not accessible by personal access token", the CLI token is likely a fine-grained PAT missing `repo` scope. **Fix: use `curl` with the token from `~/.git-credentials` directly** — extract it with `grep github.com ~/.git-credentials | sed 's|https://user:||; s|@github.com||'`. Verify scopes: `curl -si -H "Authorization: token $TOKEN" https://api.github.com/user | grep x-oauth-scopes`.

2. **Fine-grained PATs cannot create org repos** — fine-grained PATs scoped to a personal account cannot access org repos even with collaborator access. For org repo creation, use a **classic PAT** with `repo` scope from the org member account.

3. **`gh auth login --web` fails headless** — use `echo "<TOKEN>" | gh auth login --hostname github.com --git-protocol https --with-token`.

4. **`workflow` scope needed to push `.github/workflows/`** — pushing GitHub Actions workflow files requires the PAT to have the `workflow` scope in addition to `repo`. If missing, git push fails with "refusing to allow a Personal Access Token to create or update workflow". Fix: add `workflow` scope to the token.

5. **`gh auth login` may warn "missing required scope read:org"** — this is a warning, not a fatal error. Verify actual scopes via `curl -si -H "Authorization: token $TOKEN" https://api.github.com/user | grep x-oauth-scopes` rather than trusting `gh auth status`.

6. **Org repo creation requires org-level permissions** — collaborator accounts with only `Write` access cannot create new repos in an org. Options: (A) grant the account `Owner` or `Admin` role, (B) create the repo from the org owner account, (C) create under personal account then transfer.
