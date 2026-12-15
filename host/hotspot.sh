#!/bin/bash
# The host Pi's own Wi-Fi network (the "hotspot" the arcades join).
#
#   bash hotspot.sh make    makes it (setup_host.sh does this)
#   bash hotspot.sh check   run.sh does this every time the host starts: if the
#                           name or password in network.conf changed (or the Pi
#                           still has the network from before the arcade was
#                           renamed), it makes the network again. So after an
#                           update you never have to run setup_host.sh again.
# Needs NetworkManager (Raspberry Pi OS Bookworm or newer).
DIR="$(cd "$(dirname "$0")" && pwd)"
CON="ict-academie-arcade-hotspot"
OLD="nova-arcade-hotspot"                # the name from before the rename
# shellcheck source=network.conf
. "$DIR/network.conf"

make_hotspot() {
    sudo raspi-config nonint do_wifi_country "$ARCADE_COUNTRY" 2>/dev/null || true
    sudo rfkill unblock wifi 2>/dev/null || true
    # the host makes the network, it must never join it as a normal arcade
    sudo nmcli connection delete ict-academie-arcade >/dev/null 2>&1 || true
    sudo nmcli connection delete nova-arcade >/dev/null 2>&1 || true
    sudo nmcli connection delete "$OLD" >/dev/null 2>&1 || true
    sudo nmcli connection delete "$CON" >/dev/null 2>&1 || true
    sudo nmcli connection add type wifi ifname wlan0 con-name "$CON" ssid "$ARCADE_SSID" \
        connection.autoconnect yes connection.autoconnect-priority 100 \
        802-11-wireless.mode ap 802-11-wireless.band bg \
        802-11-wireless.channel "$ARCADE_CHANNEL" \
        ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method ignore \
        wifi-sec.key-mgmt wpa-psk wifi-sec.proto rsn \
        wifi-sec.pairwise ccmp wifi-sec.group ccmp \
        wifi-sec.psk "$ARCADE_PASSWORD" >/dev/null &&
    sudo nmcli connection up "$CON" >/dev/null
}

check_hotspot() {
    command -v nmcli >/dev/null 2>&1 || exit 0
    sudo -n true 2>/dev/null || { echo "Host Wi-Fi: no sudo - not checked."; exit 0; }
    local have
    have="$(nmcli -t -f NAME connection show 2>/dev/null)"
    if echo "$have" | grep -qx "$CON"; then
        # made before: still the right name and password?
        if [ "$(nmcli -g 802-11-wireless.ssid connection show "$CON" 2>/dev/null)" = "$ARCADE_SSID" ] &&
           [ "$(sudo -n nmcli -s -g 802-11-wireless-security.psk connection show "$CON" 2>/dev/null)" = "$ARCADE_PASSWORD" ]; then
            echo "Host Wi-Fi: $ARCADE_SSID is up to date."
            exit 0
        fi
    elif ! echo "$have" | grep -qx "$OLD"; then
        exit 0                           # this host has no arcade Wi-Fi: leave it like that
    fi
    echo "Host Wi-Fi: network.conf changed - making $ARCADE_SSID again..."
    if make_hotspot; then
        echo "Host Wi-Fi: $ARCADE_SSID is on."
    else
        echo "Host Wi-Fi: could not make $ARCADE_SSID."
    fi
}

case "$1" in
    make) make_hotspot ;;
    check) check_hotspot ;;
    *) echo "use: bash hotspot.sh make|check"; exit 1 ;;
esac
