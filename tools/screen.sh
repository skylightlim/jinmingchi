#!/usr/bin/env bash
# 大屏：永远用 Zen 浏览器、在独显（NVIDIA GTX 1650）上开，WebGPU 打开。单独的配置目录，不碰你平时的 Zen。
#   - Zen（Firefox 内核）在 Linux 上默认不开 WebGPU：配置目录里写 user.js 打开它，顺便允许自动播放声音、跳过欢迎页；
#   - 双显卡笔电默认用集显：用 PRIME 环境变量选 NVIDIA 的 GL / EGL，Vulkan（WebGPU 走它）只给它看 NVIDIA 的驱动；
#   - 走 XWayland：Zen 原生 Wayland + NVIDIA 下，WebGPU 画带深度缓冲的东西一秒内就崩（内核日志 NVRM Xid 69，设备丢失），XWayland 没这个问题。
#     XWayland 窗口不会自己按显示器缩放，像素比按 Hyprland 当前显示器的 scale 写进 user.js；
#   - 先关掉上一次开的大屏窗口（同一个配置目录只能有一个 Zen）；
#   - 本机地址没开服务器就顺手开一个（和 npm start 一样：python3 -m http.server，关窗口不关它）；
#   - 开好后看 nvidia-smi 里有没有这个 Zen，打印用的是哪块显卡。
# 用法：npm run screen            打开 http://<本机局域网IP>:8080/（手机扫码要用这个 IP，localhost 在手机上指手机自己）
#      npm run screen -- 网址      打开别的地址（比如线上版）
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LAN_IP=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.*src \([0-9.]*\).*/\1/p')
URL="${1:-http://${LAN_IP:-127.0.0.1}:8080/}"; shift || true
PROFILE="${XDG_CACHE_HOME:-$HOME/.cache}/jinmingchi-zen"; mkdir -p "$PROFILE"
up() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

BROWSER=$(command -v zen-browser || command -v zen) || { echo "没找到 Zen 浏览器（zen-browser）"; exit 1; }
ICD=$(ls /usr/share/vulkan/icd.d/nvidia_icd*.json 2>/dev/null | head -1)
if [ -z "$ICD" ] || ! nvidia-smi -L >/dev/null 2>&1; then echo "独显用不了（nvidia-smi 或 NVIDIA 的 Vulkan 驱动不在），大屏不开"; exit 1; fi

# Zen 会把多种 NVIDIA 卡的 WebGL 名称归为 GTX 980。仅本机游戏启动时，
# 在大屏专用配置中允许读取驱动的型号。启动外部网址时恢复名称保护。
LOCAL_PORT=
SANITIZE_RENDERER=true
if [[ "$URL" =~ ^http://([^/:]+):([0-9]+)/ ]] &&
   [[ "${BASH_REMATCH[1]}" == localhost || "${BASH_REMATCH[1]}" == 127.0.0.1 || "${BASH_REMATCH[1]}" == "$LAN_IP" ]]; then
  LOCAL_PORT=${BASH_REMATCH[2]}
  SANITIZE_RENDERER=false
fi
if [[ -n "$LOCAL_PORT" ]] && ! up "$LOCAL_PORT"; then
  echo "开本机服务器 $URL（要关：pkill -f \"http.server $LOCAL_PORT\"）"
  (cd "$ROOT" && nohup python3 -m http.server "$LOCAL_PORT" >"$PROFILE/server.log" 2>&1 &)
  for _ in $(seq 50); do up "$LOCAL_PORT" && break; sleep 0.1; done
fi

SCALE=$(hyprctl monitors -j 2>/dev/null | jq -r 'map(select(.focused))[0].scale // empty' 2>/dev/null)
cat > "$PROFILE/user.js" <<JS
user_pref("layout.css.devPixelsPerPx", "${SCALE:--1}");
user_pref("dom.webgpu.enabled", true);
user_pref("gfx.webgpu.ignore-blocklist", true);
user_pref("webgl.force-enabled", true);
user_pref("webgl.sanitize-unmasked-renderer", $SANITIZE_RENDERER);
user_pref("media.autoplay.default", 0);
user_pref("privacy.resistFingerprinting", false);
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("zen.welcome-screen.seen", true);
user_pref("browser.startup.page", 0);
user_pref("browser.sessionstore.resume_from_crash", false);
user_pref("datareporting.policy.dataSubmissionEnabled", false);
JS

export MOZ_ENABLE_WAYLAND=0 GDK_BACKEND=x11 __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia __VK_LAYER_NV_optimus=NVIDIA_only \
       VK_DRIVER_FILES="$ICD" VK_ICD_FILENAMES="$ICD"

mine() { pgrep -f -- "--profile $PROFILE( |$)"; }
if mine >/dev/null; then   # 旧窗口关掉重开，保证带着上面的环境变量
  kill $(mine) 2>/dev/null
  for _ in $(seq 50); do mine >/dev/null || break; sleep 0.1; done
fi

"$BROWSER" --no-remote --profile "$PROFILE" --new-window "$URL" "$@" &
PID=$!

# 只认本次启动的 Zen 及其子进程。用图形进程所在的 GPU 编号查型号。
zen_process() {
  local p=$1
  while [[ "$p" =~ ^[0-9]+$ ]] && (( p > 1 )); do
    [[ "$p" == "$PID" ]] && return 0
    p=$(awk '/^PPid:/ {print $2}' "/proc/$p/status" 2>/dev/null) || return 1
  done
  return 1
}
GPU=
for _ in $(seq 60); do
  kill -0 "$PID" 2>/dev/null || break
  while read -r index process; do
    zen_process "$process" || continue
    GPU=$(nvidia-smi -i "$index" --query-gpu=name --format=csv,noheader 2>/dev/null) || GPU=
    [[ -n "$GPU" ]] && break 2
  done < <(nvidia-smi 2>/dev/null | awk '
    $1 == "|" && $2 ~ /^[0-9]+$/ {
      for (i = 4; i <= NF; i++)
        if ($i ~ /^(G|C\+G)$/ && $(i-1) ~ /^[0-9]+$/) print $2, $(i-1)
    }')
  sleep 0.25
done
if [[ -n "$GPU" ]]; then echo "Zen + 独显（nvidia-smi）：$GPU"
elif kill -0 "$PID" 2>/dev/null; then echo "警告：15 秒内没在 nvidia-smi 里看到 Zen，可能没用上独显"; fi
wait "$PID"
