#!/usr/bin/env python3
"""Deeploy evidence: run the checks behind the "Coding agent controls" and record the results in Deeploy.

Runs in GitHub Actions on every push to main (.github/workflows/deeploy-evidence.yml). For each control it updates
one evidence entry, "CI: latest run on main", and sets the control to completed (check passed) or in progress (gap).

| Control | Checked here |
| --- | --- |
| CAC-01 Approved agents, sessions registered | Agents named in the commits are approved, registered in Deeploy and linked to the use case; the repo has the Deeploy setup |
| CAC-02 Tests pass | Runs the unittest suite |
| CAC-03 Human review | The change came through a pull request, AI use was disclosed, and someone other than the author approved it |
| CAC-04 Quality and security | ruff and a basic pattern-based secret scan |
| CAC-05 Malfunctions handled | Not checked here: handled by people |

Talks to the Deeploy REST API with a machine credential (OAuth client credentials). The Deeploy MCP server is for
agents that act for a signed-in person; a pipeline has no person to sign in, so it uses the API.

Environment: DEEPLOY_CLIENT_ID and DEEPLOY_CLIENT_SECRET (or DEEPLOY_ACCESS_KEY and DEEPLOY_SECRET_KEY to run it
locally), DEEPLOY_WORKSPACE_ID, DEEPLOY_USE_CASE, and the usual GitHub Actions variables. --dry-run prints the
evidence instead of sending it.
"""

import base64
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

DEEPLOY = os.environ.get("DEEPLOY_API", "https://api.app.deeploy.ml")
WORKSPACE = os.environ.get("DEEPLOY_WORKSPACE_ID", "dfeafb06-ae63-4851-967b-667bebe064f8")
USE_CASE = os.environ.get("DEEPLOY_USE_CASE", "Coding Agents")
REPO = os.environ.get("GITHUB_REPOSITORY", "wkleynen-code/todo-cli")
SHA = os.environ.get("GITHUB_SHA") or subprocess.run(["git", "rev-parse", "HEAD"], check=False, capture_output=True,
                                                     text=True).stdout.strip()
SERVER = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
RUN_URL = (f"{SERVER}/{REPO}/actions/runs/{os.environ['GITHUB_RUN_ID']}" if os.environ.get("GITHUB_RUN_ID")
           else "local run")
EVIDENCE_NAME = "CI: latest run on main"
APPROVED_AGENTS = {"claude": "Claude Code", "copilot": "GitHub Copilot"}
DRY_RUN = "--dry-run" in sys.argv


