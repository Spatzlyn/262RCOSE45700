"""Render the four poster diagrams with Korean embedded as vector shapes."""
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({'font.family':'Noto Sans CJK JP','pdf.fonttype':42,'svg.fonttype':'path'})
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
def diagram(name,title,rows,note,arrows=True):
 fig,ax=plt.subplots(figsize=(13,1.85+1.46*len(rows)))
 ax.set_position([0,0,1,1]);ax.set_xlim(0,13);ax.set_ylim(0,1.85+1.46*len(rows));ax.axis('off')
 ax.text(.32,1.25+1.46*len(rows),title,fontsize=22,weight='bold',color='#14304a',va='center')
 for j,row in enumerate(rows):
  y=.69+1.46*(len(rows)-1-j);w=12.55/len(row)
  for k,(t,s) in enumerate(row):
   x=.3+w*k;end=k==len(row)-1
   ax.add_patch(FancyBboxPatch((x,y),w-.46,1.19,boxstyle='round,pad=.03,rounding_size=.08',facecolor='#0b7479' if end else '#eaf2f5',edgecolor='none'))
   col='white' if end else '#14304a'
   ax.text(x+(w-.46)/2,y+.86,t,ha='center',va='center',weight='bold',fontsize=15,color=col)
   ax.text(x+(w-.46)/2,y+.37,s,ha='center',va='center',fontsize=12,color=col)
   if not end and arrows:ax.annotate('',(x+w-.06,y+.6),(x+w-.41,y+.6),arrowprops=dict(arrowstyle='->',lw=2,color='#14304a'))
 ax.text(.32,.23,note,fontsize=12,color='#426078')
 for ext in ['svg','pdf','png']:fig.savefig(out/(name+'.'+ext),dpi=320)
 plt.close(fig)
diagram('01_system','생활도로 VLM 평가 시스템',[[('장면 선정','사진 또는 사고 전 영상\n문항 ID와 관측 범위 지정'),('모델 추론','조건별 프롬프트 입력\n첫 응답과 재시도 분리'),('채점','검토 정답과 ID로 결합\n형식 · 상태 · 위치 평가'),('결과 조회','FastAPI와 웹 화면\n장면별 누락과 오탐 대조')]],'검토 정답은 채점 단계에서 결합한다. 모델 입력과 정답, 원문과 정리 결과를 각각 보존한다.')
diagram('02_taxonomy','한 장면에 동시에 성립할 수 있는 세 관계',[[('R1   진행 공간 점유','발이나 바퀴가 진행 공간에 닿는가?\n대상별 접지 확인'),('R2   도로 연결부','도로와 이어지는 출입 경계가 보이는가?\n이용자의 존재는 따로 기록'),('R3   시야 가림','무엇이 관찰할 공간을 가리는가?\n가림을 만드는 물리적 근거 표시')]],'각 관계를 있음 · 없음 · 불확실로 판정한다. 병목, 연결부 이용자, 전방 가림, 측방 가림은 보조 항목이다.',False)
diagram('03_scope','평가 묶음과 집계 단위',[[('사진 개발','99장 · 297문항\n프롬프트 조정'),('사진 추가 검증','120장 중 104장 · 312문항\n16장 보류'),('사진 상세 진단','별도 12장 · 상태 36개\n위치 평가 가능 32개 조합')],[('영상 개발','사고 8건 · 20시점\n입력 길이와 위치 비교'),('영상 추가 검증','다른 환경의 사고 5건 · 12시점\n후보가 여러 명인 시점 1개'),('운영 시연','개발 20시점의 기존 실행\n새 표본으로 더하지 않음')]],'상태 평가 사진 203장과 사고 영상 13건을 사용했다. 상세 진단과 동일 장면의 반복 추론은 이 수량에 더하지 않았다.',False)
diagram('04_video','사고 전 영상에서 분리한 두 질문',[[('판단 시점 지정','접촉 전 2초 이내\n이후 관측 제외'),('후보 번호 제시','어느 보행자가 접촉 대상인가?\n후보 중 한 명 선택'),('선택 평가','정답 ID와 대조\n복수 후보 결과 별도 표시')],[('같은 판단 시점','현재 한 장 또는\n현재까지의 관측 사용'),('원영상에서 직접 예측','현재 화면의 어디에 있는가?\n보행자 경계 상자 출력'),('위치 평가','정답과 겹치는 면적 비교\nBox IoU 0.5 이상 성공')]],'선택과 위치는 별도로 요청한다. 사고 영상만 사용했으므로 무사고 오경보율은 측정하지 않았다.')
