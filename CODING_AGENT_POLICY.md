# Coding agent policy

Rules for AI coding agents (Claude Code, GitHub Copilot) and the developers who use them. Each rule belongs to a
control on the **Coding Agents** use case in Deeploy.

> Like the Deeploy setup in this repo, a company would normally publish this policy once, organisation-wide. It's
> here so the project works on its own.

| Rule | Control | Checked |
| --- | --- | --- |
| **R1. Only approved agents.** Use Claude Code or GitHub Copilot through the company accounts. Commits written with an agent keep its co-author line (`Co-Authored-By: Claude …`, `Co-authored-by: Copilot …`). | CAC-01 | Evidence agent, after every change to main |
| **R2. Only approved models.** Claude Opus or Sonnet in Claude Code; GPT 6 Luna, MAI Code 2 Flash or Copilot's automatic choice in Copilot. | CAC-01 | In the agent sessions in Deeploy |
| **R3. Every session is registered.** Every coding agent session registers itself in Deeploy and reports what it did. | CAC-02 | In Deeploy |
| **R4. A person reviews AI-written code before it goes live (human in the loop).** AI-written changes reach main only through a pull request that says AI was used and is approved by someone other than the author. | CAC-03 | Evidence agent, after every change to main |
| **R5. A person approves anything that leaves the laptop.** Agents don't push, open pull requests, delete files or read secrets or `.env` files without the developer's approval. | CAC-04 | Agent permission settings, and the sessions in Deeploy |
| **R6. Agents don't change their own rules.** AI-written changes to the agent setup (`CLAUDE.md`, `.claude/`, `.github/copilot-instructions.md`, `.vscode/mcp.json`, this policy), the CI workflows or the evidence agent need a review by someone other than the author. | CAC-04 | Evidence agent, after every change to main |
| **R7. Malfunctions are logged.** An AI-written change that had to be reverted or fixed, or an agent that broke a rule, is logged as an `ai-governance` issue and handled. | CAC-05 | Evidence agent, after every change to main |

When the evidence agent finds a rule broken, it opens an `ai-governance` issue and records the exception on the
control in Deeploy. The owner of the Coding Agents use case decides what happens next.
