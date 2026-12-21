"""Read-only inspection of the excluded metadata. Never change labels or guess pairs.
Only aggregate disagreement patterns are printed, not the actual filenames.
"""
from collections import Counter
from pathlib import Path, PurePosixPath
import json
import unicodedata

def base(x):
    return PurePosixPath(str(x or '').replace(chr(92),'/')).name

def normal(x):
    return unicodedata.normalize('NFC',x.strip()).casefold()

def diagnose(root,index):
    data=[json.loads(x) for x in index.read_text().splitlines() if x.strip()]
    archive=Counter(normal(base(r['path'])) for r in data)
    patterns=Counter()
    for r in data:
        if r.get('error')!='image_name': continue
        p=base(r['path'])
        d=json.loads((root/'labels'/(r['path']+'.json')).read_text(encoding='utf-8-sig'))
        a=base(d.get('png_filename'))
        b=base(d['images'][0].get('file_name'))
        if a and b and normal(a)==normal(b)==normal(p) and archive[normal(p)]==1:
            note='대소문자, 유니코드 표기, 양끝 공백만 다름'
        elif a==b and archive[normal(a)]:
            note='두 이름이 동일하게 다른 보유 사진을 가리킴'
        elif a==p:
            note='png_filename만 일치'
        elif b==p:
            note='file_name만 일치'
        elif a==b:
            note='두 이름이 동일하나 보유 사진 이름과 불일치'
        else:
            note='두 내부 이름 모두 다름'
        patterns[note]+=1
    return patterns

if __name__=='__main__':
    counts=diagnose(Path('/data/aihub_71784'),Path.home()/'dsik10k-1216/index.jsonl')
    print('파일명 대조 보류',sum(counts.values()),'장')
    for reason,n in counts.most_common(): print(reason,n)
