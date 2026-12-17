"""Prepare a directly uploaded AI Hub ZIP without serving or uploading anything.
Run with the inference Python. An interrupted SSH connection leaves the worker
running. The original bundle, previously published data and GPU runs are retained.
"""
from pathlib import Path
import fcntl, json, os, subprocess, sys, tempfile, time, zipfile
from collections import Counter
import dsik_t2_upload as upload
import dsik_t2_intake as intake
from dsik_track2 import BASE, read, save, sha

os.umask(0o077)

def paired(folder):
    summary=folder/'summary.json'
    if not summary.exists():
        log=folder/'progress.log'
        print('[기존 실험] 결과 파일을 아직 확인하지 못했어요.')
        if log.exists():print('\n'.join(log.read_text(errors='replace').splitlines()[-6:]))
        return
    d=read(summary)
    print('[기존 실험] 영상',d['incidents'],'시점',d['times'],'조건별 응답',d['task_responses'],d['origins'])
    print('구분 모델 입력 | 대상 정답 / 위치 IoU 0.5 이상 / 두 조건 모두 충족 / 평균 IoU / 복수 후보에서 두 조건 모두 충족')
    multi={(r['split'],r['model'],r['arm']):r for r in d['summary'] if r['subset']=='multiple'}
    for r in d['summary']:
        if r['subset']!='all':continue
        key=r['split'],r['model'],r['arm']
        n=r['n'];m=multi.get(key)
        def rate(name):return str(round(n*r[name]))+'/'+str(n)
        print(*key,rate('select'),rate('loc50'),rate('joint'),f"{r['iou']:.3f}",
              f"{round(m['joint']*m['n'])}/{m['n']}" if m else '-')

def summary(work):
    items=read(work/'inventory.json')['items']
    many=sum(any(len(bs)>1 for bs in x['boxes'].values()) for x in items)
    print('READY 검토 후보 영상',len(items),'유사 영상 표시',sum(bool(x['similar']) for x in items),
          '보행자 여러 명이 표시된 프레임이 있는 영상',many)
    print('신규 사고 수와 성능은 최초 접촉 시점 및 대상 검수 후 확정')

def index_bundle(base,work,old):
    src=base/'track2_bundle.zip'
    if not src.is_file() or src.is_symlink():raise ValueError('ZIP 경로 확인 필요 '+str(src))
    print('[신규 ZIP] 크기',src.stat().st_size,'bytes')
    if not zipfile.is_zipfile(src):raise ValueError('ZIP을 열 수 없습니다. 전송된 파일 형식을 확인하세요.')
    work.mkdir(exist_ok=True,parents=True)
    stamp=work/'bundle_source.json'
    dest=base/'training';dest.mkdir(exist_ok=True)
    if dest.is_symlink():raise ValueError('unexpected link')
    paths=[dest/name for name in upload.NAMES]
    fingerprint=sha(src)
    if stamp.exists():
        record=read(stamp)
        if record['source']!=fingerprint:raise ValueError('기존 검토 목록과 다른 원본입니다. 기존 결과를 보존합니다.')
        if not all(f.is_file() and not f.is_symlink() and sha(f)==record['files'][i] for i,f in enumerate(paths)):
            raise ValueError('기존 분리 파일이 변경되었습니다.')
    else:
        with zipfile.ZipFile(src) as z:
            names=[upload.member_path(m) for m in z.infolist() if not m.is_dir()]
            print('압축 내부 파일',len(names),'종류',dict(Counter(p.suffix.lower()[:12] for p in names).most_common(8)))
            if len(names)<=10:print('내부 파일명',[p.name[:100] for p in names])
        print('영상과 라벨 분리 및 CRC 검사 중')
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            prepared=upload.stage_bundle(src,Path(tmp),[False,False])
            hashes=[sha(prepared[i][0]) for i in range(2)]
            done=[False,False]
            for i,path in enumerate(paths):
                if path.exists() or path.is_symlink():
                    if not path.is_file() or path.is_symlink() or sha(path)!=hashes[i]:
                        raise ValueError('기존 파일과 충돌해 보존했습니다. '+path.name)
                    done[i]=True
                    del prepared[i]
            upload.publish(prepared,paths,done)
            save(stamp,dict(source=fingerprint,files=hashes))
    if not (work/'inventory.json').is_file():
        print('기존 43개 영상과 중복 확인 및 프레임 라벨 대조 중')
        intake.ROOT=work
        intake.index(dest,old)
    summary(work)

def main():
    log=BASE/'scan.log'
    if len(sys.argv)>1 and sys.argv[1]=='worker':
        index_bundle(BASE,BASE/'intake',intake.V)
        return
    try:paired(BASE/'paired')
    except Exception as e:print('기존 실험 결과 확인 오류',str(e))
    if not (BASE/'track2_bundle.zip').is_file():raise SystemExit('파일을 찾을 수 없습니다. '+str(BASE/'track2_bundle.zip'))
    lock=(BASE/'scan.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        print('이미 ZIP 검사 중입니다.')
        if log.exists():print('\n'.join(log.read_text(errors='replace').splitlines()[-7:]))
        return
    with log.open('w') as writer:
        proc=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'worker'],
            stdin=subprocess.DEVNULL,stdout=writer,stderr=subprocess.STDOUT,
            pass_fds=(lock.fileno(),),start_new_session=True)
    lock.close()
    print('SCAN_STARTED',proc.pid,'로그',log,flush=True)
    with log.open() as f:
        while proc.poll() is None:
            chunk=f.read()
            if chunk:print(chunk,end='',flush=True)
            time.sleep(1)
        print(f.read(),end='',flush=True)
    raise SystemExit(proc.returncode)
if __name__=='__main__':main()