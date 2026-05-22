# Private Org Repo Access — Patterns and Pitfalls

## Problem class

Cloning a private GitHub org repo (e.g. `DataXquad-HQ/mtr-avis-feasibility`) from a headless Linux VM.

## Token type decision tree

```
Need to clone a private org repo?
    ↓
Do you have a classic PAT (ghp_...)?
    Yes → Use it. Set repo scope. Done.
    No  → Fine-grained PAT?
              ↓
          Was Resource owner set to the ORG (not your personal account)?
              Yes → Was the specific repo granted access?
                        Yes → Should work
                        No  → Edit PAT, add repo
              No  → Won't work for org repos. Create new PAT with org as owner,
                    or just create a classic PAT instead.
```

## Classic PAT — fastest path

1. Go to: https://github.com/settings/tokens (as the account that is org admin)
2. Generate new token (classic)
3. Check: ✅ `repo` (all repo access)
4. Optional: ✅ `read:org` (needed for `gh auth login --with-token`)

## Using the token (headless)

```bash
TOKEN="ghp_..."

# Auth gh CLI
echo "$TOKEN" | gh auth login --hostname github.com --git-protocol https --with-token

# Set git credentials  
echo "https://USERNAME:$TOKEN@github.com" > ~/.git-credentials
chmod 600 ~/.git-credentials
git config --global credential.helper store

# Persist to .env
echo "GITHUB_TOKEN=$TOKEN" >> ~/.hermes/.env

# Clone
git clone https://USERNAME:$TOKEN@github.com/ORG/REPO.git ~/projects/REPO
# OR
gh repo clone ORG/REPO ~/projects/REPO
```

## Verify token scopes before cloning

```bash
curl -sI -H "Authorization: token $TOKEN" https://api.github.com/user | grep x-oauth-scopes
# Classic PAT with repo scope: x-oauth-scopes: repo, write:packages
# Fine-grained PAT:            x-oauth-scopes: (empty — doesn't mean invalid)
```

## Check repo visibility

```bash
# See all repos accessible to this token in the org
gh repo list ORG --limit 50
# If target repo not listed → token doesn't have access to it
```

## Collaborator invite flow

When the user says "I added you as collaborator":
1. Check `https://github.com/ORG/REPO/settings/access` — may show "Pending invite"
2. The token account must ACCEPT the invite — pending = repo still 404
3. Check `https://github.com/notifications` while logged in as that account
4. Or check via API: `curl -s -H "Authorization: token TOKEN" https://api.github.com/user/repository_invitations`
5. Accept via API: `curl -X PATCH -H "Authorization: token TOKEN" https://api.github.com/user/repository_invitations/INVITE_ID`

## Org membership vs collaborator

- Direct collaborator on one repo: `gh api /repos/ORG/REPO/collaborators/USERNAME`
- Org member (sees all org repos): `gh api /orgs/ORG/members`
- An org admin can add as admin of a single repo without org membership — token still sees the repo
