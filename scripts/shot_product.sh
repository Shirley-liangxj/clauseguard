#!/bin/bash
# 用本机 Chrome 的无头模式给产品截图（不依赖 Playwright，零安装）
set -u
CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe"
BASE="${BASE:-http://127.0.0.1:8011}"
OUT="${OUT:-docs/screenshots/product}"
PROFILE="${PROFILE:-$(pwd)/_shots/profile}"
mkdir -p "$OUT"

shot() { # name url w h wait
  "$CHROME" --headless=new --no-sandbox --disable-gpu --disable-crash-reporter --disable-breakpad --hide-scrollbars --no-first-run \
    --user-data-dir="$PROFILE" --window-size="$3,$4" \
    --virtual-time-budget="$5" \
    --screenshot="$OUT/$1.png" "$2" >/dev/null 2>&1
  echo "[ok] $1.png  $2"
}

# 0. 先登录（写 cookie 到 profile）
shot 00-login "$BASE/login?demo=1" 1440 900 9000

shot 01-landing "$BASE/" 1440 2400 6000
shot 02-dashboard "$BASE/app" 1440 1100 6000
shot 03-rules "$BASE/app#/rules" 1440 1600 6000
shot 04-eval "$BASE/app#/eval" 1440 1200 6000
shot 05-new "$BASE/app#/new" 1440 1000 5000
shot 06-settings "$BASE/app#/settings" 1440 900 5000

# 报告页需要真实 id
RID=$(curl -s -b /tmp/cj.txt "$BASE/api/reviews" 2>/dev/null | python -c "import sys,json;print(json.load(sys.stdin)['reviews'][0]['id'])" 2>/dev/null)
if [ -n "${RID:-}" ]; then
  shot 07-report "$BASE/app#/review/$RID" 1440 2400 7000
fi
