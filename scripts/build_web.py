"""Build a self-contained GitHub Pages directory from desktop data."""
import json
import shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def build():
    output = ROOT / 'build' / 'pages'
    output.mkdir(parents=True, exist_ok=True)
    for file in (ROOT / 'web').iterdir():
        if file.is_file(): shutil.copy2(file, output / file.name)
    shutil.copytree(ROOT / 'assets', output / 'assets', dirs_exist_ok=True)
    materials = json.loads((ROOT / 'data/materials.json').read_text(encoding='utf-8'))
    recipes = json.loads((ROOT / 'data/recipes.json').read_text(encoding='utf-8'))
    aliases = {'鱼类':'鱼','虾类':'虾','蟹类':'蟹','蘑菇':'菇类'}
    colors = {'red':'红色','yellow':'黄色','green':'绿色','blue':'蓝色'}
    for recipe in recipes['recipes']:
        candidates=[]
        for slot in recipe['slots']:
            if slot['name'].startswith('任意') or slot['name'] in ('配方不明','素食/荤菜'):
                candidates.append(None); continue
            name=aliases.get(slot['name'],slot['name']); matches=[]
            for material in materials['materials']:
                for variant in material['variants']:
                    names={material['name'],variant['name'],*material.get('aliases',[]),*variant.get('source_names',[])}
                    conditions={s['condition'] for s in variant['recipe_slots']}
                    union=name=='水果/鲜花' and material['primary_category'] in ('水果','鲜花')
                    if name not in names and name not in conditions and name not in material['kinds'] and not union: continue
                    if slot['quality_key'] and variant['quality']!=slot['quality_key']: continue
                    if slot['color_key'] and colors.get(slot['color_key'],slot['color_key']) not in variant['colors']: continue
                    matches.append(variant['id'])
            candidates.append(matches)
        recipe['candidates']=candidates
    (output/'catalog.json').write_text(json.dumps({'materials':materials,'recipes':recipes},ensure_ascii=False),encoding='utf-8')
    (output/'.nojekyll').touch()
    if (ROOT/'data/encyclopedia.json').exists():
        shutil.copy2(ROOT/'data/encyclopedia.json',output/'encyclopedia.json')
    print(f"Pages ready: {output}; {len(materials['materials'])} materials, {len(recipes['recipes'])} recipes")
if __name__=='__main__': build()
