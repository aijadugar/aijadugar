import os
import re
from collections import defaultdict
from datetime import datetime

import requests

USERNAME = "aijadugar"
README_FILE = "README.md"
START_MARKER = "<!-- CONTRIBUTIONS:START -->"
END_MARKER = "<!-- CONTRIBUTIONS:END -->"


def fetch_github_items(query, token):
    url = f"https://api.github.com/search/issues?q={query}&sort=updated&order=desc&per_page=100"
    headers = {"Authorization": f"token {token}"} if token else {}

    all_items = []
    page = 1
    while True:
        resp = requests.get(f"{url}&page={page}", headers=headers, timeout=30)
        if resp.status_code != 200:
            # Stop here so a failed request never overwrites the README with partial data
            raise RuntimeError(f"Error fetching {query}: {resp.status_code} - {resp.text}")

        items = resp.json().get("items", [])
        if not items:
            break

        all_items.extend(items)
        if len(items) < 100:
            break

        page += 1
        if page > 5:  # Limit to 500 items to respect API rate limits
            break

    return all_items


def generate_markdown():
    token = os.getenv("GITHUB_TOKEN")
    repos = defaultdict(lambda: {
        "open_prs": 0,
        "merged_prs": 0,
        "closed_prs": 0,
        "open_issues": 0,
        "closed_issues": 0,
        "activity": [],
        "repo_url": ""
    })

    # Fetch PRs and issues in every state (open, closed, merged)
    prs = fetch_github_items(f"type:pr author:{USERNAME} -user:{USERNAME}", token)
    issues = fetch_github_items(f"type:issue author:{USERNAME} -user:{USERNAME}", token)

    for item in prs + issues:
        repo_name = item["repository_url"].replace("https://api.github.com/repos/", "")
        repo = repos[repo_name]
        repo["repo_url"] = f"https://github.com/{repo_name}"

        if "pull_request" in item:
            if item["state"] == "open":
                repo["open_prs"] += 1
            elif item["pull_request"].get("merged_at"):
                repo["merged_prs"] += 1
            else:
                repo["closed_prs"] += 1
        elif item["state"] == "open":
            repo["open_issues"] += 1
        else:
            repo["closed_issues"] += 1

        repo["activity"].append({
            "number": item["number"],
            "url": item["html_url"],
            "updated_at": item["updated_at"]
        })

    # Newest activity first inside each repo
    for repo in repos.values():
        repo["activity"].sort(key=lambda x: x["updated_at"], reverse=True)

    # Most recently updated repo at the top
    sorted_repos = sorted(
        repos.items(),
        key=lambda x: x[1]["activity"][0]["updated_at"],
        reverse=True
    )[:7]  # Top 7 only

    lines = []
    lines.append("| Repository | Last Updated | Open PRs | Merged PRs | Closed PRs | Open Issues | Closed Issues | Recent Activity |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")

    for repo_name, data in sorted_repos:
        repo_link = f"[{repo_name}]({data['repo_url']})"

        # Date of the latest activity, linking straight to that PR or issue
        latest = data["activity"][0]
        date = datetime.strptime(latest["updated_at"], "%Y-%m-%dT%H:%M:%SZ").strftime("%d %b %Y")
        latest_link = f"[{date}]({latest['url']})"

        # Clickable counts linking to the filtered list in that repo
        pulls = f"https://github.com/{repo_name}/pulls?q=is%3Apr+author%3A{USERNAME}"
        issues_url = f"https://github.com/{repo_name}/issues?q=is%3Aissue+author%3A{USERNAME}"

        open_link = f"[{data['open_prs']}]({pulls}+is%3Aopen)"
        merged_link = f"[{data['merged_prs']}]({pulls}+is%3Amerged)"
        closed_link = f"[{data['closed_prs']}]({pulls}+is%3Aclosed+is%3Aunmerged)"
        open_issues_link = f"[{data['open_issues']}]({issues_url}+is%3Aopen)"
        closed_issues_link = f"[{data['closed_issues']}]({issues_url}+is%3Aclosed)"

        recent_str = ", ".join(f"[#{i['number']}]({i['url']})" for i in data["activity"][:3])

        lines.append(
            f"| {repo_link} | {latest_link} | {open_link} | {merged_link} | {closed_link} "
            f"| {open_issues_link} | {closed_issues_link} | {recent_str} |"
        )

    return "\n".join(lines)


def update_readme():
    with open(README_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    new_content_block = generate_markdown()
    pattern = re.compile(f"{START_MARKER}.*?{END_MARKER}", re.DOTALL)
    replacement = f"{START_MARKER}\n\n{new_content_block}\n\n{END_MARKER}"

    if pattern.search(content):
        new_content = pattern.sub(lambda _: replacement, content)
    else:
        new_content = content + f"\n\n{replacement}\n"

    with open(README_FILE, "w", encoding="utf-8") as f:
        f.write(new_content)

    print("README updated successfully.")


if __name__ == "__main__":
    update_readme()
