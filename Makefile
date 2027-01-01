# A local model, the pizza MCP server with its delivery desk, a terminal chat and its record.
UV          ?= uv
RAPID_MLX_VERSION ?= 1.1.0
# The Python under rapid-mlx is pinned too: left to uv, a new install can land on a newer
# Python, and a version bump becomes two changes (experiments/dependency.md). The stamp
# records the exact patch the server runs on.
RAPID_MLX_PYTHON ?= 3.12
# A second macOS user that holds rapid-mlx (SECURITY.md 3.6). Used when this user has no rapid-mlx.
MODEL_USER  ?= ai-playground
LLM_MODEL   ?= gemma-4-e4b-4bit
# Serve text only: the chat sends no images or audio, so skip their encoders, 0.95 GB of
# weights (deep-dish/gemma-4-e4b). TEXT_ONLY= brings back the multimodal path.
TEXT_ONLY   ?= --text-only
# No prompt cache saved at stop or loaded at start, so no chat outlives the server
# (SECURITY.md 3.5). DISK_CACHES= brings it back.
DISK_CACHES ?= --disable-disk-caches
MLX_ARGS    ?=
# rapid-mlx kill switches: no telemetry, no version check, no web tools in chat (SECURITY.md 3.5).
MLX_ENV     := DO_NOT_TRACK=1 RAPID_MLX_TELEMETRY=0 RAPID_MLX_DISABLE_VERSION_CHECK=1 RAPID_MLX_CHAT_WEB_TOOLS=0
# Who runs rapid-mlx: this user, or the copy in $(MODEL_USER) through sudo (it asks for your password).
RUN_AS      := $(shell if command -v rapid-mlx >/dev/null 2>&1; then echo env; \
	elif [ -n "$(MODEL_USER)" ] && id "$(MODEL_USER)" >/dev/null 2>&1; then echo "sudo -iu $(MODEL_USER) -- env"; fi)
# Only make model-pull downloads. Everything else runs off the network: the Hub switches keep
# rapid-mlx to the weights on disk, and the macOS sandbox refuses every connection that leaves
# the computer, whatever the program tries. The kill switches ask; the sandbox enforces.
# The bind/inbound rule lets the server listen; it did not stop a listen on 0.0.0.0, so
# --host 127.0.0.1 is what keeps the server off the network.
# rapid-mlx runs the server under a parent that restarts it after a crash. The two talk over
# a Unix socket, a file rather than a network connection, in MLX_RUN in the home of the user
# who runs rapid-mlx. The sandbox allows Unix sockets there and nowhere else, because other
# Unix sockets lead to system services. TMPDIR tells rapid-mlx to put the socket there.
MLX_HOME    := $(if $(findstring sudo,$(RUN_AS)),$(shell echo ~$(MODEL_USER)),$(HOME))
MLX_RUN     := $(MLX_HOME)/.rapid-mlx/run
OFFLINE     := HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TMPDIR=$(MLX_RUN) sandbox-exec -p '(version 1)(allow default) \
	(deny network*) (allow network* (remote ip "localhost:*")) \
	(allow network-bind network-inbound (local ip "localhost:*")) \
	(allow network* (local unix-socket (subpath "$(MLX_RUN)")) (remote unix-socket (subpath "$(MLX_RUN)")))'
RAPID_MLX   := $(if $(RUN_AS),$(RUN_AS) $(MLX_ENV) $(OFFLINE) rapid-mlx)
# The Python under rapid-mlx, asked as the user who runs it: the tool's python sits beside the
# rapid-mlx it links to. The stamp cannot look for itself when that user's home is closed
# (SECURITY.md 3.6), so make model and make up record it in $(RUN_DIR)/model-python while
# the server they started runs, and empty it as it stops: a stale record would stamp the
# Python of an older server on a newer one.
SERVER_PYTHON := $(RUN_AS) sh -c '"$$(dirname "$$(readlink -f "$$(command -v rapid-mlx)")")/python" -c "import platform; print(platform.python_version())"'
# The record names the port, so a server on another port is never stamped with it.
RECORD_PYTHON  = version="$$($(SERVER_PYTHON) 2>/dev/null)"; [ -n "$$version" ] \
	&& echo "$$version $(LLM_PORT)" > $(RUN_DIR)/model-python \
	|| { : > $(RUN_DIR)/model-python; echo "note: could not read the server's Python; runs will say not recorded" >&2; }
