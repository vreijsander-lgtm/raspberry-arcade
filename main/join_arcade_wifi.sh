#!/bin/bash
# Makes this arcade Pi join the arcade's own Wi-Fi (made by the host Pi) by
# itself. run.sh calls this every time the arcade starts, and while the arcade
# runs, arcade_wifi.py calls it every 45 s (and when you open JOIN A GAME), so a
# host that is switched on later is joined too. You never have to do anything:
# no picking the network or typing Wi-Fi passwords on the Pi.
#
# - Saves the network from ../host/network.conf (again only if it changed).
# - Is the arcade Wi-Fi around and are we not on it yet? Then it switches to it.
# - Not around (no host Pi switched on)? Then the Pi stays on its normal network.
# Switch it off for this Pi with  "arcade_wifi": false  in config.json.
# Needs NetworkManager (Raspberry Pi OS Bookworm or newer).

cd "$(dirname "$0")" || exit 0
CONF="../host/network.conf"
CON="ict-academie-arcade"               # the name of the saved network on this Pi
[ -f "$CONF" ] || exit 0

if [ -f config.json ] && python3 -c 'import json, sys
sys.exit(0 if json.load(open("config.json")).get("arcade_wifi", True) is False else 1)' 2>/dev/null; then
    echo "Arcade Wi-Fi: off (\"arcade_wifi\": false in config.json)."
    exit 0
fi
if ! command -v nmcli >/dev/null 2>&1; then
    echo "Arcade Wi-Fi: NetworkManager not found - skipped."
    exit 0
fi

# shellcheck source=../host/network.conf
. "$CONF"
if [ -z "$ARCADE_SSID" ] || [ ${#ARCADE_PASSWORD} -lt 8 ]; then
    echo "Arcade Wi-Fi: network.conf needs ARCADE_SSID and a password of 8+ characters."
    exit 0
fi

# changing network settings: allowed for the desktop user, or else via sudo
NM="nmcli"
if ! nmcli general permissions 2>/dev/null | grep -q "settings.modify.system.*yes"; then
    if sudo -n true 2>/dev/null; then NM="sudo -n nmcli"; else
        echo "Arcade Wi-Fi: no permission to change network settings - skipped."
        exit 0
    fi
fi

# 1) save the network (only when it's new or network.conf changed)
STAMP="$HOME/.cache/ict-academie-arcade-wifi"
WANT="$(cat "$CONF" | sha1sum | cut -d' ' -f1)"
if [ "$(cat "$STAMP" 2>/dev/null)" != "$WANT" ] \
        || ! nmcli -t -f NAME connection show 2>/dev/null | grep -qx "$CON"; then
    $NM connection delete "$CON" >/dev/null 2>&1
    $NM connection delete nova-arcade >/dev/null 2>&1    # the name from before the rename
    if $NM connection add type wifi con-name "$CON" ssid "$ARCADE_SSID" \
            wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$ARCADE_PASSWORD" \
            connection.autoconnect yes connection.autoconnect-priority 50 >/dev/null; then
        mkdir -p "$(dirname "$STAMP")"
        echo "$WANT" > "$STAMP"
        echo "Arcade Wi-Fi: saved network $ARCADE_SSID."
    else
        echo "Arcade Wi-Fi: could not save the network."
        exit 0
    fi
fi

# 2) the arcade Wi-Fi is here and we're not on it: switch to it
# (A host that was set up before the arcade was renamed still makes the old
#  network NOVA-ARCADE until it gets the update: then we join that one.)
OLD_SSID="NOVA-ARCADE"
OLD_PASSWORD="nova-arcade-play"
OLD_CON="nova-arcade"
ACTIVE="$(nmcli -t -f NAME connection show --active 2>/dev/null)"
if echo "$ACTIVE" | grep -qx "$CON"; then
    echo "Arcade Wi-Fi: connected to $ARCADE_SSID."
    exit 0
fi
AROUND="$(timeout 15 nmcli -t -f SSID device wifi list --rescan yes 2>/dev/null)"
if echo "$AROUND" | grep -qxF "$ARCADE_SSID"; then
    echo "Arcade Wi-Fi: $ARCADE_SSID found - joining..."
    if timeout 30 $NM connection up "$CON" >/dev/null 2>&1; then
        echo "Arcade Wi-Fi: connected to $ARCADE_SSID."
    else
        echo "Arcade Wi-Fi: could not join $ARCADE_SSID (wrong password in network.conf?)."
    fi
elif echo "$ACTIVE" | grep -qx "$OLD_CON"; then
    echo "Arcade Wi-Fi: connected to $OLD_SSID (old host - update it to get $ARCADE_SSID)."
elif echo "$AROUND" | grep -qxF "$OLD_SSID"; then
    echo "Arcade Wi-Fi: old host network $OLD_SSID found - joining..."
    $NM connection delete "$OLD_CON" >/dev/null 2>&1
    if timeout 30 $NM device wifi connect "$OLD_SSID" password "$OLD_PASSWORD" \
            name "$OLD_CON" >/dev/null 2>&1; then
        $NM connection modify "$OLD_CON" connection.autoconnect-priority 40 >/dev/null 2>&1
        echo "Arcade Wi-Fi: connected to $OLD_SSID."
    else
        echo "Arcade Wi-Fi: could not join $OLD_SSID."
    fi
else
    echo "Arcade Wi-Fi: $ARCADE_SSID not around (host Pi off?) - staying on this network."
fi
exit 0
