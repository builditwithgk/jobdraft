#!/bin/sh
# jobdraft installer for macOS and Linux. Read it before running it; it is short.
#
#   curl -LsSf https://github.com/builditwithgk/jobdraft/releases/latest/download/install.sh | sh
#
# It installs uv (if missing) and jobdraft (uv fetches Python if needed).
#   On a computer with a screen: adds a shortcut and starts the app.
#   On a Linux server:           sets up a background service with a password.
# Run it again to update. Your data in ~/.jobdraft is kept.
#
# Choose yourself:  ... | sh -s -- --server     or     --desktop
# Optional environment variables: JOBDRAFT_VERSION, JOBDRAFT_PACKAGE,
# JOBDRAFT_PORT (default 8420), JOBDRAFT_NO_START=1.

set -eu

say() { printf '== %s\n' "$*"; }
fail() { printf 'jobdraft install: %s\n' "$*" >&2; exit 1; }

find_uv() {
    if command -v uv >/dev/null 2>&1; then
        command -v uv
    elif [ -x "$HOME/.local/bin/uv" ]; then
        printf '%s\n' "$HOME/.local/bin/uv"
    fi
}

install_service() {
    app=$1
    port=$2
    if [ ! -d /run/systemd/system ] || ! command -v systemctl >/dev/null 2>&1; then
        say "No systemd here. Start the server yourself with:  $app serve --server"
        return 0
    fi
    "$app" password --if-missing

    if [ "$(id -u)" -eq 0 ]; then
        unit=/etc/systemd/system/jobdraft.service
        target=multi-user.target
        say "Installing a system service. It runs as root; a normal user account is safer."
    else
        unit="$HOME/.config/systemd/user/jobdraft.service"
        target=default.target
        mkdir -p "$(dirname "$unit")"
    fi
    cat >"$unit" <<UNIT
[Unit]
Description=jobdraft
After=network-online.target

[Service]
Environment="HOME=$HOME"
ExecStart="$app" serve --server --port $port
Restart=on-failure
NoNewPrivileges=true

[Install]
WantedBy=$target
UNIT

    if [ "$(id -u)" -eq 0 ]; then
        systemctl daemon-reload
        systemctl enable jobdraft
        systemctl restart jobdraft
    else
        if ! systemctl --user daemon-reload 2>/dev/null; then
            say "Could not reach your user service manager (log in directly, not through su)."
            say "Or start the server yourself with:  $app serve --server"
            return 0
        fi
        systemctl --user enable jobdraft
        systemctl --user restart jobdraft
        # Keeps the service running after you log out.
        loginctl enable-linger "$(id -un)" 2>/dev/null ||
            sudo loginctl enable-linger "$(id -un)" ||
            say "Run 'sudo loginctl enable-linger $(id -un)' so it keeps running after you log out."
    fi
    say "jobdraft is running on this server, port $port, for this machine only. It starts again after a reboot."
    if [ "$(id -u)" -eq 0 ]; then ctl="systemctl"; else ctl="systemctl --user"; fi
    printf 'Stop: %s stop jobdraft   Start: %s start jobdraft   Status: %s status jobdraft
' "$ctl" "$ctl" "$ctl"
    printf 'New password: %s password

' "$app"
    printf 'From your own computer:\n\n    ssh -L %s:127.0.0.1:%s %s@your-server\n\nthen open http://localhost:%s and sign in.\n' \
        "$port" "$port" "$(id -un)" "$port"
}

install_desktop() {
    app=$1
    port=$2
    if [ "$(uname -s)" = Darwin ]; then
        mkdir -p "$HOME/Applications"
        shortcut="$HOME/Applications/jobdraft.command"
        printf '#!/bin/sh\nexec "%s"\n' "$app" >"$shortcut"
        chmod +x "$shortcut"
    else
        mkdir -p "$HOME/.local/share/applications"
        shortcut="$HOME/.local/share/applications/jobdraft.desktop"
        printf '[Desktop Entry]\nType=Application\nName=jobdraft\nExec="%s"\nTerminal=true\nCategories=Office;\n' \
            "$app" >"$shortcut"
    fi
    say "Added a shortcut: $shortcut"
    printf '
Every day: open the shortcut above, or type  jobdraft  in a terminal.
'
    printf 'To stop it, close its window or press Ctrl+C. Your work is saved as you go.

'
    if [ "${JOBDRAFT_NO_START:-}" = 1 ]; then
        say "Installed. Start it with: $app"
    else
        say "Starting jobdraft. It opens in your browser. Press Ctrl+C here to stop it."
        exec "$app" --port "$port" </dev/null
    fi
}

main() {
    mode=""
    for arg in "$@"; do
        case $arg in
            --server) mode=server ;;
            --desktop) mode=desktop ;;
            *) fail "unknown option: $arg" ;;
        esac
    done
    if [ -z "$mode" ]; then
        mode=desktop
        if [ "$(uname -s)" = Linux ] && [ -z "${DISPLAY:-}" ] && [ -z "${WAYLAND_DISPLAY:-}" ]; then
            mode=server
        fi
    fi
    port=${JOBDRAFT_PORT:-8420}
    case $port in *[!0-9]* | "") fail "JOBDRAFT_PORT must be a number" ;; esac

    uv=$(find_uv)
    if [ -z "$uv" ]; then
        say "Installing uv (from astral.sh)"
        if command -v curl >/dev/null 2>&1; then
            curl -LsSf https://astral.sh/uv/install.sh | sh
        elif command -v wget >/dev/null 2>&1; then
            wget -qO- https://astral.sh/uv/install.sh | sh
        else
            fail "curl or wget is needed"
        fi
        uv=$(find_uv)
        [ -n "$uv" ] || fail "uv could not be installed. See https://docs.astral.sh/uv/"
    fi

    package=jobdraft
    if [ -n "${JOBDRAFT_VERSION:-}" ]; then package="jobdraft==$JOBDRAFT_VERSION"; fi
    package=${JOBDRAFT_PACKAGE:-$package}

    say "Installing jobdraft"
    "$uv" tool install --force --upgrade "$package"
    app="$("$uv" tool dir --bin)/jobdraft"
    [ -x "$app" ] || fail "jobdraft was installed but $app was not found"
    "$uv" tool update-shell >/dev/null 2>&1 || say "Add $(dirname "$app") to your PATH to type 'jobdraft'."

    say "Setting up for a $mode"
    if [ "$mode" = server ]; then
        install_service "$app" "$port"
    else
        install_desktop "$app" "$port"
    fi
}

# Everything is inside functions, so a half-downloaded script does nothing.
main "$@"
