#!/usr/bin/env bash
# For disposable Linux CI runners. Never supply a personal resume to these tests.
set -euo pipefail
python -m pip install -q -r requirements.txt
python server.py > /tmp/rolelens-server.log 2>&1 &
server_pid=$!
cleanup() {
  kill "$server_pid" || true
  if [[ -n "$container" ]]; then docker rm -f "$container" >/dev/null || true; fi
}
container=""
trap cleanup EXIT
curl --retry 10 --retry-connrefused --retry-delay 1 -fsS http://127.0.0.1:8787/ -o /tmp/rolelens-page
grep -q RoleLens /tmp/rolelens-page
kill -0 "$server_pid"
case "$1" in
  browser)
    node test_engine.js
    python -m unittest -v test_agents test_local_ai
    python build.py
    python -m pip install -q playwright
    python -m playwright install --with-deps chromium --only-shell
    python test_browser.py
    ;;
  model)
    container=$(docker run -d -p 127.0.0.1:11434:11434 ollama/ollama:latest)
    curl --retry 15 --retry-delay 1 --retry-all-errors -fsS http://127.0.0.1:11434/api/version
    model=$(python -c "import agents;print(agents.MODEL)")
    docker exec "$container" ollama pull "$model" 2>/tmp/rolelens-pull.log || {
        tail -c 1000 /tmp/rolelens-pull.log
        exit 1
    }
    docker exec "$container" ollama list
    python -X utf8 local_ai.py --test-only || {
        if [[ -f .runtime/live-error.txt ]]; then tail -n 12 .runtime/live-error.txt; fi
        exit 1
    }
    docker exec "$container" ollama ps
    if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
      printf '### Local Ollama · %s\n\n' "$model" >> "$GITHUB_STEP_SUMMARY"
      sed 's/^/    /' .runtime/last-success.json >> "$GITHUB_STEP_SUMMARY"
    fi
    ;;
  *) echo "Expected browser or model"; exit 2 ;;
esac
