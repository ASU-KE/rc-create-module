sol_stage := "sol:/scratch/acchapm1/transfer/createmodule/"

# Default: list available recipes
default:
  @just --list

# Run the test suite (extra args go to pytest)
test *args:
  uv run pytest {{args}}

# Lint and format-check
lint:
  uv run ruff check
  uv run ruff format --check

# Format the code
fmt:
  uv run ruff format

# Rewrite tests/golden/*.lua after an intended template change (review the diff!)
update-golden:
  uv run pytest --update-golden -q

# Print an example modulefile
render-example:
  uv run createmodule -n example -v 1.0 -d "An example package." -u https://example.org -a "$(id -un)" --alias "ex=example --fast" --message "Try the ex alias." --stdout --yes

# Copy handoff scripts to the Sol transfer dir, for Alan to run as software
stage-handoffs:
  rsync -av --chmod=F755 handoffs/ {{sol_stage}}
