#!/usr/bin/env bash
# Rebuild the demo from the result files: demo/app/data.js, then a frame-by-frame capture of
# the app, then artpair-demo.mp4, artpair-15s.mp4 and poster.png in demo/video/.
#
#   demo/video/build.sh
#
# Settings, all optional:
#   APP=13330607             application to prefer for the blocking pair (default: build_data.py's)
#   ROUTE=A|PP|P|S           whole-corpus route to prefer for the blocking pair (default: PP)
#   FINAL=1                  the result files are final: drop the interim badge
#   OWN=path.json            eval-format file with a claim from outside the test set; adds shot 5
#   RESPONSE=path.json       archived response.json of the worked case, for the run's start time
#   WORK=dir                 intermediate files (default scratchpad/lane5 beside the repo, else $TMPDIR)
#   FPS=30  CHROMIUM=path  FFMPEG=path  PYTHON=path
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
VIDEO=demo/video
if [ -z "${WORK:-}" ]; then
  WORK="${TMPDIR:-/tmp}/artpair-video"
  for up in "$ROOT/.." "$ROOT/../.."; do  # the shared scratchpad, from the clone or a worktree
    if [ -d "$up/scratchpad" ]; then WORK="$(cd "$up/scratchpad" && pwd)/lane5"; break; fi
  done
fi
mkdir -p "$WORK"
WORK=$(cd "$WORK" && pwd)
FPS=${FPS:-30}
FFMPEG=${FFMPEG:-$(command -v ffmpeg)}
FFPROBE=${FFPROBE:-$(command -v ffprobe)}
PYTHON=${PYTHON:-$([ -x .venv/bin/python ] && echo .venv/bin/python || echo python3)}
TOOLS="$WORK/tools"
start=$(date +%s)

echo "1/5 data.js from the result files"
args=()
[ -n "${APP:-}" ] && args+=(--app "$APP")
[ -n "${ROUTE:-}" ] && args+=(--route "$ROUTE")
[ -n "${FINAL:-}" ] && args+=(--final)
[ -n "${OWN:-}" ] && args+=(--own "$OWN")
[ -n "${RESPONSE:-}" ] && args+=(--response "$RESPONSE")
"$PYTHON" demo/app/build_data.py ${args[@]+"${args[@]}"}

echo "2/5 headless browser"
if [ ! -d "$TOOLS/node_modules/playwright-core" ]; then
  npm install --silent --no-audit --no-fund --prefix "$TOOLS" playwright-core@1.66.1 >/dev/null
fi
if [ -z "${CHROMIUM:-}" ]; then
  CHROMIUM=$(ls -d "$HOME"/Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell \
    "$HOME"/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell 2>/dev/null | sort -V | tail -1 || true)
fi
if [ -z "$CHROMIUM" ]; then
  node "$TOOLS/node_modules/playwright-core/cli.js" install chromium-headless-shell
fi

echo "3/5 capture, frame by frame"
NODE_PATH="$TOOLS/node_modules" CHROMIUM="$CHROMIUM" FFMPEG="$FFMPEG" \
  node "$VIDEO/capture.cjs" demo/app/index.html "$VIDEO/director.js" "$WORK" "$FPS"

echo "4/5 check the text on screen"
# Anything that looks like a key, a token string, an email address or a local path.
if grep -n -i -E 'sk-[a-z0-9]|api[_ -]?key|bearer|subq_|@[a-z0-9-]+\.[a-z]{2,}|/users/|/home/|password=' \
  "$WORK/visible_text.txt" | grep -v -i -E 'password (verification|to be verified|from the host)|user password|password-based|transform the password' ; then
  echo "Something that should not be on screen is in $WORK/visible_text.txt" >&2
  exit 1
fi

echo "5/5 encode"
read -r a0 a1 b0 b1 < <("$PYTHON" -c 'import json,sys; c=json.load(open(sys.argv[1]))["cut15"]; print(*c[0], *c[1])' "$WORK/timeline.json")
enc=(-c:v libx264 -profile:v high -preset slow -crf 18 -pix_fmt yuv420p -color_range tv -r "$FPS" -c:a aac -b:a 128k -shortest -movflags +faststart)
"$FFMPEG" -y -loglevel error -i "$WORK/master.mp4" -f lavfi -i anullsrc=r=48000:cl=stereo \
  -map 0:v -map 1:a "${enc[@]}" "$VIDEO/artpair-demo.mp4"
"$FFMPEG" -y -loglevel error -i "$WORK/master.mp4" -f lavfi -i anullsrc=r=48000:cl=stereo -filter_complex \
  "[0:v]trim=$a0:$a1,setpts=PTS-STARTPTS[a];[0:v]trim=$b0:$b1,setpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=1:a=0[v]" \
  -map "[v]" -map 1:a "${enc[@]}" "$VIDEO/artpair-15s.mp4"
cp "$WORK/poster.png" "$VIDEO/poster.png"
# Contact sheets, one frame every two seconds, for checking every shot by eye.
rm -f "$WORK"/sheet-*.png
"$FFMPEG" -y -loglevel error -i "$VIDEO/artpair-demo.mp4" -vf "fps=1/2,scale=480:-1,tile=4x4" "$WORK/sheet-%02d.png"

for f in "$VIDEO/artpair-demo.mp4" "$VIDEO/artpair-15s.mp4"; do
  dur=$("$FFPROBE" -v error -show_entries format=duration -of csv=p=0 "$f")
  echo "  $f: $(du -h "$f" | cut -f1), ${dur%.*} s"
done
echo "  $VIDEO/poster.png, contact sheets in $WORK/sheet-*.png"
echo "Done in $(( $(date +%s) - start )) s"
