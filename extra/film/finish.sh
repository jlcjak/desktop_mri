set -eo pipefail
D=/tmp/reel
P=$D/venv/bin/python
PIPE=1 "$P" compose.py 360 | ffmpeg -loglevel error -y -f rawvideo -pix_fmt rgb24 -s 1920x1080 -framerate 24 -i - -an -vf 'scale=out_color_matrix=bt709,format=yuv420p' -colorspace bt709 -color_trc bt709 -color_primaries bt709 -c:v libx264 -preset fast -crf 15 -threads 8 -movflags +faststart ../Desktop-MRI.mp4
ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration ../Desktop-MRI.mp4
