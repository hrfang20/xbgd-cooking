"""Completeness of the public-source snapshot and bundled artwork."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def test_encyclopedia_complete():
    data=json.loads((ROOT/'data/encyclopedia.json').read_text(encoding='utf-8'))
    types={'dishes':'dish','foods':'food','npcs':'npc','flowers':'flower','creatures':'creature','trees':'tree','gathers':'gather','crops':'crop'}
    for group,kind in types.items():
        assert len(data['catalog'][group])==data['catalog']['counts'][group]
        for item in data['catalog'][group]:
            detail=data['details'][f"{kind}:{item['id']}"]
            assert detail['id']==item['id'] and detail['n']==item['n']
    assert len(data['catalog']['flowerRecipes'])==data['catalog']['counts']['flowerRecipes']
    assert len(data['details'])==1086
    assert all((ROOT/'assets'/path).is_file() and (ROOT/'assets'/path).stat().st_size>0 for path in data['images'].values())
