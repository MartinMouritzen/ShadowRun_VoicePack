"""Small painted edits after individual visual comparison, with recorded source candidates."""
import copy
import sys
from character_model_sources import ROOT, DATA, save
sys.path.insert(0, str(ROOT/'lab'))
import model_portrait_review as review

FIXES = {
    'name_frederickkafai': ('painted-v2', 'Replace the two enormous goat horns. Erase them completely and paint compact clusters of small, irregular, brown bony spurs hugging the scalp just above each ear. Each cluster has four or five little upward-curving points, the tallest only about 4 cm high. They form a low rough crown along the sides of his head, leaving the forehead clear. Keep both eyes ordinary dark brown with natural reflections, no glowing eye. Keep his face, brown coat, red armor and subtle skin colors exactly as painted.'),
    'name_merchant2': ('painted-v2', 'Close the large opening at the visible shoulder: paint intact worn olive-gray jacket cloth continuously across the shoulder and upper arm, joining the existing sleeve. Both shoulders and upper arms are fully clothed. Keep the raised deep hood enclosing her head exactly as shown, and retain her wrinkled elderly face, luminous yellow-green goggles, square padded shoulder details and all other painted details. No cap or beanie; the hood surrounds the sides of the face.'),
    'name_middeckguard': ('painted-v2-refine', 'Remove the small ponytail behind the neck and cut the remaining hair into an untied ragged bob ending at the jaw and nape. Remove the gold-striped military epaulette on the shoulder, replacing it with the same plain worn brown poncho cloth. Keep her weary expression, vulnerable face, draped poncho covering both shoulders and long black undersleeves exactly as painted.'),
    'name_thrillganger': ('painted-v2', 'Shorten the tall spiked crest to a low compact black mohawk, about 3 cm high, brushed slightly back. Give him normal human ears with small ROUND upper rims close to the skull; remove every pointed elf-ear tip. Remove moustache and chin stubble, leaving a clean-shaven human face. Preserve his cocky expression, layered warm skin brushwork, geometric tattoos, asymmetrical buckled vest and metal shoulder guard.'),
    'name_trolldecker': ('painted-v2', 'Replace all the separate goat horns and ram curls with compact irregular clusters of brown bony spurs hugging the scalp above and behind both ears. Each cluster has four or five small upward points of different lengths, making a low rough spiky crown; the tallest point is about 4 cm high. Keep the bald crown, gray-purple skin, small temple datajack, heavy friendly face, sparse chin stubble and charcoal rigger outfit exactly as painted.'),
    'name_smuggler': ('painted-v2', 'Tidy only his hair and eyebrows. Remove all loose long wisps projecting sideways or trailing in front of his shoulders. The sides of his scalp are closely shaved; a tidy slicked-back black strip on top is tied into one small compact ponytail behind his head. Paint his eyebrows dark brown. Keep his completely clean-shaven weathered face, lively eyes, broad welcoming smile, natural painted skin colors and short-sleeved charcoal rigger jumpsuit exactly as shown.')
}

def main():
    data=review.read(review.MANIFEST)
    jobs=review.read(review.JOBS)
    for row in data['profiles']:
        if row['id'] not in FIXES: continue
        if review.preserve_native(row): continue
        take, direction=FIXES[row['id']]
        key=row['id']+':'+take
        base=jobs[key]
        assert base['status']=='completed'
        recipe=copy.deepcopy(row['recipe'])
        recipe['paintingBaseCandidateId']=key
        recipe['refs'][0]={'path':base['file'],'role':'painted-portrait-edit-target',
                           'label':row['name']+' · painted revision to refine'}
        recipe['prompt']='\n\n'.join([
            'Make a small, carefully painted edit to the finished character illustration @img1. Preserve its composition, expressive face, lighting and sophisticated hand-painted finish. @img2 and @img3 are painting-technique references only; do not borrow their characters.',
            'Character: '+row['name']+'. Make only these corrections: '+direction,
            'Blend the corrections into the existing layered brushwork, with warm and cool color variations, natural skin texture and expressive, believable facial anatomy. Keep the result a finished painted game portrait. No flat cartoon shading, plastic surfaces, polygonal model appearance, lettering or watermark.'
        ])
        recipe['refinementReason']=direction
        row['recipe']=recipe
    review.update(review.MANIFEST,lambda d:d.update(data))
    save(review.OUT/'painted-revision-recipes.json',{r['id']:r['recipe'] for r in data['profiles'] if r['decision']=='generate'})
    def mark(jobs):
        for cid,(_,direction) in FIXES.items():
            if review.profile(cid)['nativeProtected']: continue
            previous=sorted([(key,j) for key,j in jobs.items() if j['characterId']==cid and j['status']=='completed'
                             and j['recipe'].get('workflow')=='painted-portrait-correction-v2'],key=lambda pair:pair[1]['createdAt'])
            for key,job in previous:
                job['agentQA']={'status':'needs-retake','notes':'Painted finish retained; a local appearance correction follows. '+direction}
    review.update(review.JOBS,mark)
    print('Prepared six local edits using the individually inspected painted candidates.')

if __name__=='__main__':main()
