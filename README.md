# todo-cli

A tiny to-do list for the terminal.

    python3 todo.py add Buy milk
    python3 todo.py list
    python3 todo.py done 1

## Coding agents and Deeploy

This project is set up for two AI coding agents, Claude Code and GitHub Copilot. Both register their sessions in
[Deeploy](https://deeploy.ml), an AI governance platform, through the Deeploy MCP server.

| File | What it does |
| --- | --- |
| `CLAUDE.md` | Project instructions for Claude Code, plus the Deeploy registration section |
| `.github/copilot-instructions.md` | The same for GitHub Copilot |
| `.vscode/mcp.json` | Connects GitHub Copilot in VS Code to the Deeploy MCP server |
| `.claude/settings.json` | Which actions Claude Code may take without asking (edit files, run the app and its tests) |
| `.github/workflows/deeploy-evidence.yml` | On every change to main: runs the checks (tests, review, lint, secret scan, agent registration) and records the results as evidence in Deeploy |

The Deeploy parts are in this repo so it works on its own. In a company rollout you'd normally set them up once,
organisation-wide (Claude organisation settings and managed policy, Copilot / VS Code settings managed by IT),
instead of in every repository. Claude Code gets the Deeploy tools from the Deeploy connector in the Claude
organisation settings.

The evidence workflow talks to the Deeploy API with its own credential (repository secrets `DEEPLOY_CLIENT_ID`
and `DEEPLOY_CLIENT_SECRET`), not through MCP: MCP is for agents acting for a signed-in person, and a pipeline has
no person to sign in.
