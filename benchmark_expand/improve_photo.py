"""Matched full-image conditions. Do not use annotations to correct generated answers."""
from .expand_validation import *
from .recover99 import unique
from .reliability import estimate
from ai_model.track1 import followup as model
from .recover99 import adapt
BASE=model.PROMPT
NEW="""도로 전방 사진 한 장을 평가한다. 보이는 근거로 R1 R2 R3를 각각 독립 판정한다.
각 값은 P(해당 근거 있음), A(확인 가능한 구간에 해당 요소 없음), U(경계나 가림 때문에 구분 불가)이다. 추측으로 채우지 않는다.
R1 진행 공간 점유. 자차가 도로를 따라 전진할 영역을 먼저 정한다. 피하려고 영역을 좁히지 않는다. 발이나 바퀴가 그 안에 닿는 대상이 하나라도 있으면 P. 인도, 구획 주차면, 맞은편 차로에만 있으면 점유 근거가 아니다. 경계에 걸친 접지가 모호하고 확실한 다른 대상도 없으면 U.
R2 도로 연결부. 보행 출입문, 골목, 주차 진입부 등 도로로 이어지는 경계를 실제로 확인한다. 건물이 있다는 사실만으로 결정하지 않는다. 연속된 벽이나 난간으로 막혀 있으면 A. 가려져 확인할 수 없으면 U.
R3 물리적 시야 가림. 전방 도로 연장부 또는 측방 진입 경로를 무엇이 가리는지 확인한다. 차량이 보여도 뒤의 관련 경로를 가리지 않으면 그 차량만으로 P로 정하지 않는다. 안개와 어둠 자체는 물리적 가림이 아니다.
JSON 객체 하나만 출력한다. 설명, Markdown, 추가 키 금지. 키는 R1,R2,R3,objects 네 개다.
R1=P이면 점유가 확인된 대상만 각각 한 번 objects에 넣는다. R1=A 또는 U이면 빈 배열이다.
각 대상은 class와 box 두 키만 쓴다. 허용 class는 """+', '.join(model.CLASSES)+""". 사람은 pedestrian, 버스는 기존 인터페이스의 대형차 코드 truck으로 표시한다. 버스 세부 분류는 평가하지 않는다.
box는 전체 화면에서 왼쪽 x, 위 y, 오른쪽 x, 아래 y 순서로 0~1 소수 네 개다. 왼쪽 위가 원점이다. 예를 들어 화면 가로 20~40%, 세로 30~70%라면 [0.20,0.30,0.40,0.70]이다. box_2d와 픽셀 단위는 쓰지 않는다. 좌우와 상하의 순서를 확인하고 JSON을 닫는다."""
CK={'a':Path('/data/models/gemma-4-E4B-it'),'b':Path('/home/ubuntu/team1-model-1210-tools/models/gemma-3-4b-it/093f9f388b31de276ce2de164bdc2081324b9767')}
OLDOUT=B/'human100_c17b163d90ae523d'
def inspect(p):
    try:
        if p.get('status')=='ok':json.loads(p['output_text'],object_pairs_hook=unique)
    except (ValueError,KeyError):
        ok,s,_,err=model.interpret('',p,False)
        return False,s,['json_only_or_duplicate_keys']
    ok,s,_,err=model.interpret('',p,False)
    return ok,s,sorted(set(err))
