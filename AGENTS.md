# Working on FaithEcho

Read [SPEC.md](SPEC.md) for user behaviour and [docs/backlog.md](docs/backlog.md)
for the next deliverable. Check [the architecture](docs/architecture.md) and
relevant records in `docs/adr/` before changing a technical decision.

## Branches and pull requests

- Never commit or push directly to `main`. Start each backlog item or
  maintenance task on a short-lived branch from up-to-date `main`. Use
  `feature/`, `fix/`, `refactor/`, `docs/` or `chore/` and include the
  item ID when available, such as `feature/fe-01-provider-evaluation`.
- Keep each commit focused and understandable on its own. Review the
  staged diff before committing. Push the branch and open a PR against
  `main` using [the template](.github/pull_request_template.md).
- Monitor the required GitHub Actions job `check`. Fix failures, address
  review comments and keep the branch current with `main`. Rerun checks
  after changes and resolve conversations once addressed.
- Never merge or enable auto-merge without the user's explicit approval
  for that PR. A passing check alone does not grant permission. Once
  approved and all required checks pass, squash merge. GitHub deletes
  the merged remote branch automatically.

## Development loop

1. Inspect `git status --short`. Preserve unrelated work. Stay within the
   requested change or one small backlog item.
2. Describe the observable outcome. For behaviour changes, write a failing
   pytest test and verify the reason it fails.
3. Implement the smallest change that passes, then refactor. Use Python
   3.12, type annotations and plain HTML, CSS and JavaScript. Keep provider
   choices and credentials out of the browser.
4. Run the focused test with `uv run --locked pytest path/to/test.py`, then
   `make check`. Use `make format` for formatting. Manage dependencies with
   `uv add` or `uv add --dev` and keep `uv.lock` with dependency changes.
5. Update the backlog when acceptance criteria are met. Keep the spec in
   sync with agreed behaviour. For significant decisions, add a numbered
   ADR with context, decision and consequences. Report checks and gaps.

## Tests and data

- Add unit tests for logic, integration tests for boundaries and browser
  tests for attendee workflows as each feature arrives. Use `tests/unit/`,
  `tests/integration/` and `tests/e2e/` respectively.
- Default tests and CI use simulated providers, synthetic fixtures and
  controlled time. Avoid real sleeps for the two-minute timeout.
- Mark external provider tests with `@pytest.mark.live`. Keep network calls
  inside the test or fixture so collection is safe. Run them only when
  explicitly requested with `uv run --locked pytest -m live`.
- Keep private recordings under ignored `local/`. Never log service audio,
  captions, provider payloads or credentials. Use aggregate measurements.
