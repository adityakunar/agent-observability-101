#!/bin/sh
# Release check for a rapid-mlx upgrade (experiments/dependency.md): every customer page on
# the pinned version and on a new one, nothing else changed, then compared page by page.
#
#   make release-check NEW=<version> [PAGES="allergen order"]
#
# The new version goes beside the pin, in its own uv tool folder on the pinned Python, in
# the home of whoever runs rapid-mlx (RUN_AS, MLX_HOME and PIN* come from the Makefile).
# That install is the one step that uses the network. Blocks run A B B A (A the pin, B the
# new version), each block one run of every page, 3 batches x 7 chats: 42 chats a side per
# page, with the order lock on, as a shop would ship it. Exit 0 only when every page passes
# compare: one change, and no promise got worse or broke. Compare counts promises, not
# waits: read the waits it prints after, per block.
# It stops any model already on :9000 first, and what it started when it ends.
set -eu
new=${1:?usage: make release-check NEW=<rapid-mlx version> [PAGES=...]}
shift
pages=${*:-$(cd customers && ls -- *.toml | sed 's/\.toml$//')}
[ -n "$RUN_AS" ] || { echo "release-check: rapid-mlx is not installed: see make model." >&2; exit 1; }
tools=$MLX_HOME/.rapid-mlx/tools/rapid-mlx-$new-py$PIN_PYTHON
out=.run/release/$(date +%Y%m%d-%H%M%S)-$new
mkdir -p "$out"

keep=
case $RUN_AS in sudo*)  # the password once, then kept fresh while the blocks run
    sudo -v
    while sleep 50; do sudo -n -v || exit 0; done >/dev/null 2>&1 &
    keep=$! ;;
esac
# On the way out, also after Ctrl+C: stop the model and the pizza server that make up started.
trap 'make --no-print-directory down >/dev/null 2>&1 || true; [ -z "$keep" ] || kill $keep 2>/dev/null' EXIT
trap 'exit 130' INT TERM

if [ ! -x "$tools/bin/rapid-mlx" ]; then
    echo "-> installing rapid-mlx $new on Python $PIN_PYTHON in $tools"
    $RUN_AS UV_TOOL_DIR="$tools/tools" UV_TOOL_BIN_DIR="$tools/bin" \
        uv tool install --python "$PIN_PYTHON" "rapid-mlx==$new"
fi

block() {  # block A1|B1|...: start the block's server, then one run of every page
    case $1 in
        A*) v=$PIN; as=$RUN_AS ;;
        B*) v=$new; as="$RUN_AS PATH=$tools/bin:/usr/bin:/bin:/usr/sbin:/sbin" ;;
    esac
    make --no-print-directory model-stop
    make --no-print-directory up RUN_AS="$as" RAPID_MLX_VERSION="$v"
    cp .run/model.log "$out/model-$1.log"  # which copy started, and how
    for page in $pages; do
        before=$(ls -t .run/measure 2>/dev/null | head -n 1)
        echo "== $1 $page rapid-mlx $v $(date +%T)"
        make --no-print-directory measure SCENARIO="$page" CHATS=7 CATCH=on RECEIPT=off \
            CONSENT=on TEMPERATURE=0.2
        newest=$(ls -t .run/measure | head -n 1)
        # A failed run leaves no new folder: stop rather than count an older run.
        [ "$newest" != "$before" ] || { echo "release-check: no records for $1 $page" >&2; exit 1; }
        mv ".run/measure/$newest" "$out/$1-$(echo "$page" | tr / -)"
    done
}

for b in A1 B1 B2 A2; do block "$b"; done

status=0
for page in $pages; do
    p=$(echo "$page" | tr / -)
    echo "== compare $page (before: $PIN, after: $new)"
    make --no-print-directory compare BEFORE="$out/A1-$p,$out/A2-$p" \
        AFTER="$out/B1-$p,$out/B2-$p" || status=1
    for b in A1 B1 B2 A2; do  # the customer's wait per block: a real cost shows in both blocks
        echo "-- $b, seconds per turn"
        make --no-print-directory measure RUN="$out/$b-$p" | grep ' median ' || true
    done
done > "$out/compare.txt" 2>&1
cat "$out/compare.txt"
echo "release check done: $out (exit $status: the promises only; read the waits above)"
exit $status
