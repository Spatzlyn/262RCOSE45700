"""Run inside track2_expansion. Create a private review ZIP. No GT or Run edits."""
import csv, json, os, subprocess, tempfile, zipfile
from pathlib import Path

IDS = '200531 170913 170111 160908 200709 190407 190319 191214 160630 190430'.split()
ROOT = Path('/data/aihub_597/2.Validation')
LABEL = ROOT/'라벨링데이터_231108_add'/'VL_차대보행자_이미지_횡단보도없음'


def probe(path):
    cmd = ['ffprobe','-v','error','-count_frames','-show_entries',
           'stream=codec_type,nb_read_frames,avg_frame_rate,width,height','-of','json',str(path)]
    return json.loads(subprocess.check_output(cmd))['streams']


def main():
    os.umask(0o077)
    dest = Path('track2_private_review.zip')
    if dest.exists():
        with zipfile.ZipFile(dest) as z:
            if z.testzip() or len(json.loads(z.read('manifest.json'))) != len(IDS):
                raise ValueError('Existing ZIP incomplete. Rename it before retrying.')
        print('Existing ZIP retained:', dest.resolve())
        return
    with open('video_inventory.csv',encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    with tempfile.TemporaryDirectory(dir='.') as tmp:
        archive = Path(tmp)/'pack.zip'
        info = []
        with zipfile.ZipFile(archive,'w') as z:
            for key in IDS:
                row, = [r for r in rows if r['video'].split('_')[2]==key]
                src = Path(row['path']).resolve()
                if ROOT not in src.parents or src.stem!=row['video'] or src.suffix.lower()!='.mp4':
                    raise ValueError(key)
                video = Path(tmp)/(key+'.mp4')
                subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-i',str(src),
                    '-map','0:v:0','-c:v','copy','-map_metadata','-1','-map_chapters','-1',
                    '-an','-sn','-dn',str(video)],check=True)
                before = next(s for s in probe(src) if s['codec_type']=='video')
                if not before.get('nb_read_frames') or probe(video)!=[before]:
                    raise ValueError('Frame/stream mismatch '+key)
                frames=[]
                for p in sorted((LABEL/src.stem).glob('*.json')):
                    lab=json.loads(p.read_text(encoding='utf-8-sig'))
                    people=[{k:o.get(k) for k in ('category','bbox','isObjectA')}
                            for o in lab['objects'] if o['category']=='pedestrian']
                    frames.append(dict(frame=lab['sequence_frame_number'],people=people))
                if len(frames)!=int(row['labels']) or len({r['frame'] for r in frames})!=len(frames):
                    raise ValueError('Label mismatch '+key)
                info.append(dict(clip=src.stem,video=video.name,stream=before,
                                 frames=sorted(frames,key=lambda r:r['frame'])))
                z.write(video,video.name)
                print(key,before['nb_read_frames'],'frames,',len(frames),'labels',flush=True)
            z.writestr('manifest.json',json.dumps(info,ensure_ascii=False,indent=2))
        with zipfile.ZipFile(archive) as z:
            if z.testzip(): raise ValueError('ZIP validation failed')
        os.link(archive,dest)
    print('OK',dest.resolve(),round(dest.stat().st_size/1048576,1),'MiB')


if __name__=='__main__':
    main()
