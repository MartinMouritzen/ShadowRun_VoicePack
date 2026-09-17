"""Correct likeness through written evidence; condition generation only on painted art."""
import json
from pathlib import Path
import shutil
import sys

from character_model_sources import ROOT, DATA, load, save
sys.path.insert(0, str(ROOT / 'lab'))
import model_portrait_review as review

OUT = ROOT / 'games/shadowrun/docs/model-portrait-review-hk-20260908'

# Individual changes derived from the completed source/model review. No raw 3D images
# enter generation: they remain inspection evidence, with their details written here.
APPEARANCE = {
7: 'Female troll with gray-violet skin, shoulder-length ivory-white hair parted near the center, large ridged brown horns curving upward at both sides, dark eyes and small lower tusks. Strong but natural feminine troll face, impassive merchant expression. Black fitted segmented armor, angular armored shoulders, small red indicator lights. Replace the olive vest, tan complexion and short dark hairstyle. Preserve the existing portrait’s mature personality and sophisticated treatment of the face.',
10: 'Adult female elf, pale face, raised muted blue-gray hood with pointed ears partly tucked inside it. Pale-blue top, dark blue-black scarf/cape folds and diagonal black utility straps. Quiet professional gaze and calm relaxed mouth. Replace the visible short black hairstyle and teal work vest; the head is mostly enclosed by cloth. Preserve the natural adult face and attentive expression of the existing portrait.',
21: 'Adult Filipino female ork in her forties or fifties, rounded feminine face, small tusks, pointed ears, warm medium complexion and challenging eyes. Replace the black bob with short swept deep-purple hair and a plum forelock. Replace the biker jacket with a powder-blue high-collared short-sleeved top, fitted dark navy panels. Preserve the substantial chrome cybernetic fist, tough nanny bearing, age and human warmth of the existing portrait.',
36: 'Older adult human man with a gaunt, tired, sea-worn face, receding slicked-back dark hair, short scruffy gray beard and moustache. Brown synthleather coat with raised collar and full sleeves, muted olive-green scarf over dark shirt. Exhausted and slightly drunk: heavy lids, slack uncertain half-smile. Preserve the humane expressive treatment of the existing portrait, but make him older and more haggard; no curly hair or yellow shirt.',
49: 'Adult male troll bouncer with a thick muscular neck, broad mature face, bony skin growths, warm brown-olive complexion, pronounced curved side horns, ivory lower tusks, very short dark hair and clean-shaven chin. Dark brown high-collared protective trench coat over muted red armor/shirt. One old scar at neck/collarbone, otherwise relatively unscarred. Watchful restraint rather than a snarl. Remove the cat and cybernetic half-face from the old portrait; depict a single troll bouncer.',
59: 'Middle-aged human man, dark brown complexion, completely bald, clean-shaven hard face, swollen dull bloodshot eyes, blank wounded expression. Gray-blue corporate suit, pale green collared shirt and light green tie. Preserve the emotionally convincing defeated pose and whiskey tumbler of the existing portrait; he is drinking after a professional humiliation. Replace the cropped hair and dark shirt.',
63: 'Adult female elf with dusky warm complexion and pointed ears partly beneath a raised black hood. Red luminous rectangular smartglasses, structured black coat with full sleeves, burgundy waistcoat/front panel and red neck accent. Preserve the angry, frustrated natural expression and one hand at her temple from the existing portrait. Replace the gray blazer and exposed black hairstyle with the hooded outfit.',
69: 'Adult Japanese human street-food vendor, dumpy rounded build, warm medium-dark brown skin, completely bald head, shrewd eyes and a warm welcoming salesman’s smile. Blue-gray pocketed work shirt over pale undershirt. Preserve the convincing rounded face and friendly humanity of the existing portrait; remove the chef cap and apron, and replace the hair with a bald scalp. Subtle changing colored light on the face from nearby screens, with the background indistinct.',
79: 'Adult female dwarf maintenance worker, short stocky proportions, broad shoulders and compact mature face, dark warm brown skin. Extremely short dark scalp hair with closely bare sides, no headscarf. Blue-gray sleeveless maintenance work suit with chest pockets and pale undershirt, visibly worn and smeared with oil and multicolored mechanical grime. Preserve the tired unamused expression and dirty working hands of the existing portrait.',
82: 'Elderly human woman with deep fine wrinkles, sagging cheeks, weathered brown skin and a tired determined mouth. Preserve the convincing old face from the existing portrait. Raised dark olive-green hood, bright yellow-green wraparound smartgoggles covering the eyes, worn green-gray layered jacket with square padded shoulder details and full sleeves. Cloth is frayed, patched and second-hand. Ordinary human anatomy, no horns, tusks or pointed ears. Replace reading glasses and brown coat.',
83: 'Adult human squatter with the existing portrait’s battered mature face, one crushed orbital socket and half-closed injured eye, suspicious hostile expression. Raised dirty gray-brown hood, battered open long-sleeved jacket, grimy pale shirt and broad worn backpack straps over both shoulders. Preserve the distinctive old eye injury and wrapped knuckles, if the hands remain in the frame. Face and injury stay grounded and non-graphic. Both shoulders covered by jacket sleeves.',
84: 'Preserve the existing mature narrow human face and leering grin with a CLEAR EMPTY DARK GAP in the upper front teeth. Remaining teeth are ordinary short flat-ended human teeth. Change the slicked-back hair to very closely cropped light brown hair, with a thin moustache and small pointed chin goatee. Clean olive-green tunic with broad black asymmetric collar, black undersleeves and brown diagonal shoulder strap. Retain clean cheeks, washed clothes and the cognac glass low in frame. No tusks or fangs.',
85: 'Middle-aged human woman with a gaunt weathered face, short uneven messy brown bob, dark tired eyes and an unwelcoming languid stare. Slouching shoulders in a ragged dark-brown poncho with holes and worn edges over dark clothes. Preserve the old portrait’s human vulnerability and painterly treatment, but replace long tied hair and orange cloak with the short ragged bob and brown poncho.',
86: 'Adult female troll with alarmingly gray-green pallor, sunken exhausted eyes, broad troll nose and lower tusks. Only small low horn nubs close to the temples. Short asymmetrical gray hair swept across one side of the face, streaked purple and green, the other side closely cropped. Worn dark teal-black short-sleeved shirt. Preserve a vulnerable pleading expression and the old portrait’s sympathy; crop above any torso wound, with no exposed wound. Replace brown swept hair, tall horns and shawl.',
87: 'Adult human Matrix shop owner with dark brown complexion, bald head, clean-shaven mature angular face and immensely bored half-lidded eyes. Gray-green high-collared decker jacket over dark segmented vest, diagonal strap carrying a few small cyan electronic modules. Preserve the existing portrait’s convincingly bored downward gaze toward a PDA near the lower edge. Replace combed hair, spectacles and blue shop coat.',
99: 'Elderly human man with weathered brown skin, deep facial lines, large scruffy gray-white beard and moustache, wary dark eyes and protective gruff expression. Raised dusty gray-brown hood, worn dark padded coat with full sleeves over dirty off-white shirt. Preserve the old portrait’s convincing age and expressive eyes; replace knit cap and sweater with hood and padded coat. The reference for these clothes is the older identifiable man in the fire-barrel crowd.',
103: 'Adult human television producer with warm tan complexion, clean-shaven mature face and socially knowing amused smirk. Raised black hood, red luminous rectangular smartglasses over the eyes, structured black high-collared coat over burgundy waistcoat and red neck accent. Expensive well-maintained version of these clothes. Preserve the existing portrait’s sophisticated face, restrained smirk and red-wine glass. Replace visible curls, blue blazer and open white shirt.',
117: 'Sea-worn adult human smuggler with warm medium tan skin, weathered mature face, dark eyebrows, friendly alert eyes and a broad welcoming smile. Completely clean-shaven chin, cheeks and upper lip. Black hair shaved closely at both sides, longer slicked-back strip tied into a small rear ponytail. Dark charcoal-black rigger jumpsuit with short gray-black sleeves covering both shoulders and upper arms, high collar, gray side panels, diagonal black chest straps and small muted red-orange indicator. Preserve the existing portrait’s expressive eyes, smile, believable skin and harbor-trader personality; remove all beard and moustache, the loose long hair, orange jacket and teal scarf.',
121: 'Adult human souvenir vendor with dark warm brown complexion. Plain dark-red cloth head wrap and a separate thick opaque red scarf completely covering the nose, mouth and chin. Black opaque sunglasses over the eyes. Plain worn dark-red shirt with rolled sleeves, diagonal dark utility strap and one rough spiked shoulder pad. No cap, yellow shirt or vest. Relaxed confident posture. Face scarf displays only solid cloth folds: no visible mouth, no teeth, no face or brick pattern printed on it.',
122: 'Hulking mature male troll with bald head, dark charcoal-purple skin, very broad bony face, strong brow, pointed ears and large ivory lower tusks. No large protruding horns and no hair. Worn goggles resting on forehead, brown full-sleeved leather trench coat over muted dark-red segmented flak vest. Preserve the substantial cybernetic arm/shoulder and suspicious cigarette-worn expression of the existing portrait. Replace olive armor and large horns.',
124: 'Mature adult female elf with warm tan skin and a slim natural face, pointed ears partly beneath a raised olive-green hood, no horns or tusks. Bright yellow-green wraparound smartgoggles over the eyes, worn green-gray lattice jacket with square padded shoulder panels and full sleeves covering both shoulders. Preserve the existing portrait’s calm curt professionalism; remove medical coat, red-cross badge and exposed gray bun.',
128: 'Young adult human male Black Sun Boys ganger, warm tan skin, clean-shaven natural face, short upright black mohawk/crest with closely shaved sides. Geometric black tattoos across upper chest and shoulders. Dirty dark asymmetrical sleeveless leather vest with broad square buckles and one metallic shoulder guard. Small subtle gang patch. Preserve the old portrait’s restless cocky expression, credible anatomy and worn leather texture; replace the tousled full hairstyle and closed jacket.',
131: 'Adult male troll with pot-bellied heavy build, gray-purple skin, bald crown, rugged brown horn clusters rising and curving around both sides, broad bony face and ivory tusks. Sparse two-day stubble on jaw/chin, chrome datajack at one temple. Dark charcoal rigger jumpsuit with gray panels, diagonal black utility straps and small orange indicator. Preserve the existing portrait’s believable heavy face and sociable smug half-smile, while replacing teal polo and styled gray hair. No cyberdeck in frame.',
144: 'Preserve the existing male elf’s mature East Asian face, naturally proportioned relaxed eyes, weary attention and small closed-mouth half-smile. Replace the long black hair with a short slightly tousled black crop, above ears and nape. Pale green corporate shirt with loosely knotted matching light-green tie; his gray suit jacket has already been removed in this scene. No long ponytail, open blue shirt or exaggerated staring eyes.',
149: 'Younger adult human man with warm tan skin, lean mature-angular face, very short uneven brown hair above ears and nape, clean-shaven jaw. Worn dark charcoal-brown padded long-sleeved coat with broad open collar over dirty off-white shirt. Preserve the existing portrait’s nervous humanity with a small uncertain closed-mouth half-smile and sideways gaze; replace long hair and bright teal sleeveless jacket. Both shoulders and upper arms covered by coat sleeves.'
}

