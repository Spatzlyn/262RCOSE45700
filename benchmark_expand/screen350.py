"""Private contact sheets for searching remaining scenes without looking at predictions."""
import io,zipfile
from PIL import Image,ImageDraw
from .build import Path,rows,sha,read
def build(b,root):
    if sha(b/'selected.jsonl')!=read(b/'stats.json')['source_index_sha256']:raise ValueError('index')
    src=rows(b/'selected.jsonl')[50:]
    with zipfile.ZipFile(b/'Screen350.partial','w',zipfile.ZIP_DEFLATED) as z:
        z.write(b/'selected.csv','selected.csv')
        for k in range(0,len(src),12):
            sheet=Image.new('RGB',(1440,1184))
            for j,r in enumerate(src[k:k+12]):
                p=root/r['image_relpath']
                if sha(p)!=r['image_sha256']:raise ValueError(p)
                with Image.open(p) as im:
                    im.thumbnail((480,270));x=j%3*480;y=j//3*296
                    sheet.paste(im,(x,y+24));ImageDraw.Draw(sheet).text((x+5,y+4),str(51+k+j)+'  '+r['item_id'])
            buf=io.BytesIO();sheet.save(buf,'JPEG',quality=89);z.writestr('%03d.jpg'%(51+k),buf.getvalue())
    (b/'Screen350.partial').replace(b/'Screen350.zip')
if __name__=='__main__':
    root=Path('/data/aihub_71784');build(root/'final_1210/benchmark_expansion',root/'images')
