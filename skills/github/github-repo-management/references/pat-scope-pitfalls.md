# GitHub PAT Scope Pitfalls

Discovered during GX-GeoShare project setup (kevinchan3322 / DataXquad-HQ).

## The Core Problem: gh CLI token ≠ git-credentials token

`gh auth login` stores its token in `~/.config/gh/hosts.yml` (shown as `oauth_token`).
`~/.git-credentials` holds a separate token used by git HTTP operations.
These are often DIFFERENT tokens with different scopes. Always check both.

```bash
# Check gh CLI token scopes
GH_TOKEN=$(cat ~/.config/gh/hosts.yml | grep oauth_token | awk '{print $2}')
curl -si -H "Authorization: token $GH_TOKEN" https://api.github.com/user | grep -i x-oauth-scopes

# Check git-credentials token scopes
GC_TOKEN=$(grep github.com ~/.git-credentials | sed 's|https://[^:]*:||; s|@github.com||' | tr -d '\n')
curl -si -H "Authorization: token $GC_TOKEN" https://api.github.com/user | grep -i x-oauth-scopes
```

## Required Scopes by Operation

| Operation | Required Scope | Failure if missing |
|-----------|---------------|-------------------|
| Create personal repo | `repo` | `Resource not accessible by personal access token` |
| Create org repo | `repo` + org membership | `GraphQL: does not have correct permissions` |
| Push `.github/workflows/` files | `workflow` | `refusing to allow a PAT to create or update workflow without workflow scope` |
| `gh repo create` | `repo` + `read:org` | `missing required scope 'read:org'` |
| Read org repos | `read:org` | Returns empty list |

## Patterns

### Use curl (not gh CLI) for reliable repo creation
```bash
TOKEN=$(grep github.com ~/.git-credentials | sed 's|https://[^:]*:||; s|@github.com||' | tr -d '\n')
curl -s -X POST \
  -H "Authorization: token $TOKEN" \
  -H "Accept: application/vnd.github.v3+json" \
  https://api.github.com/user/repos \
  -d '{"name": "my-repo", "description": "...", "private": true, "auto_init": false}'
```

### Push CI workflow files when workflow scope is missing
```bash
# 1. Commit all non-workflow files first
git add . && git reset HEAD .github/
git commit -m "feat: everything except CI"
git push

# 2. Add workflow scope to PAT in GitHub settings
# 3. Then push workflows
git add .github/workflows/
git commit -m "ci: add GitHub Actions workflow"
git push
```

### Org collaborator vs owner
- Collaborators (e.g. kevinchan3322 in DataXquad-HQ) cannot create org repos via API
- Create under personal account and transfer later, OR ask org owner to grant member repo-creation rights
- `gh repo create org/repo` fails even with repo scope if account isn't org member with create rights

### Headless gh login
```bash
echo "$TOKEN" | gh auth login --hostname github.com --git-protocol https --with-token
# Also set git credentials for non-gh operations:
echo "https://username:$TOKEN@github.com" > ~/.git-credentials
git config --global credential.helper store
```

## Fine-grained PAT vs Classic PAT

| Feature | Fine-grained | Classic |
|---------|-------------|---------|
| Org repo create | ❌ Cannot (even as collaborator) | ✅ With `repo` scope |
| Workflow file push | ✅ If `workflow` permission granted | ✅ With `workflow` scope |
| `gh repo create` | ❌ `missing read:org` | ✅ Works |
| Recommended for this project | ❌ | ✅ |

**Rule for DataXquad/GX-GeoShare:** Always use the classic PAT in `~/.git-credentials`.
Use curl directly for any operation that `gh` fails with scope errors.
