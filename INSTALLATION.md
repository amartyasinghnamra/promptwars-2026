# PromptWars Engineering Kit

## Contents
- `GEMINI.md`: authoritative project-wide instruction contract.
- `AGENTS.md`: cross-agent entry point pointing to the authority.
- `PROMPTWARS_EVENT_MODE.md`: event-specific rapid workflow.
- `.agent/rules/*.md`: focused Git, security, testing, documentation and deployment policies.
- `PROJECT_PROGRESS.md`: single living project status source.
- `docs/`: concise templates to populate after the surprise problem is revealed.
- `README.md`, `.gitignore`, `.env.example`: repository starter files.

## Install into a repository
Extract/copy the contents into the root of the hackathon repository. Preserve the `.agent/` directory. Do not put these files in `~/` and expect them to apply automatically to every workspace.

Example:
```bash
mkdir -p ~/Projects/promptwars-project
cd ~/Projects/promptwars-project
unzip ~/Downloads/promptwars-engineering-kit.zip
```
If the ZIP extracts into a containing folder, copy its contents into the repository root rather than nesting the entire folder.

## Antigravity
Open the repository root as the Antigravity workspace. Check Antigravity's Rules/Agent settings to confirm workspace rules are enabled and that `.agent/rules/` files are recognized by the installed version. Keep `GEMINI.md` openable/readable as the main instruction file; `AGENTS.md` is a portable entry point for compatible coding agents. Do not assume any instruction file is active until you verify it in the agent's context/rules UI or ask the agent to summarize the governing instructions.

## Important
- The templates are deliberately incomplete. Fill project-specific details only after the challenge statement is revealed.
- `PROJECT_PROGRESS.md` is a status file, not a policy file.
- Do not create or push a Git repository until you confirm the intended GitHub URL and inspect whether the remote is truly empty.
- GitHub Pages serves static sites only. Use a separate backend for private AI keys/server-side work.
- Never commit real `.env` secrets.