# The exact model files, recorded the same way: the revision that each downloaded model is at,
# read from the download cache. Without the network, rapid-mlx loads that one (refs/main).
# ($${m}, not $$m: sudo -i lets the user's login shell fill in a bare $$m first.)
MODEL_WEIGHTS := $(RUN_AS) sh -c 'cd "$${HF_HUB_CACHE:-$${HF_HOME:-$${HOME}/.cache/huggingface}/hub}" && for m in models--*; do [ ! -f "$${m}/refs/main" ] || echo "$${m} $$(cat "$${m}/refs/main")"; done'
RECORD_WEIGHTS = { echo $(LLM_PORT); $(MODEL_WEIGHTS) 2>/dev/null || :; } > $(RUN_DIR)/model-weights
FORGET_SERVER  = [ ! -d $(RUN_DIR) ] || { : > $(RUN_DIR)/model-python; : > $(RUN_DIR)/model-weights; }
# (= rather than :=, because RUN_DIR is set further down.)
# Start a server that outlives the terminal: ignore the hang-up signal a closed terminal
# sends, as nohup does, then become the server, so $! is the server's own pid. nohup itself
# stops where macOS has no console to detach from, such as a Claude Code sandbox.
DETACH      := trap '' HUP; exec
# One switch selects the model: a profile from models.toml. Plain make means the local model.
# Without this default, a personal .env.local selects the model and nothing shows it.
PROFILE     ?= local
export PROFILE
# Make variable names are case-sensitive. A lower-case profile= would be ignored without a
# warning, and the app would use the local model.
ifneq ($(origin profile),undefined)
$(error Write PROFILE=$(profile) in capitals)
endif
MCP_PORT    := 8000
LLM_PORT    := 9000
RUN_DIR     := .run
# Seconds that make up waits for the model to load and the server to answer.
STARTUP_TIMEOUT ?= 1800
MODEL_URL   := http://localhost:$(LLM_PORT)/v1/models
DESK_URL    := http://localhost:$(MCP_PORT)
PROBE       := curl --connect-timeout 1 --max-time 2 -sf

.DEFAULT_GOAL := help
.PHONY: help up status down check-model model model-pull model-stop server chat inspect paths measure experiment compare pages release-check promise-check verify check audit fmt key-status key-set rotate-key scan-secrets chat-offline server-offline

help:
	@echo "Run: one terminal for each command. Ctrl+C stops it."
	@echo "  make model     terminal 1: the local model on :$(LLM_PORT) (Apple silicon Mac), text only"
	@echo "  make model TEXT_ONLY=   the same model with its image and audio encoders (multimodal path)"
	@echo "  make model-pull  once, first: download the model (about 5 GB); the only step where rapid-mlx uses the network"
	@echo "  make server    terminal 2: the pizza MCP server and the delivery desk on :$(MCP_PORT)"
	@echo "  make chat      terminal 3: the chat; /quit or Ctrl+C to leave; CATCH=off RECEIPT=on CONSENT=on as in make measure"
	@echo "  make server PROFILE=haiku, then make chat PROFILE=haiku"
	@echo "                 use a model profile from models.toml; no make model (SECURITY.md 2.3)"
	@echo "Or start the model and the server in the background"
	@echo "  make up        start both and wait until they answer; then run make chat"
	@echo "  make status    which model the chat will use, and what answers on each port"
	@echo "  make down      stop what make up started"
	@echo "  make model-stop  stop the model server, also one that $(MODEL_USER) started"
	@echo "Read the record of a chat"
	@echo "  make inspect   the steps of the newest chat where two layers disagree"
	@echo "  make inspect VERB=show   each step: what the model asked, what the host did, what changed"
	@echo "Measure many chats"
	@echo "  make measure   3 batches of 10 scripted chats with the model, then what was done of what was possible"
	@echo "  make measure SCENARIO=allergen   another customer: order (default), readme, change, allergen, total, approve"
	@echo "  make measure SCENARIO=wording/bbq-plain   one wish in several wordings: ls customers/wording"
	@echo "  make measure TEMPERATURE=1.0   one run at another temperature than the profile's"
	@echo "  make measure CATCH=off   without the host's checks; CATCH=claim: the claim check only (Chapter 4)"
	@echo "  make measure RECEIPT=on  the shop's receipt after each answer (Chapter 4)"
	@echo "  make measure CONSENT=on  the order lock: confirm_order needs the customer's yes, in code"
	@echo "  make measure RUN=.run/measure/<time>-<customer>   count a saved run again, no model needed"
	@echo "  make paths RUN=<run> TURN=2   the paths that one turn took through the chats of a saved run"
	@echo "Change one thing"
	@echo "  make experiment CONFIG=experiments/catch.toml   both sides of one change in one job, then compared"
	@echo "  make experiment RUN=.run/experiments/<job>   compare a saved job again, no model needed"
	@echo "  make compare BEFORE=<run> AFTER=<run>   two saved runs side by side; several runs a side: join with commas"
	@echo "                 also prints the changed lines of the prompt and each tool"
	@echo "  make pages     redraw the figures and write the numbers in the pages again, from resources/results"
	@echo "  make promise-check OLD=main   four customers on the old code and on yours: did a prompt or tool change break one?"
	@echo "  make release-check NEW=<version>   every customer page on the pinned rapid-mlx and on NEW, then compared"
	@echo "Check"
	@echo "  make verify    make check, then make audit"
	@echo "  make check     formatting, lint, types and offline tests (no network); names the findings"
	@echo "                 recorded before the prompt or a tool's text changed"
	@echo "  make audit     scan the locked dependencies for known vulnerabilities (OSV, needs network)"
	@echo "  make fmt       format code and fix lint"
	@echo "Keys"
	@echo "  make key-status        where the API key comes from and when it expires"
	@echo "  make key-set EXPIRES=YYYY-MM-DD     store a key in the macOS Keychain"
	@echo "  make rotate-key EXPIRES=YYYY-MM-DD  replace, verify, then revoke the old key"
	@echo "  make scan-secrets      scan the repo and its history for leaked keys (gitleaks)"
	@echo "Sandbox"
	@echo "  make server-offline | make chat-offline   macOS sandbox: loopback network only"

