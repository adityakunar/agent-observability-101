#!/bin/sh
# Promise check for a change to what the model reads: the prompt, a tool, its description, or
# the code around them. The same customers on the old code and on yours, then compared.
#
#   make promise-check OLD=<commit> [PAGES="readme order change allergen"] [CHATS=2] [CONSENT=on]
#
# The model reads the prompt and every tool description with every message, so a new tool can
# break an order that never uses it. OLD (main) is checked out beside your code, in .run/.
# Blocks run A B B A (A the old code, B yours) on one model server, each block one run of
# every page, 3 batches x 2 chats: 12 chats a side per page, with the settings of a plain
# make chat, as the README's reader runs it. CONSENT=on plays the order lock instead; its
# prompt is two lines shorter, so it is a different text for the model.
# That finds a break, not a small drop: from 12 of 12, "worse" starts at 8 of 12.
# Chance alone can read "worse": on unchanged code, a promise kept in half its chats does so
# in about 3 checks of 100, and the pages hold 16 promises. So a page that reads worse is
# played a second time, and it stops the check only when that round, read alone, says worse
# again. Exit 0 only when no page did.
# It needs the model (make model, in this folder) and committed code.
set -eu
old=$(git rev-parse --verify --quiet "${1:?usage: make promise-check OLD=<commit> [PAGES=...]}^{commit}") ||
    { echo "promise-check: no commit $1" >&2; exit 2; }
shift
[ "$old" != "$(git rev-parse HEAD)" ] ||
    { echo "promise-check: OLD is the commit you are on, so there is nothing to compare." >&2; exit 2; }
pages=${*:-readme order change allergen}
[ -z "$(git status --porcelain)" ] ||
    { echo "promise-check: commit your changes first, so the records can name the code." >&2; exit 2; }
[ -s .run/model-python ] ||
    { echo "promise-check: start the model in this folder (make model), so the records can name its Python." >&2; exit 2; }
out=$PWD/.run/promises/$(date +%Y%m%d-%H%M%S)
mkdir -p "$out"
git worktree add --quiet --detach "$out/old" "$old"
trap 'git worktree remove --force "$out/old"' EXIT
trap 'exit 130' INT TERM
mkdir -p "$out/old/.run"
cp .run/model-python "$out/old/.run/"
[ ! -f .run/model-weights ] || cp .run/model-weights "$out/old/.run/"

both=
for page in $pages; do
    if [ -f "$out/old/customers/$page.toml" ]; then both="$both $page"
    else echo "promise-check: $page is new, so there is nothing to compare it with: skipped"; fi
done
[ -n "$both" ] || { echo "promise-check: no page to compare" >&2; exit 2; }

play() {  # play <round> <pages>: blocks A B B A of those pages, saved as A<round>a, B<round>a, ...
    for block in "A$1a" "B$1a" "B$1b" "A$1b"; do
        case $block in A*) code=$out/old ;; B*) code=$PWD ;; esac
        for page in $2; do
            echo "== $block $page $(date +%T)"
            before=$(ls -t "$code/.run/measure" 2>/dev/null | head -n 1)
            make --no-print-directory -C "$code" measure SCENARIO="$page" CHATS="${CHATS:-2}" CATCH=on \
                RECEIPT=off CONSENT="${CONSENT:-off}" TEMPERATURE=0.2
            newest=$(ls -t "$code/.run/measure" | head -n 1)
            # A failed run leaves no new folder: stop rather than count an older run.
            [ "$newest" != "$before" ] || { echo "promise-check: no records for $block $page" >&2; exit 1; }
            mv "$code/.run/measure/$newest" "$out/$block-$(echo "$page" | tr / -)"
        done
    done
}

worse() {  # worse <round> <pages>: compare each page, print the pages that did not pass
    for page in $2; do
        p=$(echo "$page" | tr / -)
        echo "== compare $page, round $1 (before: $(git rev-parse --short "$old"), after: $(git rev-parse --short HEAD))" >> "$out/compare.txt"
        make --no-print-directory compare BEFORE="$out/A$1a-$p,$out/A$1b-$p" AFTER="$out/B$1a-$p,$out/B$1b-$p" \
            >> "$out/compare.txt" 2>&1 || printf ' %s' "$page"
    done
}

play 1 "$both"
again=$(worse 1 "$both")
still=
if [ -n "$again" ]; then
    echo "promise-check: read worse once:$again. Playing again: chance rarely says it twice."
    play 2 "$again"
    still=$(worse 2 "$again")
fi
cat "$out/compare.txt"
if [ -n "$still" ]; then
    echo "promise check: worse in both rounds:$still. Records: $out"
    exit 1
fi
echo "promise check passed${again:+ (worse in round 1 only:$again)}. Records: $out"
