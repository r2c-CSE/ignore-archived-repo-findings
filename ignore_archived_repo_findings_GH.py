import argparse
import requests
from datetime import datetime, timezone
from dotenv import dotenv_values

# Before running this script you will need to add a .env file to the same folder. The .env file should contain the following values:
# GitHub personal access token with permission to read the metadata for all the repos.
# GITHUB_API_TOKEN = 'your_github_token'
# GitHub organization
# GITHUB_ORG = 'your_org'
# GitHub API base URL. No need to alter this value.
# GITHUB_API_URL = 'https://api.github.com'
# Semgrep API token. Acquired from the Semgrep 'Settings -> Tokens' page.
# SEMGREP_API_TOKEN = 'your_semgrep_api_token'


def get_deployment_info(api_token):
    """Returns (deployment_id, deployment_slug) for the token's deployment."""
    response = requests.get(
        'https://semgrep.dev/api/v1/deployments',
        headers={'Authorization': f'Bearer {api_token}', 'Accept': 'application/json'}
    )
    response.raise_for_status()
    deployments = response.json().get('deployments', [])
    if not deployments:
        raise Exception('No Semgrep deployments found for this token.')
    d = deployments[0]
    return str(d['id']), d['slug']


def get_archived_repositories(github_org, api_token, base_url, since_dt=None):
    """Fetch all repositories from the GitHub org and return only the archived ones.

    If since_dt is provided, only repos archived on or after that date are returned.
    Uses archived_at when available; falls back to updated_at (which GitHub sets when
    a repo is archived) for instances that do not return archived_at.
    """
    headers = {
        'Authorization': f'token {api_token}',
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
    }

    repos = []
    page = 1

    while True:
        response = requests.get(
            f'{base_url}/orgs/{github_org}/repos',
            headers=headers,
            params={'page': page, 'per_page': 100}
        )
        if response.status_code != 200:
            raise Exception(f'Error fetching repositories: {response.status_code}')

        data = response.json()
        if not data:
            break

        repos.extend(data)
        page += 1

    all_archived = [r for r in repos if r.get('archived') is True]

    if since_dt is None:
        print(f'Found {len(all_archived)} archived repositories out of {len(repos)} total.')
        return all_archived

    filtered = []
    for repo in all_archived:
        timestamp = repo.get('archived_at') or repo.get('updated_at')
        if timestamp is None:
            print(f'  Skipping {repo["name"]}: no timestamp available to filter by.')
            continue
        if repo.get('archived_at') is None:
            print(f'  Note: {repo["name"]} has no archived_at; using updated_at as fallback.')
        repo_dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        if repo_dt >= since_dt:
            filtered.append(repo)

    print(
        f'Found {len(filtered)} repositories archived since {since_dt.date()} '
        f'(out of {len(all_archived)} total archived, {len(repos)} total repos).'
    )
    return filtered


def ignore_open_findings(deployment_id, repo_full_name, api_token):
    """Ignore all open findings for a Semgrep project using the bulk triage endpoint.

    Targets only actionable tabs (open, reviewing, fixing) so already-ignored
    findings are never re-processed. The API returns 400 when a tab has no matching
    findings, which is treated as zero results.
    """
    actionable_tabs = [
        'ISSUE_TAB_OPEN',
        'ISSUE_TAB_REVIEWING',
        'ISSUE_TAB_FIXING',
    ]
    headers = {
        'Authorization': f'Bearer {api_token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }
    total_found = 0
    total_updated = 0

    for tab in actionable_tabs:
        payload = {
            'deploymentId': deployment_id,
            'filter': {
                'repositoryNames': [repo_full_name],
                'tab': tab,
            },
            'params': {
                'triageState': 'FINDING_TRIAGE_STATE_IGNORED',
                'triageReason': 'FINDING_TRIAGE_REASON_ACCEPTABLE_RISK',
                'note': 'GitHub repo has been archived',
            }
        }
        response = requests.patch(
            f'https://semgrep.dev/api/agent/deployments/{deployment_id}/findings/v2',
            json=payload,
            headers=headers,
        )
        if response.status_code == 200:
            data = response.json()
            total_found += data.get('issue_count', 0)
            total_updated += data.get('updated_count', 0)
        elif response.status_code == 400:
            pass  # no findings in this tab
        else:
            print(f'  Warning: unexpected response for tab {tab}: {response.status_code} {response.text}')

    if total_found == 0:
        print('  No open findings found, nothing to ignore.')
    else:
        print(f'  Ignored {total_updated} of {total_found} findings.')


def main():
    parser = argparse.ArgumentParser(
        description='Ignore open Semgrep findings for archived GitHub repositories.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  # Process all archived repos
  python3 ignore_archived_repo_findings_GH.py

  # Only process repos archived on or after a specific date
  python3 ignore_archived_repo_findings_GH.py --since 2025-01-01
        """
    )
    parser.add_argument(
        '--since',
        metavar='YYYY-MM-DD',
        help='Only process repositories archived on or after this date.'
    )
    args = parser.parse_args()

    since_dt = None
    if args.since:
        try:
            since_dt = datetime.strptime(args.since, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        except ValueError:
            parser.error(f'Invalid date format "{args.since}". Use YYYY-MM-DD.')

    config = dotenv_values('.env')

    deployment_id, deployment_slug = get_deployment_info(config['SEMGREP_API_TOKEN'])
    print(f'Deployment: {deployment_slug} (id={deployment_id})')

    archived_repos = get_archived_repositories(
        config['GITHUB_ORG'], config['GITHUB_API_TOKEN'], config['GITHUB_API_URL'],
        since_dt=since_dt,
    )

    for repo in archived_repos:
        repo_full_name = config['GITHUB_ORG'] + '/' + repo['name']
        print(f'\nProcessing {repo_full_name}...')
        ignore_open_findings(deployment_id, repo_full_name, config['SEMGREP_API_TOKEN'])


if __name__ == '__main__':
    main()