check-model:
	@[ -n "$(RAPID_MLX)" ] || { \
		echo "ERROR: rapid-mlx is not installed for $$(id -un), and there is no user $(MODEL_USER)." >&2; \
		echo "       On an Apple silicon Mac, run: uv tool install --python $(RAPID_MLX_PYTHON) rapid-mlx==$(RAPID_MLX_VERSION)   (or set it up in a second user: SECURITY.md 3.6)" >&2; \
		echo "       On other computers, rapid-mlx does not run. See the README: Linux or another model endpoint." >&2; exit 1; \
	}
	@actual="$$($(RAPID_MLX) --version 2>/dev/null)"; [ "$$actual" = "rapid-mlx $(RAPID_MLX_VERSION)" ] || { \
		echo "ERROR: this chapter needs rapid-mlx $(RAPID_MLX_VERSION); found '$${actual:-none}'." >&2; \
		echo "       Run: uv tool install --python $(RAPID_MLX_PYTHON) rapid-mlx==$(RAPID_MLX_VERSION)   (as $(MODEL_USER) if the model lives there)" >&2; exit 1; \
	}

# Runs in the foreground. When rapid-mlx lives in $(MODEL_USER), sudo asks for your password once.
model: check-model
	@$(RUN_AS) mkdir -p -m 700 $(MLX_RUN)
	@mkdir -p $(RUN_DIR); $(RECORD_PYTHON); $(RECORD_WEIGHTS)
	trap '$(FORGET_SERVER)' EXIT HUP INT TERM; $(RAPID_MLX) serve $(LLM_MODEL) --host 127.0.0.1 --port $(LLM_PORT) $(DISK_CACHES) $(TEXT_ONLY) $(MLX_ARGS)

# The one step with network: fetch the weights into the Hub cache, then exit. The offline
# switches are set to 0 because a shell profile may export them.
model-pull: check-model
	$(RUN_AS) $(MLX_ENV) HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 rapid-mlx pull $(LLM_MODEL)