def main():
    before=OUT/'before-painted-revision'
    before.mkdir(exist_ok=True)
    for path in [review.MANIFEST, review.JOBS, review.REVIEWS]:
        if path.exists() and not (before/path.name).exists():shutil.copy2(path,before/path.name)
    data=review.read(review.MANIFEST)
    rows={r['index']:r for r in data['profiles']}
    assert len(APPEARANCE)==25
    for index, target in APPEARANCE.items():
        r=rows[index]
        if review.preserve_native(r):
            continue
        assert r['decision']=='generate'
        female=index in {7,10,21,63,79,82,85,86,124}
        styles=[64,101] if female else [52,3]
        refs=[{'path':r['current'],'role':'painted-portrait-edit-target','label':r['name']+' · preserve painted finish, update appearance'}]
        refs += [{'path':rows[i]['current'],'role':'painting-technique-only','label':rows[i]['name']+' · painting quality reference'} for i in styles]
        prompt='\n\n'.join([
            'Edit the PAINTED character portrait in @img1, retaining its finished hand-painted quality. This is a new portrait for the same game and the same artist. Keep its natural facial anatomy, convincing skin, expressive eyes, textured brushwork and subtle colored light. @img2 and @img3 reinforce the game’s painted finish; do not borrow their people or accessories.',
            f'Character: {r["name"]}. Make these appearance changes: {target}',
            'The result must remain a richly painted portrait like @img1: detailed organic facial features, small variations of warm and cool color in skin, convincing fabric and metal, selective crisp edges and soft brush transitions. Keep the portrait’s intimate head-and-shoulders framing and atmospheric subdued background. A finished illustration, with depth and life in the face. No smooth plastic skin, flat cel-shading, polygonal planes, vector outlines or toy-like anatomy.',
            'Single character only. Complete head and any horns comfortably inside the frame. No lettering, logos, labels, signature, border or watermark.'
        ])
        r['recipe']={'workflow':'painted-portrait-correction-v2','model':'seedream-4-5','aspectRatio':'3:4',
                     'prompt':prompt,'refs':refs,'appearanceSources':[{'file':m['file'],'model':m['model']} for m in r['models']],
                     'appearanceBrief':target,'qualityDirection':'Use painted reference images only; translate model evidence through the written brief.'}
    data['qualityRevision']={'label':'Painted revision','status':'in-progress','reason':'Previous candidates followed the low-detail renders too closely and lacked the painted finish of the existing portraits.'}
    review.update(review.MANIFEST,lambda d:d.update(data))
    recipes={r['id']:r['recipe'] for r in data['profiles'] if r['decision']=='generate'}
    save(OUT/'painted-revision-recipes.json',recipes)
    # Retain the earlier records, but remove the inaccurate ready grade from that rejected batch.
    def reject(jobs):
        for job in jobs.values():
            if review.profile(job['characterId'])['nativeProtected']: continue
            if job['status']=='completed' and job['recipe'].get('workflow')!='painted-portrait-correction-v2':
                if job.get('agentQA',{}).get('status')!='rejected-style':job['previousAgentQA']=job.get('agentQA')
                job['agentQA']={'status':'rejected-style','notes':'Superseded after user feedback: too flat and mechanical, lacking the painted quality of the existing portraits. The earlier ready grade was incorrect.'}
    review.update(review.JOBS,reject)
    print(f'Prepared {len(recipes)} individual painted-only correction recipes; native portraits remain protected and raw models remain inspection evidence.')

if __name__=='__main__':main()
