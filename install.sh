#!/bin/sh
# Install the Gen0Sec skills for Claude Code.
#   curl -fsSL https://raw.githubusercontent.com/gen0sec/skills/main/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/gen0sec/skills/main/install.sh | sh -s -- --no-mcp
set -eu

REPO="gen0sec/skills"
MARKETPLACE="gen0sec-skills"
PLUGIN="gen0sec"
MCP_NAME="gen0sec"
MCP_URL="https://mcp.gen0sec.com/mcp"
TARBALL_URL="https://github.com/$REPO/archive/refs/heads/main.tar.gz"
CLAUDE_INSTALL_URL="https://claude.com/product/claude-code"

usage() {
    cat <<'EOF'
Usage: install.sh [--no-mcp] [--no-skill] [--scope user|project] [--dry-run] [--force]

Install the Gen0Sec plugin (its skills) and connect the Gen0Sec MCP server in Claude Code.

  --no-mcp       do not run `claude mcp add` (the plugin still bundles the server)
  --no-skill     do not install the plugin; only connect the MCP server
  --scope S      user (default) or project
  --dry-run      print the commands and change nothing
  --force        let the copy fallback overwrite a different installed skill
  -h, --help     show this help

The Management API key is read from GEN0SEC_API_KEY only. This script never
asks for it, stores it or prints it.
EOF
}

die_usage() {
    printf 'install.sh: %s\n' "$1" >&2
    usage >&2
    exit 2
}

say() { printf '%s\n' "$*"; }
err() { printf 'install.sh: %s\n' "$*" >&2; }

# run CMD...: print it, and run it unless --dry-run.
run() {
    if [ "$DRY_RUN" = 1 ]; then
        say "would run: $*"
    else
        say "+ $*"
        "$@"
    fi
}

next_steps() {
    cat <<'EOF'

Next steps:
  1. Set GEN0SEC_API_KEY in your shell profile (for example ~/.zshrc), then
     restart your shell and Claude Code. Never paste the key into a chat.
  2. In Claude Code, run /mcp and sign in to the "gen0sec" server.
EOF
}

# copy_skill: fallback for a machine with no `claude` CLI. Copies every skill
# of the plugin.
copy_skill() {
    if [ "$SCOPE" = project ]; then
        dest_root="$PWD/.claude/skills"
    else
        dest_root="${HOME:?HOME is not set}/.claude/skills"
    fi
    src="${GEN0SEC_SKILLS_TARBALL:-$TARBALL_URL}"

    if [ "$DRY_RUN" = 1 ]; then
        say "would run: download $src and copy its skills/* to $dest_root"
        return 0
    fi

    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT INT TERM
    case "$src" in
        https://*)
            if command -v curl >/dev/null 2>&1; then
                curl -fsSL "$src" -o "$work/repo.tar.gz"
            elif command -v wget >/dev/null 2>&1; then
                wget -q -O "$work/repo.tar.gz" "$src"
            else
                err "need curl or wget to download $src"
                return 1
            fi
            ;;
        *)
            cp "${src#file://}" "$work/repo.tar.gz"
            ;;
    esac
    mkdir "$work/x"
    tar -xzf "$work/repo.tar.gz" -C "$work/x"
    root=$(find "$work/x" -mindepth 2 -maxdepth 2 -type d -name skills -print | head -n 1)
    found=0
    if [ -n "$root" ]; then
        for from in "$root"/*/; do
            [ -f "${from}SKILL.md" ] && found=1
        done
    fi
    if [ "$found" = 0 ]; then
        err "the archive does not contain any skill under skills/"
        return 1
    fi

    # Check every skill first, so a refusal leaves nothing half copied.
    for from in "$root"/*/; do
        [ -f "${from}SKILL.md" ] || continue
        dest="$dest_root/$(basename "$from")"
        if [ -e "$dest" ] && [ "$FORCE" != 1 ] && ! diff -r "$from" "$dest" >/dev/null 2>&1; then
            err "$dest exists and differs; rerun with --force to overwrite it"
            return 1
        fi
    done
    for from in "$root"/*/; do
        [ -f "${from}SKILL.md" ] || continue
        dest="$dest_root/$(basename "$from")"
        if [ -e "$dest" ]; then
            if diff -r "$from" "$dest" >/dev/null 2>&1; then
                say "The skill at $dest is up to date."
                continue
            fi
            rm -rf "$dest"
        fi
        mkdir -p "$dest_root"
        cp -R "${from%/}" "$dest"
        say "Copied the skill to $dest"
    done
}

main() {
    DRY_RUN=0
    FORCE=0
    WANT_MCP=1
    WANT_SKILL=1
    SCOPE=user

    while [ $# -gt 0 ]; do
        case "$1" in
            --no-mcp) WANT_MCP=0 ;;
            --no-skill) WANT_SKILL=0 ;;
            --dry-run) DRY_RUN=1 ;;
            --force) FORCE=1 ;;
            --scope)
                [ $# -ge 2 ] || die_usage "--scope needs a value"
                SCOPE=$2
                shift
                ;;
            --scope=*) SCOPE=${1#--scope=} ;;
            -h | --help)
                usage
                exit 0
                ;;
            *) die_usage "unknown option: $1" ;;
        esac
        shift
    done
    case "$SCOPE" in
        user | project) ;;
        *) die_usage "--scope must be user or project, not $SCOPE" ;;
    esac

    if [ "$WANT_SKILL" = 0 ] && [ "$WANT_MCP" = 0 ]; then
        say "Nothing to install."
        exit 0
    fi

    if ! command -v claude >/dev/null 2>&1; then
        err "the claude CLI is not on PATH."
        err "Install Claude Code first: $CLAUDE_INSTALL_URL"
        if [ "$WANT_SKILL" = 0 ]; then
            exit 1
        fi
        err "Copying the skill instead; the MCP server needs the claude CLI."
        copy_skill
        next_steps
        say "  3. After you install Claude Code, run this script again to connect the MCP server."
        exit 0
    fi

    if [ "$WANT_SKILL" = 1 ]; then
        # The plugin declares the MCP server in its .mcp.json, so installing it
        # connects the server. `claude mcp add` would make a second one.
        run claude plugin marketplace add "$REPO" --scope "$SCOPE"
        # `add` does not refetch a marketplace the machine already knows.
        run claude plugin marketplace update "$MARKETPLACE"
        run claude plugin install "$PLUGIN@$MARKETPLACE" --scope "$SCOPE"
        if [ "$WANT_MCP" = 0 ]; then
            say "The plugin bundles the Gen0Sec MCP server. To keep it off, toggle it off in /mcp."
        fi
    else
        if [ "$DRY_RUN" = 0 ] && claude mcp get "$MCP_NAME" >/dev/null 2>&1; then
            say "The MCP server \"$MCP_NAME\" is already configured."
        else
            run claude mcp add --transport http --scope "$SCOPE" "$MCP_NAME" "$MCP_URL"
        fi
    fi

    if [ "$DRY_RUN" = 0 ]; then
        next_steps
    fi
}

main "$@"