model-stop:
	@# [r] keeps the pattern from matching this recipe's own shell.
	@pkill -f '[r]apid-mlx serve' 2>/dev/null \
		|| { [ -n "$(MODEL_USER)" ] && id "$(MODEL_USER)" >/dev/null 2>&1 && sudo -u $(MODEL_USER) pkill -f '[r]apid-mlx serve'; } \
		|| true
	@# Wait until the server and its sudo wrapper have exited, so that make up right after starts a new one.
	@for i in $$(seq 1 30); do pgrep -f '[r]apid-mlx serve' >/dev/null || break; sleep 1; done
	@! pgrep -f '[r]apid-mlx serve' >/dev/null || { echo "ERROR: the model server still runs after 30 seconds." >&2; exit 1; }
	@if [ -f $(RUN_DIR)/model.pid ]; then : > $(RUN_DIR)/model.pid; fi; $(FORGET_SERVER)
	@echo "model server stopped."

server:
	$(UV) run --locked python -m agent_observability.pizza.server

chat:
	$(UV) run --locked python -m agent_observability.agent.chat $(CATCH) $(RECEIPT) $(CONSENT)

# The newest record in $(RUN_DIR)/records, or RECORD=path. check also needs the model:
# it sends each recorded request again to compare token counts. VERB=same RECORD="<run
# folder> TURN STEP" groups the chats of one run by their request at that step.
VERB   ?= check
RECORD ?=

inspect:
	@$(UV) run --locked python -m agent_observability.evaluate.inspector $(VERB) $(RECORD)

# Without RUN: record CHATS chats in each of 3 batches in $(RUN_DIR)/measure/<time>-<customer>/ (needs
# the model, not the server: the tools run in the same process). TEMPERATURE replaces the
# profile's for one run. CATCH=off turns the host's checks off, CATCH=claim keeps only the claim
# check. RECEIPT=on adds the shop's receipt to each answer. CONSENT=on locks orders to the
# customer's yes in code, instead of the prompt's approval lines. With RUN: count that run again.
SCENARIO ?= order
CHATS    ?= 10
RUN      ?=
TEMPERATURE ?=
CATCH    ?= on
RECEIPT  ?= off
CONSENT  ?= off

measure:
	@$(UV) run --locked python -m agent_observability.evaluate.measure $(if $(RUN),read $(RUN),run $(SCENARIO) $(CHATS) $(CATCH) $(RECEIPT) $(CONSENT) $(TEMPERATURE))

# The paths of one turn through the chats of a saved run, no model needed. Several runs of one
# customer: join the folders with commas.
TURN ?= 1

paths:
	@$(UV) run --locked python -m agent_observability.evaluate.paths "$(RUN)" $(TURN)

# An experiment page: the same customers before and after one change, interleaved in one
# job in $(RUN_DIR)/experiments/<time>-<page>/, then compared (needs the model). The job's
# counts are saved there as result.json. With RUN: compare that saved job again.
CONFIG ?=
experiment:
	@$(UV) run --locked python -m agent_observability.evaluate.experiment $(or $(RUN),$(CONFIG))

# Two saved runs side by side, no model needed. BEFORE and AFTER: run folders, several
# a side joined by commas.
BEFORE ?=
AFTER  ?=
compare:
	@$(UV) run --locked python -m agent_observability.evaluate.compare $(BEFORE) $(AFTER)

# The figures and the marked numbers in the pages, built from resources/results (pages.py).
# No model needed. make check fails when a page shows something else.
pages:
	@$(UV) run --locked python -m agent_observability.evaluate.pages

# Before a rapid-mlx upgrade: every customer page (or PAGES) on the pin and on NEW, blocks
# A B B A, then compare per page (experiments/release-check.sh). Needs the model, not the
# server; installs NEW beside the pin once, the one step here besides model-pull with network.
NEW   ?=
PAGES ?=
release-check:
	@[ -n "$(NEW)" ] || { echo "usage: make release-check NEW=<rapid-mlx version> [PAGES=\"allergen order\"]" >&2; exit 2; }
	@RUN_AS="$(RUN_AS)" MLX_HOME="$(MLX_HOME)" PIN="$(RAPID_MLX_VERSION)" PIN_PYTHON="$(RAPID_MLX_PYTHON)" \
		sh experiments/release-check.sh $(NEW) $(PAGES)

# After a change to the prompt, a tool or the host: four customers (or PAGES) on OLD and on your
# commit, blocks A B B A, then compare per page; a page that reads worse is played again and
# must read worse twice to stop the check (experiments/promise-check.sh). Needs the model,
# not the server. CHATS here is per batch, 2 unless you set it; CONSENT is off unless you set it.
OLD ?=
promise-check:
	@[ -n "$(OLD)" ] || { echo "usage: make promise-check OLD=<commit> [PAGES=\"readme order\"]" >&2; exit 2; }
	@CHATS=$(if $(filter command line environment,$(origin CHATS)),$(CHATS)) \
		CONSENT=$(if $(filter command line environment,$(origin CONSENT)),$(CONSENT)) \
		sh experiments/promise-check.sh $(OLD) $(PAGES)

