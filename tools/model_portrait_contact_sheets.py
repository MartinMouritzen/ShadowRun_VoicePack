"""Build local comparison sheets for visual QA, preserving all candidate versions."""
from PIL import Image, ImageOps, ImageDraw, ImageFont
import argparse
import sys
from character_model_sources import ROOT, DATA, load
OUT = ROOT / 'games/shadowrun/docs/model-portrait-review-hk-20260908'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--painted', action='store_true', help='Inspect painted revisions against original paintings and model evidence')
    args = parser.parse_args()
    rows = {r['id']: r for r in load(DATA / 'model_portrait_review.json')['profiles']}
    jobs = load(DATA / 'model_portrait_generation_jobs.json')
    candidates = [(key, j) for key, j in jobs.items() if j['status'] == 'completed' and
                  (not args.painted or j['recipe'].get('workflow') == 'painted-portrait-correction-v2')]
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 22)
    small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
    for start in range(0, len(candidates), 5):
        chunk = candidates[start:start+5]
        sheet = Image.new('RGB', (1300, len(chunk)*460), '#20262d')
        d = ImageDraw.Draw(sheet)
        for i, (key, job) in enumerate(chunk):
            r = rows[job['characterId']]
            y = i * 460
            d.text((12, y+5), f'{start+i:02} · {job["name"]} · {key.split(":")[-1]}', font=font, fill='white')
            model = r['models'][0]
            evidence = model.get('referenceFile') or model['file']
            for n, path in enumerate([r['current'], job['file'], evidence]):
                pic = ImageOps.contain(Image.open(ROOT/path).convert('RGB'), (405, 390))
                sheet.paste(pic, (12+n*425, y+40))
                d.text((12+n*425, y+435), ['Current portrait', 'Candidate', 'Recovered model'][n], font=small, fill='#bbc8d6')
        prefix = 'painted-qa' if args.painted else 'qa'
        sheet.save(OUT / f'{prefix}-{start//5:02}.jpg', quality=94)
    print(f'{len(candidates)} candidates in {(len(candidates)+4)//5} sheets')

if __name__ == '__main__': main()
