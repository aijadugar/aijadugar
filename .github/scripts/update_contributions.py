import os
import requests
from collections import defaultdict
import re

USERNAME = "aijadugar"
README_FILE = "README.md"
START_MARKER = "<!-- CONTRIBUTIONS:START -->"
END_MARKER = "<!-- CONTRIBUTIONS:END -->"

def get_prs():
    # Search for PRs authored by you, excluding your own repositories
    query = f"type:pr author:{USERNAME} -user:{USERNAME}"
    url = f"https://api.github.com/search/issues?q={query}&sort=updated&order=desc&per_page=100"
    token = os.getenv("GITHUB_TOKEN")
    headers = {"Authorization": f"token {token}"} if token else {}
    
    all_prs = []
    page = 1
    while True:
        resp = requests.get(f"{url}&page={page}", headers=headers)
        if resp.status_code != 200:
            print(f"Error: {resp.status_code} - {resp.text}")
            break
        data = resp.json()
        items = data.get("items", [])
        if not items:
            break
        all_prs.extend(items)
        if len(items) < 100:
            break
        page += 1
        if page > 5:  # Limit to 500 PRs to respect API limits
            break
    return all_prs

def generate_markdown(prs):
    repos = defaultdict(lambda: {"open": 0, "merged": 0, "closed": 0, "pr_numbers": [], "repo_url": ""})
    
    for pr in prs:
        repo_full_name = pr["repository_url"].replace("https://api.github.com/repos/", "")
        repos[repo_full_name]["repo_url"] = pr["repository_url"].replace("api.github.com/repos", "github.com")
        
        if pr["state"] == "open":
            repos[repo_full_name]["open"] += 1
        elif pr["state"] == "closed":
            if pr.get("pull_request", {}).get("merged_at"):
                repos[repo_full_name]["merged"] += 1
            else:
                repos[repo_full_name]["closed"] += 1
        
        repos[repo_full_name]["pr_numbers"].append(f"#{pr['number']}")

    # Sort descending by total of open and merged contributions
    sorted_repos = sorted(
        repos.items(), 
        key=lambda x: x[1]["open"] + x[1]["merged"], 
        reverse=True
    )

    lines = []
    lines.append("### Open Source Contributions")
    lines.append("")
    lines.append("| Repository | Open | Merged | Closed | Recent Activity |")
    lines.append("| :--- | :---: | :---: | :---: | :--- |")

    top_5 = sorted_repos[:5]
    remaining = sorted_repos[5:]

    # Render Top 5
    for repo_name, data in top_5:
        repo_link = f"[{repo_name}]({data['repo_url']})"
        recent_prs = ", ".join(data["pr_numbers"][:3])
        if len(data["pr_numbers"]) > 3:
            recent_prs += " ..."
        lines.append(f"| {repo_link} | {data['open']} | {data['merged']} | {data['closed']} | @{USERNAME} in {recent_prs} |")

    # Render "Show more" dropdown for the rest
    if remaining:
        lines.append("")
        lines.append("<details>")
        lines.append("<summary>Show more contributions</summary>")
        lines.append("")
        lines.append("| Repository | Open | Merged | Closed | Recent Activity |")
        lines.append("| :--- | :---: | :---: | :---: | :--- |")
        for repo_name, data in remaining:
            repo_link = f"[{repo_name}]({data['repo_url']})"
            recent_prs = ", ".join(data["pr_numbers"][:3])
            if len(data["pr_numbers"]) > 3:
                recent_prs += " ..."
            lines.append(f"| {repo_link} | {data['open']} | {data['merged']} | {data['closed']} | @{USERNAME} in {recent_prs} |")
        lines.append("")
        lines.append("</details>")

    return "\n".join(lines)

def update_readme():
    with open(README_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    prs = get_prs()
    new_content_block = generate_markdown(prs)

    # Replace content between markers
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