# make model and make server in the background, with logs and process IDs in $(RUN_DIR).
# A part that already answers is left as it is. After a wait that was too short,
# make up again continues the wait: it does not start a second model.
up:
	@mkdir -p $(RUN_DIR)
	@# A model that an earlier make up started and that has died leaves its record behind.
	@pid="$$(cat $(RUN_DIR)/model.pid 2>/dev/null)"; [ -z "$$pid" ] || kill -0 "$$pid" 2>/dev/null || $(FORGET_SERVER)
	@for part in model server; do \
		kill -0 "$$(cat $(RUN_DIR)/$$part.pid 2>/dev/null)" 2>/dev/null || : > $(RUN_DIR)/$$part.pid; \
	done
	@if [ "$(PROFILE)" != local ]; then :; \
	elif [ -s $(RUN_DIR)/model.pid ]; then \
		echo "-> the model from an earlier make up still runs"; \
	elif $(PROBE) $(MODEL_URL) >/dev/null; then \
		echo "-> a model already answers on :$(LLM_PORT). make up uses it and make down will not stop it."; \
	else \
		$(MAKE) --no-print-directory check-model || exit 1; \
		case "$(RAPID_MLX)" in sudo*) sudo -v || exit 1;; esac; \
		echo "-> starting the local model on :$(LLM_PORT)"; \
		$(RUN_AS) mkdir -p -m 700 $(MLX_RUN); \
		$(RECORD_PYTHON); $(RECORD_WEIGHTS); \
		($(DETACH) $(RAPID_MLX) serve $(LLM_MODEL) --host 127.0.0.1 --port $(LLM_PORT) $(DISK_CACHES) $(TEXT_ONLY) $(MLX_ARGS)) > $(RUN_DIR)/model.log 2>&1 & \
		echo $$! > $(RUN_DIR)/model.pid; \
	fi
	@if [ -s $(RUN_DIR)/server.pid ]; then \
		echo "-> the pizza server from an earlier make up still runs"; \
	elif $(PROBE) $(DESK_URL)/desk/snapshot >/dev/null; then \
		echo "-> a pizza server already answers on :$(MCP_PORT). It can run older code from another folder:"; \
		echo "   to test this folder, stop that server and run make up again."; \
	else \
		echo "-> starting the pizza server on :$(MCP_PORT)"; \
		($(DETACH) $(UV) run --locked python -m agent_observability.pizza.server) > $(RUN_DIR)/server.log 2>&1 & \
		echo $$! > $(RUN_DIR)/server.pid; \
	fi
	@if [ "$(PROFILE)" != local ]; then \
		echo "-> waiting for the pizza server. The $(PROFILE) model is hosted: nothing to start or download."; \
	elif [ -s $(RUN_DIR)/model.pid ]; then \
		echo "-> waiting for the model to load. To follow it: tail -f $(RUN_DIR)/model.log"; \
	else echo "-> waiting for the pizza server."; fi; \
	ready() { { [ "$(PROFILE)" != local ] || $(PROBE) $(MODEL_URL) >/dev/null; } \
		&& $(PROBE) $(DESK_URL)/desk/snapshot >/dev/null; }; \
	for i in $$(seq 1 $(STARTUP_TIMEOUT)); do \
		ready && break; \
		for part in model server; do \
			pid="$$(cat $(RUN_DIR)/$$part.pid 2>/dev/null)"; \
			if [ -n "$$pid" ] && ! kill -0 "$$pid" 2>/dev/null; then \
				echo; echo "ERROR: the $$part stopped while it started. The end of $(RUN_DIR)/$$part.log:" >&2; \
				tail -n 5 $(RUN_DIR)/$$part.log >&2; exit 1; \
			fi; \
		done; \
		printf .; sleep 1; \
	done; echo; \
	ready || { echo "ERROR: not ready after $(STARTUP_TIMEOUT) seconds. What was started still runs: look at $(RUN_DIR)/*.log," >&2; \
		echo "       then run make up again to wait longer, or make down to stop." >&2; exit 1; }
	@$(MAKE) --no-print-directory status

