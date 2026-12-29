#!/usr/bin/env bash
# npm run party：这台笔电开 Wi-Fi 热点，大家连上来玩，不用外网。
# 开热点、放行防火墙、跑 tools/party.mjs；Ctrl+C 后关热点、撤掉防火墙规则、连回原来的 Wi-Fi。
# 热点开着的时候笔电一般没有外网。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CON=jinmingchi-party SSID=JinMingChi IP=10.42.0.1 NET=10.42.0.0/24

command -v dnsmasq >/dev/null || { echo "热点要用 dnsmasq 给手机分 IP，先装一次（要有网）：  sudo pacman -S dnsmasq"; exit 1; }
IF=$(nmcli -t -f DEVICE,TYPE device | awk -F: '$2 == "wifi" { print $1; exit }')
[ -n "$IF" ] || { echo "没找到 Wi-Fi 网卡"; exit 1; }
PREV=$(nmcli -g GENERAL.CONNECTION device show "$IF")
[ "$PREV" = "$CON" ] && PREV=""

dir="$HOME/.cache/jinmingchi-party"; mkdir -p "$dir"; chmod 700 "$dir"
[ -s "$dir/wifi-password" ] || printf 'dragon%04d' $((RANDOM % 10000)) > "$dir/wifi-password"
PASS=$(cat "$dir/wifi-password")

echo "改防火墙要 sudo："
sudo -v
( while sleep 50; do sudo -n -v 2>/dev/null || exit; done ) & KEEP=$!   # 玩久了，收尾时也不用再输密码

RULES=(
  "allow in on $IF to any port 67 proto udp"
  "allow in on $IF from $NET to any port 53"
  "allow in on $IF from $NET to $IP port 8443 proto tcp"
)
cleanup() {
  trap '' INT TERM HUP; set +e
  echo; echo "收尾：关热点、撤防火墙规则…"
  nmcli connection down "$CON" >/dev/null 2>&1
  nmcli connection delete "$CON" >/dev/null 2>&1
  for r in "${RULES[@]}"; do sudo ufw delete $r >/dev/null; done
  kill "$KEEP" 2>/dev/null
  [ -n "$PREV" ] && { echo "连回 $PREV"; nmcli connection up "$PREV" >/dev/null || echo "没连回去，请手动选 Wi-Fi"; }
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP

for r in "${RULES[@]}"; do sudo ufw $r >/dev/null; done
nmcli connection delete "$CON" >/dev/null 2>&1 || true
nmcli connection add type wifi ifname "$IF" con-name "$CON" autoconnect no ssid "$SSID" \
  802-11-wireless.mode ap 802-11-wireless.band bg \
  wifi-sec.key-mgmt wpa-psk wifi-sec.proto rsn wifi-sec.psk "$PASS" \
  ipv4.method shared ipv4.addresses "$IP/24" ipv6.method disabled >/dev/null
nmcli connection up "$CON" >/dev/null
echo "热点已开：$SSID   密码：$PASS"

PARTY_IP=$IP PARTY_WIFI="$SSID:$PASS" node "$ROOT/tools/party.mjs"
