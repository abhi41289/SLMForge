# AI pull-request review

**Reviewer:** Claude Code Action (`.github/workflows/claude-review.yml`). Chosen because the repo uses Playwright (`src/forge/executor.py`, `browser` extra in `pyproject.toml`), and the review prompt focuses on Playwright test quality and real bugs. CodeRabbit was skipped because the repo is private and CodeRabbit is not free for private repos.

## When it runs
- Automatically when a PR is opened or gets new commits (`pull_request`: opened, synchronize).
- When someone comments `@claude` on a PR, in the conversation or on a review line (`issue_comment`, `pull_request_review_comment`).

The workflow does not respond to `/review`. Use `@claude` to ask for a fresh review or a specific check.

## Required secret
Add this in the repo under **Settings > Secrets and variables > Actions > New repository secret**:

- `ANTHROPIC_API_KEY`: an Anthropic API key.

The workflow (`.github/workflows/claude-review.yml`) reads only `secrets.ANTHROPIC_API_KEY`. Without that secret the `review` job succeeds and skips the Claude step, so a missing key does not fail the PR.

Alternative: use a Claude subscription instead by running `claude setup-token` and storing the result as `CLAUDE_CODE_OAUTH_TOKEN`, then change the `anthropic_api_key` line in the workflow to use it. The workflow does not read that secret until you do.

## Cursor / Cloud Agent pushes
Pushes from Cursor Cloud Agents arrive as the GitHub App actor `cursor` (type Bot). The workflow sets `allowed_bots: cursor` so those PR syncs can run the review. Do not set `allowed_bots: '*'` on this public repo.

## If you switch to PR-Agent
The earlier option (`qodo-ai/pr-agent`, needs `OPENAI_KEY`) is not installed. If you want it instead, its config can point at other providers, including a local Ollama server. Remove `claude-review.yml` when you switch so there are not two reviews per PR.

## Limits
- Review runs use `--max-turns 5` to cap cost per PR.
- Reviews are advice. They do not block merges unless branch protection requires them.