# The first line is the model that make chat will use with this PROFILE.
status:
	@$(UV) run --locked python -c 'from agent_observability.settings.config import describe_model; print(describe_model())'
	@served="$$($(PROBE) $(MODEL_URL) | grep -o '"id": *"[^"]*"' | head -n 1 | cut -d'"' -f4)"; \
		echo "  :$(LLM_PORT)  local model  $${served:-down}"
	@if $(PROBE) $(DESK_URL)/desk/snapshot >/dev/null; then echo "  :$(MCP_PORT)  pizza server UP, delivery desk at $(DESK_URL)"; \
		else echo "  :$(MCP_PORT)  pizza server down"; fi

# Stops only what make up started. A model that another terminal started stays.
# When the model runs as $(MODEL_USER), stopping it asks for your password.
down:
	@started=; [ -s $(RUN_DIR)/model.pid ] && started=yes; \
	for file in $(RUN_DIR)/model.pid $(RUN_DIR)/server.pid; do \
		[ -s "$$file" ] && kill "$$(cat "$$file")" 2>/dev/null; : > "$$file"; \
	done; [ -z "$$started" ] || $(FORGET_SERVER); sleep 1; \
	if ! $(PROBE) $(MODEL_URL) >/dev/null; then echo "stopped."; \
	elif [ -n "$$started" ]; then \
		$(MAKE) --no-print-directory model-stop; \
	else echo "A model that make up did not start still answers on :$(LLM_PORT). To stop it, run: make model-stop"; fi

verify: check audit

check:
	$(UV) run --locked ruff format --check src/ tests/
	$(UV) run --locked ruff check src/ tests/
	$(UV) run --locked mypy src/
	@# Before the tests, so it prints when they fail too. It stops nothing: a new sentence in
	@# the prompt should not wait for hours of model runs.
	@$(UV) run --locked python -m agent_observability.evaluate.pages findings
	$(UV) run --locked pytest

# Known vulnerabilities in uv.lock (dev tools too), from the OSV database. Needs network,
# so it is not part of check or the offline targets. Accept a finding only with a reason:
# make audit AUDIT_ARGS="--ignore-until-fixed GHSA-xxxx-xxxx-xxxx"
AUDIT_ARGS ?=

audit:
	@$(UV) audit --help >/dev/null 2>&1 || { echo "ERROR: this uv has no audit command. Run: uv self update" >&2; exit 1; }
	$(UV) audit --locked --preview-features audit-command $(AUDIT_ARGS)

fmt:
	$(UV) run --locked ruff format src/ tests/
	$(UV) run --locked ruff check --fix src/ tests/

# Keys: macOS Keychain with an expiry date; see SECURITY.md.
key-status:
	@$(UV) run --locked python -m agent_observability.settings.keys status

key-set:
	@[ -n "$(EXPIRES)" ] || { echo "usage: make key-set EXPIRES=YYYY-MM-DD" >&2; exit 2; }
	@$(UV) run --locked python -m agent_observability.settings.keys set --expires $(EXPIRES)

rotate-key:
	@[ -n "$(EXPIRES)" ] || { echo "usage: make rotate-key EXPIRES=YYYY-MM-DD" >&2; exit 2; }
	@$(UV) run --locked python -m agent_observability.settings.keys rotate --expires $(EXPIRES)

scan-secrets:
	@command -v gitleaks >/dev/null || { echo "install gitleaks first: brew install gitleaks" >&2; exit 1; }
	gitleaks git --redact --no-banner .

# Default-deny egress on macOS: run against a local model with no route off the machine.
SANDBOX = sandbox-exec -f security/loopback-only.sb -D HOME="$$HOME" -D PROJECT="$(CURDIR)" \
	-D UV_CACHE="$$($(UV) cache dir)"

server-offline:
	@[ "$$(uname -s)" = Darwin ] || { echo "sandbox-exec is macOS only." >&2; exit 1; }
	$(SANDBOX) $(UV) run --locked --offline python -m agent_observability.pizza.server

chat-offline:
	@[ "$$(uname -s)" = Darwin ] || { echo "sandbox-exec is macOS only." >&2; exit 1; }
	$(SANDBOX) $(UV) run --locked --offline python -m agent_observability.agent.chat $(CATCH) $(RECEIPT) $(CONSENT)
