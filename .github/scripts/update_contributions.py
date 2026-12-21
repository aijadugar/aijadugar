import os
import requests
from collections import defaultdict
import re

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
        resp = requests.get(f"{url}&page={page}", headers=headers)
        if resp.status_code != 200:
            print(f"Error fetching {query}: {resp.status_code} - {resp.text}")
            break
        
        data = resp.json()
        items = data.get("items", [])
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
        "issues_opened": 0,
        "activity": [],
        "repo_url": ""
    })

    # Fetch PRs and Issues separately for accurate counting
    prs = fetch_github_items(f"type:pr author:{USERNAME} -user:{USERNAME}", token)
    issues = fetch_github_items(f"type:issue author:{USERNAME} -user:{USERNAME}", token)

    for pr in prs:
        repo_full_name = pr["repository_url"].replace("https://api.github.com/repos/", "")
        repos[repo_full_name]["repo_url"] = pr["repository_url"].replace("api.github.com/repos", "github.com")
        
        if pr["state"] == "open":
            repos[repo_full_name]["open_prs"] += 1
        elif pr["state"] == "closed" and pr.get("pull_request", {}).get("merged_at"):
            repos[repo_full_name]["merged_prs"] += 1
            
        repos[repo_full_name]["activity"].append({
            "number": pr["number"],
            "url": pr["html_url"],
            "updated_at": pr["updated_at"]
        })

    for issue in issues:
        repo_full_name = issue["repository_url"].replace("https://api.github.com/repos/", "")
        repos[repo_full_name]["repo_url"] = issue["repository_url"].replace("api.github.com/repos", "github.com")
        repos[repo_full_name]["issues_opened"] += 1
        
        repos[repo_full_name]["activity"].append({
            "number": issue["number"],
            "url": issue["html_url"],
            "updated_at": issue["updated_at"]
        })

    # Sort descending by merged PRs, then by open PRs
    sorted_repos = sorted(
        repos.items(),
        key=lambda x: (x[1]["merged_prs"], x[1]["open_prs"]),
        reverse=True
    )[:7]  # Top 7 only

    lines = []
    lines.append("| Repository | Open PRs | Merged PRs | Issues Opened | Recent Activity |")
    lines.append("| :--- | :---: | :---: | :---: | :--- |")

    for repo_name, data in sorted_repos:
        repo_link = f"[{repo_name}]({data['repo_url']})"
        
        # Clickable counts linking to filtered GitHub search for that specific repo
        open_link = f"[{data['open_prs']}](https://github.com/{repo_name}/pulls?q=is%3Aopen+author%3A{USERNAME})"
        merged_link = f"[{data['merged_prs']}](https://github.com/{repo_name}/pulls?q=is%3Amerged+author%3A{USERNAME})"
        issues_link = f"[{data['issues_opened']}](https://github.com/{repo_name}/issues?q=is%3Aissue+author%3A{USERNAME})"
        
        # Sort activity by most recent and take top 3
        recent = sorted(data["activity"], key=lambda x: x["updated_at"], reverse=True)[:3]
        recent_links = [f"[#{item['number']}]({item['url']})" for item in recent]
        recent_str = ", ".join(recent_links)
        
        lines.append(f"| {repo_link} | {open_link} | {merged_link} | {issues_link} | {recent_str} |")

    lines.append("")
    lines.append(f"**view all**: [Open PRs](https://github.com/pulls?q=author:{USERNAME}+is:open) | [Merged PRs](https://github.com/pulls?q=author:{USERNAME}+is:merged)")

    return "\n".join(lines)

def update_readme():
    with open(README_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    new_content_block = generate_markdown()

    pattern = re.compile(f"{START_MARKER}.*?{END_MARKER}", re.DOTALL)
    replacement = f"{START_MARKER}\n\n{new_content_block}\n\n{END_MARKER}"
    
    if pattern.search(content):
        new_content = pattern.sub(replacement, content)
    else:
        new_content = content + f"\n\n{replacement}\n"

    with open(README_FILE, "w", encoding="utf-8") as f:
        f.write(new_content)
    print("README updated successfully.")

if __name__ == "__main__":
    update_readme()
