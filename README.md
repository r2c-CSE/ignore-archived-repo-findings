# Ignore Findings for Archived GitHub Repositories

Finds all archived repositories in a GitHub organization and ignores their open findings in Semgrep, using the triage reason "Acceptable risk" and the note "GitHub repo has been archived".

> **Disclaimer:** This is a sample application that demonstrates how to use the Semgrep APIs. It is not officially supported by Semgrep. Use at your own risk.

## Background

When a repository is archived in GitHub, Semgrep also marks the project as archived. However, existing findings from that project are not automatically cleaned up. This script resolves that by bulk-ignoring all open, reviewing, and fixing findings for every archived repo in your GitHub org.

Findings that have already been ignored are skipped — the script is safe to run repeatedly.

## Prerequisites

- Python 3.x
- `requests` and `python-dotenv` libraries:
  ```bash
  pip install requests python-dotenv
  ```
- A Semgrep API token with org-admin access
- A GitHub token with access to list org repositories (see [GitHub Token](#github-token))

## Configuration

Create a `.env` file in the same folder as the script with the following values:

```ini
# GitHub personal access token
GITHUB_API_TOKEN=your_github_token

# GitHub organization name
GITHUB_ORG=your_org_name

# GitHub API base URL
# GitHub.com:
GITHUB_API_URL=https://api.github.com
# GitHub Enterprise Server (on-prem):
# GITHUB_API_URL=https://your-ghes-hostname/api/v3

# Semgrep API token (from Semgrep Settings → Tokens)
SEMGREP_API_TOKEN=your_semgrep_api_token
```

## GitHub Token

The script calls `GET /orgs/{org}/repos` to list repositories and read their `archived` status. It makes no write calls to GitHub.

### Option A — Classic Personal Access Token

1. Go to **GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)**
2. Click **Generate new token (classic)**
3. Select the minimum required scope:

| Repo visibility | Required scope |
|---|---|
| Public repos only | `public_repo` |
| Public and private repos | `repo` |

4. Generate and copy the token

### Option B — Fine-grained Personal Access Token

1. Go to **GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens**
2. Click **Generate new token**
3. Set **Resource owner** to your organization
4. Set **Repository access** to **All repositories**
5. Under **Permissions → Repository permissions**, set **Metadata** to **Read-only**
6. Generate and copy the token

> Note: Fine-grained tokens scoped to an org may require approval from an org owner before they become active.

### GitHub Enterprise Server

The script works with GitHub Enterprise Server without any code changes. Set `GITHUB_API_URL` in your `.env` to point at your instance:

```ini
GITHUB_API_URL=https://your-ghes-hostname/api/v3
```

Token scopes and permissions are identical to GitHub.com.

## Usage

```bash
cd utilities/ignore_archived_repo_findings
pip install requests python-dotenv

# Process all archived repos
python3 ignore_archived_repo_findings_GH.py

# Only process repos archived on or after a specific date
python3 ignore_archived_repo_findings_GH.py --since 2025-01-01
```

### Options

| Flag | Description |
|---|---|
| `--since YYYY-MM-DD` | Only process repositories archived on or after this date |

The `--since` flag is recommended for scheduled runs. For example, if you run the script weekly, pass the date from one week ago so only newly archived repos are processed rather than scanning the full archive history on every run.

## Example output

**First run (all archived repos):**
```
Deployment: my-org (id=12345)
Found 3 archived repositories out of 47 total.

Processing my-org/old-service...
  Ignored 12 of 12 findings.

Processing my-org/deprecated-api...
  Ignored 4 of 4 findings.

Processing my-org/legacy-frontend...
  No open findings found, nothing to ignore.
```

**Scheduled run with `--since` filter:**
```
Deployment: my-org (id=12345)
Found 1 repositories archived since 2025-03-17 (out of 3 total archived, 47 total repos).

Processing my-org/newly-archived-service...
  Ignored 7 of 7 findings.
```

**Re-run against already-processed repos:**
```
Deployment: my-org (id=12345)
Found 3 archived repositories out of 47 total.

Processing my-org/old-service...
  No open findings found, nothing to ignore.

Processing my-org/deprecated-api...
  No open findings found, nothing to ignore.

Processing my-org/legacy-frontend...
  No open findings found, nothing to ignore.
```

## Notes

- Findings are ignored across all product types (SAST, SCA, Secrets)
- Only findings in **Open**, **Reviewing**, and **Fixing** states are processed — already-ignored findings are skipped
- Triage reason is set to **Acceptable risk** with the note **"GitHub repo has been archived"**
- Uses the Semgrep v2 bulk triage API (`PATCH /api/agent/deployments/{id}/findings/v2`)
- The `--since` date filter uses `archived_at` when available. If `archived_at` is not returned by the GitHub API (common on older GitHub Enterprise Server versions), it falls back to `updated_at`, which GitHub updates when a repo is archived. Omit `--since` to process all archived repos regardless of timestamp
