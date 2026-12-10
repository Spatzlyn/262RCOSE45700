"""Build print charts and editable tables. Python + matplotlib, openpyxl, Noto Sans CJK."""
import json,sys,csv,shutil
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill
root=Path(__file__).resolve().parents[2]/'benchmark_expand'
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
m=json.loads((root/'validation/final_metrics.json').read_text())
d=json.loads((root/'diagnosis/dev_ablation.json').read_text())
p=m['photos']['runs'];t=m['transfer']
plt.rcParams.update({'font.family':FontProperties(fname=sys.argv[2]).get_name(),'pdf.fonttype':42,'svg.fonttype':'path','axes.unicode_minus':False})
navy,teal,orange,grey='#14304A','#007F81','#B84D28','#587184'
wb=Workbook();wb.remove(wb.active)
pdf=PdfPages(out/'Figures.pdf')
rows=[]
def chart(key,title,cap,values):
 n=len(values);num=len(rows)+1;name=f'{num:02}_{key}';rows.append((name,title,cap))
 ws=wb.create_sheet(name);ws.append(['조건','건수','분모','비율 (%)'])
 fig=plt.figure(figsize=(10,3.2+n*.59));ax=fig.add_axes([.31,1.02/fig.get_figheight(),.52,n*.59/fig.get_figheight()])
 fig.text(.055,1-.48/fig.get_figheight(),f'TEAM 1    /    ROAD VLM BENCHMARK     {num:02}',color=teal,size=11,weight='bold')
 fig.text(.055,1-1.14/fig.get_figheight(),title,color=navy,size=20,weight='bold')
 for j,(label,k,den,color) in enumerate(values):
  v=100*k/den;ws.append([label,k,den,round(v,3)])
  ax.barh(j,100,color='#EDF2F5',height=.53);ax.barh(j,v,color=color,height=.53)
  ax.text(-3,j,label,ha='right',va='center',size=13,color=navy)
  ax.text(103,j,f'{k}/{den}   {v:.1f}%',va='center',size=12,color=navy)
 ax.set(xlim=(0,100),ylim=(n-.5,-.5));ax.axis('off')
 fig.text(.055,.33/fig.get_figheight(),cap,color=grey,size=11,linespacing=1.5)
 for ext in ['png','svg','pdf']:fig.savefig(out/(name+'.'+ext),dpi=320)
 pdf.savefig(fig);plt.close(fig)
 with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(ws.values)
 ws.append([]);ws.append([title]);ws.append([cap.replace('\n',' ')])
 ws.freeze_panes='B2'
 for col in 'ABCD':ws.column_dimensions[col].width=35 if col=='A' else 16
 for c in ws[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='14304A')
models=[('a','Gemma 4',teal),('b','Gemma 3',navy)]
arms=[('baseline','기존'),('revised','수정'),('retry','재시도')]
chart('baseline','75.3%를 맞혔지만 모든 답이 ‘있음’이었다','추가 검증 104장 × 3개 관계 · 수정 첫 응답. Gemma 4는 312문항 모두 있음으로 답했다.',[('항상 있음',235,312,grey)]+[(s,p[k+'_revised']['hits'],312,c) for k,s,c in models])
chart('occupancy','점유가 없거나 불확실한 54장을 모두 놓쳤다','추가 검증 104장 · 수정 첫 응답. 두 모델 모두 전 장면을 점유로 판단했다. 막대는 각 정답 집단의 재현율이다.',[('점유 있음',50,50,teal),('점유 없음',0,26,orange),('불확실',0,28,orange)])
chart('choice_location','보행자 번호를 맞혀도 위치는 틀릴 수 있다','다른 도로 환경의 사고 5건, 12시점 · 선택과 위치는 별도 요청. 11시점은 후보가 한 명이다.\n위치는 구조 정리 후 Box IoU 0.5 이상을 성공으로 집계했다.',[(s+' · '+l,t[k+'1'][v],12,c) for k,s in [('single','단일'),('history','연속')] for v,l,c in [('selected','선택',navy),('normalized_hit','위치',teal)]])
for key,title,field,den in [('accuracy','프롬프트와 재시도에 따른 관계 정답률','hits',312),('raw','모델 원문 형식 통과율','raw_valid',104),('clean','코드 블록 제거 후 형식 통과율','normalized_valid',104),('strict','원문 형식까지 충족한 관계 정답률','strict',312)]:
 chart(key,title,'추가 검증 104장 · 기존과 수정은 첫 응답, 재시도는 수정 원문의 형식 실패 시 한 번 더 요청한 결과다.',[(s+' · '+l,p[k+'_'+a][field],den,c) for k,s,c in models for a,l in arms])