def run(key,cohort,version):
    new=read(OUT/'new120.json')
    dev=[x for part in ('base50','contrast50') for x in read(OLDOUT/part/'sealed/inputs.json')['items']]
    if len(dev)!=99 or len(new)!=120 or {x['image_sha256'] for x in dev}&{x['image_sha256'] for x in new}:raise ValueError('split')
    ls=dev if cohort=='dev99' else new
    m=read(F/f'model/kakao_diag_{key}/run.json');ck=CK[key]
    if sha(ck/'config.json')!=m['model']['config_sha256']:raise ValueError('checkpoint')
    out=OUT/'photo_runs'/cohort/key/version;out.mkdir(parents=True,exist_ok=True)
    prompt=NEW if version=='revised' else BASE
    freeze(out/'protocol.json',dict(prompt=prompt,model=m['model'],settings=m['decoding'],items=[x['item_id'] for x in ls],script=sha(Path(__file__)),retry_limit=int(version=='revised')))
    loaded=None
    for j,r in enumerate(ls,1):
        i=r['item_id'];p=ROOT/'images'/r['image_relpath']
        if sha(p)!=r['image_sha256']:raise ValueError(i)
        feedback=''
        for attempt in range(1,3 if version=='revised' else 2):
            target=out/f'{i}.{attempt}.json'
            if not target.exists():
                if loaded is None:loaded=model.load_model(ck,m['model']['quantization'])
                proc,net,config=loaded
                model.PROMPT=prompt+feedback
                print(cohort,key,version,j,len(ls),attempt,flush=True)
                with Image.open(p) as im:ans=model.generate(proc,net,config['model_type']=='gemma4',[im.convert('RGB')],m['decoding'])
                model.save(target,dict(ans,item_id=i,input_sha256=r['image_sha256'],attempt=attempt,feedback=feedback))
            ans=read(target)
            if (ans['item_id'],ans['input_sha256'],ans['feedback'])!=(i,r['image_sha256'],feedback):raise ValueError(target)
            ok,_,err=inspect(ans)
            if ok:break
            feedback='\n이전 출력 검증 오류 '+','.join(err)+'. 같은 사진을 다시 판정하고 규격을 지킨 JSON만 출력한다. R1과 객체 수의 일치, 허용 종류, 0~1 좌표를 확인한다.'
def score(cohort,key):
    if cohort=='dev99':
        truth={x['item_id']:(part,read(OLDOUT/part/'sealed/states.json')['states'][x['item_id']]) for part in ('base50','contrast50') for x in read(OLDOUT/part/'sealed/inputs.json')['items']}
    else:
        d=read(OUT/'approved120.json');pool=read(OUT/'new120.json')
        if not d.get('reviewer') or set(d['answers'])!={r['item_id'] for r in pool}:raise ValueError('review coverage')
        truth={}
        for i,v in d['answers'].items():
            if v['decision'] in ('exclude','hold') and v.get('reason'):continue
            if v['decision']!='keep' or any(v[k] not in ['P','A','U'] for k in model.REL):raise ValueError(i)
            truth[i]=('new',v)
        freeze(OUT/'review_lock.json',dict(sha=sha(OUT/'approved120.json')))
    folder=OUT/'photo_runs'/cohort/key;tab=[];detail=[]
    for part in sorted(set(p for p,_ in truth.values())):
        matrices={}
        for condition in ('baseline','revised','retry'):
            scores={};valid=0;by=defaultdict(list);strict=0
            for i,(group,t) in truth.items():
                if group!=part:continue
                if condition=='baseline' and cohort=='dev99':f=OLDOUT/part/'sealed/runs'/key/'compact'/(i+'.json')
                else:
                    f=folder/('baseline' if condition=='baseline' else 'revised')/(i+'.1.json')
                    second=f.with_name(i+'.2.json')
                    if condition=='retry' and not inspect(read(f))[0]:f=second
                raw=read(f);ok,s,_=inspect(raw);valid+=ok;hits=0
                for k in model.REL:
                    hit=t[k]==s.get(k);hits+=hit;by[k,t[k]].append(hit)
                    detail.append(dict(part=part,arm=condition,item=i,relation=k,truth=t[k],prediction=s.get(k,'missing'),valid=ok))
                scores[i]=hits/3;strict+=hits*ok
            matrices[condition]=scores
            bal=mean_local([mean_local([mean_local(v) for (k,_),v in by.items() if k==rel]) for rel in model.REL])
            tab.append(dict(part=part,arm=condition,format_pass=valid,strict_hits=strict,balanced=bal,**estimate(scores.values())))
        for c in ('revised','retry'):
            tab.append(dict(part=part,arm=c+' minus baseline',format_pass='',strict_hits='',balanced='',**estimate(matrices[c][i]-matrices['baseline'][i] for i in matrices[c])))
    if not tab:raise ValueError('No reviewed items')
    csvout(folder/'summary.csv',tab);csvout(folder/'details.csv',detail)
def mean_local(x):return sum(x)/len(x)
if __name__=='__main__':
    action,key,cohort=sys.argv[1:4]
    if key not in CK or cohort not in ('dev99','new120'):raise ValueError()
    if action=='score':score(cohort,key)
    elif action in ('baseline','revised'):run(key,cohort,action)
    else:raise ValueError(action)