def http(method, url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {url}: {e.code} {e.read()[:300]!r}") from None
    return json.loads(body) if body.strip() else {}


# ---------- Deeploy ----------

def deeploy_auth():
    cid, secret = os.environ.get("DEEPLOY_CLIENT_ID"), os.environ.get("DEEPLOY_CLIENT_SECRET")
    if cid and secret:
        basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        token = http("POST", f"{DEEPLOY}/oauth2/token",
                     {"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
                     b"grant_type=client_credentials")["access_token"]
        return {"Authorization": f"Bearer {token}"}
    key, secret = os.environ["DEEPLOY_ACCESS_KEY"], os.environ["DEEPLOY_SECRET_KEY"]
    return {"Authorization": "Basic " + base64.b64encode(f"{key}:{secret}".encode()).decode()}


def items(j):
    return j.get("data", j) if isinstance(j, dict) else j


class Deeploy:
    def __init__(self):
        self.h = deeploy_auth()
        self.w = f"{DEEPLOY}/workspaces/{WORKSPACE}"

    def get(self, path, **params):
        q = "?" + urllib.parse.urlencode(params) if params else ""
        return http("GET", self.w + path + q, self.h)

    def send(self, method, path, fields=None, body=None):
        if fields is not None:  # multipart/form-data, as the evidence endpoints expect
            b = uuid.uuid4().hex
            data = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                            for k, v in fields.items()) + f"--{b}--\r\n".encode()
            return http(method, self.w + path, {**self.h, "Content-Type": f"multipart/form-data; boundary={b}"}, data)
        return http(method, self.w + path, {**self.h, "Content-Type": "application/json"}, json.dumps(body).encode())


# ---------- GitHub ----------

def github(path):
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    return http("GET", f"https://api.github.com/repos/{REPO}{path}", headers)


def run(*cmd):
    p = subprocess.run(cmd, check=False, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


# ---------- Checks ----------

def agents_in(messages):
    found = set()
    for m in messages:
        for line in m.splitlines():
            if line.lower().startswith("co-authored-by:"):
                who = line.split(":", 1)[1].lower()
                for key, name in APPROVED_AGENTS.items():
                    if key in who:
                        found.add(name)
                if not any(key in who for key in APPROVED_AGENTS) and any(
                        w in who for w in ("bot", "ai", "agent", "cursor", "codex", "gemini", "devin")):
                    found.add("unapproved: " + line.split(":", 1)[1].strip())
    return found


def check_pull_request():
    prs = github(f"/commits/{SHA}/pulls")
    head_msg = run("git", "log", "-1", "--format=%B", SHA)[1]
    if not prs:
        return {"pr": None, "messages": [head_msg]}
    pr = prs[0]
    commits = github(f"/pulls/{pr['number']}/commits")
    reviews = github(f"/pulls/{pr['number']}/reviews")
    author = pr["user"]["login"]
    approvers = sorted({r["user"]["login"] for r in reviews if r["state"] == "APPROVED" and r["user"]["login"] != author})
    body = pr.get("body") or ""
    return {"pr": pr, "author": author, "approvers": approvers,
                "ai_disclosed": bool(re.search(r"- \[[xX]\] Parts of this change were written by an AI", body)),
                "no_ai_ticked": bool(re.search(r"- \[ \] Parts of this change were written by an AI", body)),
                "reviewed_ticked": bool(re.search(r"- \[[xX]\] I reviewed every changed line", body)),
                "messages": [head_msg] + [c["commit"]["message"] for c in commits]}


def check_tests():
    tests = [p for p in pathlib.Path(".").rglob("test*.py") if ".github" not in p.parts]
    if not tests:
        return {"ok": False, "ran": 0, "summary": "No automated tests in the repository yet."}
    code, out = run(sys.executable, "-m", "unittest", "discover", "-v")
    ran = re.search(r"Ran (\d+) tests?", out)
    return {"ok": code == 0, "ran": int(ran.group(1)) if ran else 0,
                "summary": out.splitlines()[-1] if out else "", "tail": "\n".join(out.splitlines()[-15:])}


SECRET_PATTERNS = {
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "AWS access key": r"AKIA[0-9A-Z]{16}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{36,}",
    "hard-coded secret": r"(?i)(secret|password|api_key|apikey|token)\s*[=:]\s*['\"][^'\"\s]{12,}['\"]",
}


def check_quality():
    code, out = run("ruff", "check", ".", "--output-format", "concise")
    files = [f for f in run("git", "ls-files")[1].splitlines() if not f.startswith(".github/scripts/")]
    hits = []
    for f in files:
        try:
            text = pathlib.Path(f).read_text()
        except (UnicodeDecodeError, OSError):
            continue
        hits += [f"{f}: {name}" for name, pat in SECRET_PATTERNS.items() if re.search(pat, text)]
    return {"lint_ok": code == 0, "lint": out.splitlines()[-1] if out else "", "secrets": hits, "files": len(files)}


def check_agents(d, agents_used):
    registered = {a["name"]: a for a in items(d.get("/agents", limit=100))}
    rows, ok = [], True
    for name in APPROVED_AGENTS.values():
        a = registered.get(name)
        linked = bool(a and (a.get("useCase") or {}).get("name") == USE_CASE)
        sessions = len(items(d.get(f"/agents/{a['id']}/traces"))) if a else 0
        ok &= linked and sessions > 0
        rows.append(f"| {name} | {'yes' if a else 'no'} | {'yes' if linked else 'no'} | {sessions} |")
    unapproved = sorted(x for x in agents_used if x.startswith("unapproved: "))
    ok &= not unapproved
    config = {
        "CLAUDE.md": "deeploy" in pathlib.Path("CLAUDE.md").read_text().lower() if pathlib.Path("CLAUDE.md").exists() else False,
        ".github/copilot-instructions.md": pathlib.Path(".github/copilot-instructions.md").exists()
        and "deeploy" in pathlib.Path(".github/copilot-instructions.md").read_text().lower(),
        ".vscode/mcp.json": pathlib.Path(".vscode/mcp.json").exists()
        and "mcp.app.deeploy.ml" in pathlib.Path(".vscode/mcp.json").read_text(),
    }
    ok &= all(config.values())
    return {"ok": ok, "rows": rows, "unapproved": unapproved, "config": config}


# ---------- Evidence ----------

def main():
    now = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M UTC")
    commit = f"[`{SHA[:7]}`]({SERVER}/{REPO}/commit/{SHA})"
    pr = check_pull_request()
    agents_used = agents_in(pr["messages"])
    tests, quality = check_tests(), check_quality()
    d = None if DRY_RUN and not (os.environ.get("DEEPLOY_CLIENT_ID") or os.environ.get("DEEPLOY_ACCESS_KEY")) else Deeploy()
    agents = check_agents(d, agents_used) if d else {"ok": False, "rows": ["| (not checked: no Deeploy credentials) | | | |"],
                                                         "unapproved": [], "config": {}}
    header = f"Run {now} on commit {commit}. Pipeline run: {RUN_URL}\n\n"
    used = ", ".join(sorted(agents_used)) or "none named in the commits"
    pr_link = f"[#{pr['pr']['number']}]({pr['pr']['html_url']})" if pr["pr"] else "none"

    ev = {}
    gaps = []
    if not agents["ok"]:
        gaps += ["an approved agent isn't registered, linked or has no sessions" if any(" no |" in r for r in agents["rows"]) else ""]
        gaps += [f"unapproved agent: {u}" for u in agents["unapproved"]]
        gaps += [f"Deeploy setup missing in {f}" for f, v in agents["config"].items() if not v]
    ev["CAC-01"] = (agents["ok"], header + f"Coding agents named in this change: **{used}**.\n\n"
                    "| Approved agent | Registered in Deeploy | Linked to this use case | Sessions recorded |\n"
                    "| --- | --- | --- | --- |\n" + "\n".join(agents["rows"]) + "\n\n"
                    "Deeploy setup in the repository: " + (", ".join(f"{f} {'✓' if v else '✗'}" for f, v in
                                                                 agents["config"].items()) or "not checked")
                    + ("\n\n**Gaps:** " + "; ".join(g for g in gaps if g) if not agents["ok"] else ""))

    if tests["ran"]:
        t = f"{'Passed' if tests['ok'] else '**Failed**'}: {tests['ran']} tests ran. `{tests['summary']}`"
        t += "\n\n```\n" + tests.get("tail", "") + "\n```"
    else:
        t = "**Gap:** " + tests["summary"]
    ev["CAC-02"] = (tests["ok"], header + "Unit tests (`python -m unittest discover`).\n\n" + t)

    if pr["pr"]:
        review_ok = bool(pr["approvers"]) and (pr["ai_disclosed"] or pr["no_ai_ticked"])
        lines = [f"Pull request {pr_link} by @{pr['author']}, merged into main.",
                 f"- AI involvement disclosed in the pull request: {'yes (AI-assisted)' if pr['ai_disclosed'] else 'yes (no AI)' if pr['no_ai_ticked'] else '**no**'}",
                 f"- Coding agents named in the commits: {used}",
                 f"- Author confirmed they reviewed every changed line: {'yes' if pr['reviewed_ticked'] else 'no'}",
                 f"- Approved by someone other than the author: {', '.join('@' + a for a in pr['approvers']) if pr['approvers'] else '**no**'}"]
        if not pr["approvers"]:
            lines.append("\n**Gap:** merged without an approval from a second person. Turn on branch protection "
                         "for main with at least one required review.")
    else:
        review_ok = False
        lines = ["**Gap:** pushed directly to main, without a pull request.",
                 f"- Coding agents named in the commit: {used}"]
    ev["CAC-03"] = (review_ok, header + "\n".join(lines))

    q_ok = quality["lint_ok"] and not quality["secrets"]
    ev["CAC-04"] = (q_ok, header + f"- Static analysis (ruff): {'passed' if quality['lint_ok'] else '**failed**'}"
                    f" ({quality['lint'] or 'no findings'})\n"
                    f"- Secret scan (pattern-based, {quality['files']} files): "
                    + ("no secrets found" if not quality["secrets"] else "**found:** " + "; ".join(quality["secrets"])))

    summary = ["| Control | Result |", "| --- | --- |"] + [f"| {k} | {'✅ passed' if v[0] else '⚠️ gap'} |"
                                                           for k, v in ev.items()]
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("## Deeploy evidence\n\n" + "\n".join(summary) + "\n\n" +
                    "\n\n".join(f"### {k}\n\n{v[1]}" for k, v in ev.items()) + "\n")
    print("\n".join(summary))

    if DRY_RUN:
        for k, (ok, text) in ev.items():
            print(f"\n===== {k} ({'completed' if ok else 'inProgress'})\n{text}")
        return

    uc = next(u for u in items(d.get("/useCases", limit=100)) if u["name"] == USE_CASE)
    base = f"/useCases/{uc['id']}/useCaseControls"
    controls = {c["control"]["abbreviation"]: c for c in items(d.get(base, limit=200))}
    for abbr, (ok, text) in ev.items():
        c = d.get(f"{base}/{controls[abbr]['id']}")
        existing = next((e for e in c.get("evidences") or [] if e["name"] == EVIDENCE_NAME), None)
        if existing:
            d.send("PATCH", f"{base}/{c['id']}/evidence/{existing['id']}", fields={"name": EVIDENCE_NAME, "source": text})
        else:
            d.send("POST", f"{base}/{c['id']}/evidence", fields={"name": EVIDENCE_NAME, "evidenceType": "text",
                                                                  "source": text})
        status = "completed" if ok else "inProgress"
        if c["status"] != status:
            d.send("PATCH", f"{base}/{c['id']}", body={"status": status})
        print(f"{abbr}: evidence updated, status {status}")


if __name__ == "__main__":
    main()
