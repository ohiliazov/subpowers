# Source from a private interactive Bash or Zsh terminal.
_garmin_session_key() {
    case $- in
        *x*|*v*) printf '%s\n' 'Disable tracing and verbose mode before setup.' >&2; return 1 ;;
    esac
    if [ ! -t 0 ] || [ ! -t 2 ]; then
        printf '%s\n' 'Setup requires a private terminal.' >&2
        return 1
    fi
    if [ -n "${GARMIN_PERSONAL_API_KEY:-}" ]; then
        printf '%s\n' 'Key already set. Unset it first to replace it.' >&2
        return 1
    fi
    local candidate
    printf '%s' 'Paste your Garmin personal key and press Enter. Nothing will appear as you type: ' >&2
    if ! IFS= read -rs candidate; then
        printf '\nSetup cancelled.\n' >&2
        return 1
    fi
    printf '\n' >&2
    case "$candidate" in
        ''|*[![:graph:]]*) printf '%s\n' 'That key is empty or contains spaces. Copy the full key and try again.' >&2; return 1 ;;
    esac
    if [ "${#candidate}" -gt 4096 ]; then
        printf '%s\n' 'Invalid key length.' >&2
        return 1
    fi
    export GARMIN_PERSONAL_API_KEY="$candidate"
}
if _garmin_session_key; then
    unset -f _garmin_session_key
else
    unset -f _garmin_session_key
    return 1
fi