rels=['R1','R2','R3'];rn=['점유','연결부','가림']
chart('relations','관계별 정답률','추가 검증 104장 · 수정 첫 응답. 정답 분포가 다르므로 관계 간 난이도를 이 수치만으로 비교할 수 없다.',[(s+' · '+l,p[k+'_revised'][r],104,c) for r,l in zip(rels,rn) for k,s,c in models])
chart('distribution','정답 분포와 부족한 사례','추가 검증 104장 · 연결부 없음은 0장이다. 이 조건의 재현율은 계산할 수 없다.',[(l+' · '+z,m['photos']['truth'][r].get(v,0),104,c) for r,l in zip(rels,rn) for v,z,c in [('P','있음',teal),('A','없음',navy),('U','불확실',orange)]])
chart('frames','과거 프레임을 줄이면 위치가 더 정확해질까?','개발 사고 8건, 20시점 · 구조 정리 후 직접 위치 IoU 0.5 이상. 같은 시점에 입력 길이를 바꿨다.',[(l,d['video'][k]['iou50'],20,teal) for k,l in [('single','단일'),('3','최대 3장'),('5','최대 5장'),('history','전체 이력')]])
chart('prompt','접지 지시를 추가해도 전체 정답률은 오르지 않았다','개발 99장 × 3개 관계 · 첫 응답의 상태 일치. 마지막 조건은 좌표 예시도 제거했다.',[(s+' · '+l,d[k][a]['hits'],297,c) for k,s,c in models for a,l in [('revised','수정'),('no_example','예시 제거'),('contact','접지 지시 추가')]])
chart('agreement','합의 전 검토본에서 어디가 달랐을까?','초기 6장과 추가 3장의 보존본 대조 · AI 보조 포함. 전체 데이터의 독립 이중 검수 일치율로 해석할 수 없다.',[(l,n,9,teal if j<3 else grey) for j,(l,n) in enumerate(zip(rn+['연결부 이용자','전방 가림','측방 가림','병목'],[9,6,6,3,4,1,4]))])
chart('video_dev','개발 영상의 선택과 직접 위치','수정 첫 응답 · 사고 8건 20시점 · 위치는 구조 정리 후 IoU 0.5 이상. 운영 expansion20과 실행 조건이 다르다.',[(l,n,20,c) for l,n,c in [('화면 하단 선택 규칙',20,grey),('단일 선택',17,navy),('연속 선택',13,navy),('단일 위치',11,teal),('연속 위치',2,teal)]])
chart('review','사진 검토와 채점 범위','신규 120장 중 보류 16장은 채점에서 제외했다. 상세 12장의 위치 분모는 장면과 관계의 조합이다.',[('신규 · 채점',104,120,teal),('신규 · 보류',16,120,grey),('상세 · 상태',36,36,navy),('상세 · 위치',32,36,navy)])
pdf.close();wb.save(out/'Tables.xlsx')
(out/'captions.txt').write_text('\n\n'.join(n+'  '+s+'\n'+c for n,s,c in rows))
for f in [*list((root/'validation').glob('*_ci.csv')),root/'validation/final_metrics.json',root/'diagnosis/dev_ablation.json',root/'validation/FINAL_1210.md']:shutil.copy(f,out)
