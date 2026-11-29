#!/bin/sh
# Lay make.fun's 16:9 referral end card over the last seconds of clip.mp4,
# following the press pack recipe (https://make.fun/press/llms.txt, edition
# 2026-11-21), decoupled hold: the clip is held 5 s, the card starts at
# T=12.0 (the clip's own duration), its 2.5 s animation then freezes to the
# 17 s end, and my referral code is typed into the field once it rests.
#
# Usage: ./make_final.sh   (reads clip.mp4, card-16x9.webm, JetBrainsMono-Bold.ttf)
#   -> writes nine-seconds-final.mp4 (1920x1080, 30fps, 17 s)
set -e
HERE=$(dirname "$0")
CLIP="$HERE/clip.mp4"
CARD=${CARD:-/home/hatch/workspace/goals/make-fun-bug-hunt/hidden_files/x-nine-seconds/card-16x9.webm}
FONT=${FONT:-/home/hatch/workspace/goals/make-fun-bug-hunt/hidden_files/x-nine-seconds/JetBrainsMono-Bold.ttf}
CODE=${CODE:-na41kg1z}
OUT="$HERE/nine-seconds-final.mp4"

T=12.0        # card starts here (clip duration)
REST=1.433    # field rests this far into the card
HOLD=5        # clip held after its end: total 17 s
LEN=2.5       # card animation length

# Decode the card with libvpx-vp9 BEFORE the input, or its alpha is lost.
ffmpeg -y -v error -i "$CLIP" -c:v libvpx-vp9 -i "$CARD" -filter_complex "\
[0:v]setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=$HOLD,format=yuva420p,split[clip][soft];\
[soft]gblur=sigma=28,eq=saturation=0.35,fade=t=in:st=$T:d=0.8:alpha=1[soft];\
[clip][soft]overlay[bg];\
[1:v]format=yuva420p,setpts=PTS-STARTPTS+$T/TB,tpad=stop_mode=clone:stop_duration=2.5[card];\
[bg][card]overlay=eof_action=pass,\
drawbox=x=430:y=692:w=9:h=81:color=white:t=fill:enable='gte(t,$T+$REST)',\
drawtext=fontfile=$FONT:text=$CODE:fontsize=62:fontcolor=0x191419:x=432:y=733-(ascent-descent)/2:enable='gte(t,$T+$REST)'[v]" \
  -map '[v]' -map '0:a' -r 30 -c:v libx264 -pix_fmt yuv420p -crf 18 \
  -c:a aac -movflags +faststart "$OUT"
echo "wrote $OUT"
ffprobe -v error -show_entries format=duration -show_entries stream=codec_name,width,height,r_frame_rate -of default=nw=1 "$OUT"
