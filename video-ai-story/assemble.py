#!/usr/bin/env python3
"""Assemble scenes + narration into final mp4."""
import os, subprocess, glob

BASE = os.path.dirname(os.path.abspath(__file__))
FPS = 24
SCENES = ['S1','S2','S3','S4','S5','S6','S7']
BUILD = os.path.join(BASE, 'build')
os.makedirs(BUILD, exist_ok=True)

parts = []
for sid in SCENES:
    v = os.path.join(BUILD, f'{sid}-v.mp4')
    frames = sorted(glob.glob(os.path.join(BASE, 'frames', sid, 'f*.png')))
    if not frames:
        print('MISSING frames for', sid); continue
    subprocess.run(['ffmpeg','-y','-framerate',str(FPS),'-i',os.path.join(BASE,'frames',sid,'f%04d.png'),
        '-c:v','libx264','-pix_fmt','yuv420p','-crf','19', v], capture_output=True)
    # mux with audio
    a = os.path.join(BASE, 'audio', f'narr-{sid}.mp3')
    av = os.path.join(BUILD, f'{sid}.mp4')
    subprocess.run(['ffmpeg','-y','-i',v,'-i',a,'-c:v','copy','-c:a','aac','-shortest', av], capture_output=True)
    parts.append(av)
    print('assembled', sid)

# concat
lst = os.path.join(BUILD, 'concat.txt')
with open(lst, 'w') as f:
    for p in parts:
        f.write(f"file '{p}'\n")
final = os.path.join(BASE, 'mirrordraft-ai-story.mp4')
subprocess.run(['ffmpeg','-y','-f','concat','-safe','0','-i',lst,'-c','copy', final], capture_output=True)
# faststart for streaming
final2 = os.path.join(BASE, 'mirrordraft-ai-story-final.mp4')
r = subprocess.run(['ffmpeg','-y','-i',final,'-c','copy','-movflags','+faststart', final2], capture_output=True)
print('final:', final2, os.path.getsize(final2)//1024, 'KB')
subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0', final2])
