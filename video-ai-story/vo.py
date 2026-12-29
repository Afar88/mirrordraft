import asyncio, edge_tts, os

async def main():
    base = os.path.dirname(__file__)
    for line in open(os.path.join(base, 'narration.txt')):
        if '|' not in line: continue
        sid, text = line.strip().split('|', 1)
        out = os.path.join(base, 'audio', f'narr-{sid}.mp3')
        tts = edge_tts.Communicate(text, 'en-US-GuyNeural', rate='+4%')
        await tts.save(out)
        print('saved', sid)

asyncio.run(main())
