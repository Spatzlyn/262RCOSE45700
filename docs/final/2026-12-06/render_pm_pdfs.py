"""Offline PDF rendering of the PM addendum and editable poster draft.

Requires PyMuPDF, fontTools, and locally installed Noto Sans CJK KR. No fetch.
The companion .tex files are editable XeLaTeX sources; this renderer provides
the same evaluation facts in a light, local self-contained layout.
"""
import argparse
from pathlib import Path
import tempfile

import fitz
from fontTools.ttLib import TTCollection
from fontTools import subset

NAVY=(.082,.137,.247)
YELLOW=(1,.90,0)
INK=(.12,.16,.22)
GRAY=(.35,.39,.45)
LIGHT=(.945,.955,.97)
GREEN=(.07,.5,.36)
RED=(.77,.2,.17)
WHITE=(1,1,1)
ROOT=Path(__file__).resolve().parent


def fonts(tmp):
    source=Path("/usr/share/fonts/opentype/noto")
    # All characters used by the renderer, plus the two editable source texts.
    corpus=Path(__file__).read_text(encoding="utf-8")
    corpus+="".join(p.read_text(encoding="utf-8") for p in ROOT.glob("*.tex"))
    paths=[]
    for name in ("Regular","Bold"):
        ttc=TTCollection(source/f"NotoSansCJK-{name}.ttc")
        face=next(f for f in ttc.fonts if f["name"].getDebugName(1)=="Noto Sans CJK KR")
        path=tmp/f"KR-{name}.otf"
        # Retain CFF glyph IDs for PDF CID mapping.
        opt=subset.Options(retain_gids=True)
        sub=subset.Subsetter(options=opt)
        sub.populate(text=corpus)
        sub.subset(face)
        face.save(path)
        paths.append(path)
    return paths


class Page:
    def __init__(self,doc,w,h,paths):
        self.page=doc.new_page(width=w,height=h)
        self.w,self.h=w,h
        self.f={}
        for key,path in zip(("KRreg","KRbold"),paths):
            self.page.insert_font(fontname=key,fontfile=str(path))
            self.f[key]=fitz.Font(fontfile=str(path))
    def rect(self,x,y,w,h,color):
        self.page.draw_rect(fitz.Rect(x,y,x+w,y+h),color=None,fill=color)
    def text(self,x,y,w,s,fs=12,bold=False,color=INK,lh=None):
        key="KRbold" if bold else "KRreg"; font=self.f[key]
        lineh=lh or fs*1.42
        lines=[]
        for para in s.split("\n"):
            line=""
            for char in para:
                if line and font.text_length(line+char,fontsize=fs)>w:
                    # Prefer a natural word break, falling back to CJK wrapping.
                    cut=line.rfind(" ")
                    if cut>=len(line)*.7:
                        lines.append(line[:cut].rstrip());line=line[cut+1:]+char
                    else:
                        lines.append(line.rstrip());line=char
                else:
                    line+=char
            lines.append(line.rstrip())
        for line in lines:
            if y+lineh>self.h-16: raise ValueError(f"page overflow {line}")
            self.page.insert_text((x,y+fs),line,fontname=key,fontsize=fs,color=color)
            y+=lineh
        return y
    def heading(self,x,y,w,title,fs=15):
        self.rect(x,y,w,fs*1.85,NAVY)
        return self.text(x+8,y+3,w-16,title,fs,True,WHITE,fs*1.6)+8
    def para(self,x,y,w,s,fs=11.5):
        return self.text(x,y,w,s,fs)+7
    def table(self,x,y,w,headers,rows,widths,fs=11.0):
        widths=[w*z/sum(widths) for z in widths]
        for i,row in enumerate([headers,*rows]):
            h=max((self.f["KRbold" if i==0 else "KRreg"].text_length(str(v),fontsize=fs)/(cw-14)
                   for v,cw in zip(row,widths)),default=1)
            rh=max(fs*2.45,math.ceil(h)*fs*1.5+13)
            self.rect(x,y,w,rh,NAVY if i==0 else LIGHT if i%2==1 else WHITE)
            xx=x
            for v,cw in zip(row,widths):
                bottom=self.text(xx+7,y+5,cw-14,str(v),fs,i==0,WHITE if i==0 else INK,fs*1.4)
                if bottom>y+rh+1: raise ValueError(f"table overflow: {v}")
                xx+=cw
            y+=rh
        return y+7


import math


def spec(paths,out):
    doc=fitz.open(); w,h=595,842; x=43; cw=w-2*x
    def start(n,title):
        p=Page(doc,w,h,paths)
        p.rect(x,31,cw,6,YELLOW)
        p.text(x,45,cw,"T1-SRS-001 / Team 1 / v1.2 개정 부속 명세",10,True,NAVY)
        y=p.text(x,70,cw,title,19,True,NAVY)+10
        p.rect(x,795,cw,1,LIGHT)
        p.text(x,800,cw-25,"2026.12.07 | 기존 v1.1 기술 명세와 함께 참조",8.5,color=GRAY)
        p.text(w-x-22,800,22,str(n),8.5,color=GRAY)
        return p,y
    p,y=start(1,"개별 공간 관계 평가 및 모델 비교")
    y=p.para(x,y,cw,"개정 범위: 12/4 카카오 멘토링에 따라 기존 장면 단위 P/A/U 판정에 개별 관계 누락 및 오검출 평가를 추가한다. 출력 schema 1.1-review, metric 1.2-instance-box-20261206. 기존 v1.1 상태·대응·full-schema freeze와 과거 Run은 보존한다.")
    y=p.heading(x,y,cw,"1. 판정 단위와 검수")
    y=p.table(x,y,cw,["관계","정답 instance 기준","매칭 단위"],[
        ["R1 경로 점유","실제 D에 접지한 actor/obstacle 각각","같은 객체 class"],
        ["R2 연결부","진행 공간과 연결되는 실제 경계 각각","connection 영역"],
        ["R3 시야 가림","전방·측방의 관찰 가능한 물리적 차단 단서 각각","같은 region type"],
    ],[1,2.5,1.4],10.5)
    y=p.para(x,y,cw,"GT-01 P=있음, A=없음, U=불확실. A는 정답 instance 0개, U는 상태 점수에만 포함한다. 미검수는 U가 아니다. 두 독립 인적 검수 및 합의로 모든 definite 근거를 확인한 관계만 승인한다. R3는 숨은 공간의 실제 윤곽을 발명하지 않는다.")
    y=p.para(x,y,cw,"GT-02 정규화 xyxy Box는 [0,1] 좌표와 양의 폭·높이를 요구한다. 검수된 Polygon만 표시하고 현재 점수는 Box IoU로 계산한다. 접지는 실제로 보이는 y 좌표만 입력하며 불명확한 경우 null을 기록한다.")
    y=p.para(x,y,cw,"GT-03 기존 12장은 Dev에 고정한다. 새 parent recording 그룹에서 독립 Test를 선정하고 이미지 해시와 그룹 중복을 차단한다. 모델 실행 전 합의 GT와 split을 동결한다.")
    y=p.heading(x,y,cw,"2. 실험 범위와 버전")
    y=p.para(x,y,cw,"신규 core_relation_instances_only freeze는 전체 스키마 freeze와 별개이다. 서로 다른 사전학습 VLM 두 종을 동일 Test에서 비교한다. 신규 QLoRA 학습과 Track 3는 후순위이며 실제 운행을 위한 제어 시스템이 아니다.")
    assert y<790
    p,y=start(2,"개별 채점 규칙과 예외")
    y=p.para(x,y,cw,"SC-01 같은 관계·객체 class 또는 region type에 Box IoU ≥ 0.5 조건을 적용한다. 최대 개수 우선, IoU 합 최대 일대일 매칭. TP는 일치, FN은 정답 누락, FP는 미일치 예측이다. 하나의 예측으로 여러 정답을 통과시킬 수 없다.")
    y=p.para(x,y,cw,"SC-02 형식 오류·timeout·미응답은 평가 요청에 남아 있으며 검수 양성은 FN, 상태는 실패이다. U는 definite instance 평가에서 제외한다.")
    y=p.table(x,y,cw,["구간","검수된 접지 y","GT TP/FN 가중치"],[
        ["near","y ≥ 0.75","2.0"],["mid","0.5 ≤ y < 0.75","1.5"],
        ["far","y < 0.5","1.0"],["unknown","접지 확인 불가","1.0"],
    ],[1,2,1.5],10.5)
    y=p.para(x,y,cw,"FP 가중치 1.0. 크기는 정규화 Box 면적 기준 small < 0.01, medium < 0.05, large ≥ 0.05. 실제 거리나 사고 위험 확률을 의미하지 않는다.")
    y=p.heading(x,y,cw,"3. 지표와 종합 점수")
    y=p.para(x,y,cw,"Recall = TP/(TP+FN), Precision = TP/(TP+FP).\nF2 = 5TP / (5TP + 4FN + FP). 가중 F2는 각 항목의 가중 합을 사용한다.")
    p.rect(x,y,cw,66,LIGHT)
    p.text(x+10,y+10,cw-20,"종합 = 100 × (0.5 × 상태 정확도 + 0.5 × R1/R2/R3 가중 F2 매크로 평균)",13,True,NAVY)
    y+=76
    y=p.para(x,y,cw,"SC-04 세 핵심 상태 전부 검수, definite 관계 전수 승인 및 모든 관계의 양성 support 조건 충족 시만 산출한다. 분모가 없는 지표는 N/A. Strict Pass는 세 관계 모두 P/A 검수 완료 상태에서 형식 정상, 상태 일치, FN=FP=0인 경우만 true이며 U/미검수는 N/A.")
    y=p.para(x,y,cw,"합성 검산 예: R1 near/far 2개 중 near 누락이면 가중 TP=1, FN=2, F2=5/13. far 누락이면 TP=2, FN=1, F2=10/14. 모두 Strict Fail이며 실제 모델 성능 수치가 아니다.")
    assert y<790
    p,y=start(3,"실험·API·Track 2 인수 조건")
    y=p.para(x,y,cw,"EX-01 두 명의 독립 pre-consensus 검수본, 합의 reference, split 및 항목/GT/split 해시를 동결한다. 두 모델은 동일 manifest, prompt, decoding, token/time 한도와 quantization을 사용하며 실제 model ID/revision과 모델별 template·최초 원문·실패를 보존한다.")
    y=p.table(x,y,cw,["추가 읽기 API","응답"],[
        ["/api/instances/runs","Run 목록"],
        ["/api/instances/runs/{run_id}","문항별 상태, TP/FN/FP, 집계, 비교 계약"],
        ["/api/instances/compare?base=...&target=...","동일 계약 비교 여부와 유효한 점수 차이"],
    ],[1.1,1],10.2)
    y=p.para(x,y,cw,"UI-01 실제 동일 장면의 TP(초록), FN(빨강), FP(주황) 근거 위치를 구분한다. 모델별 상태·종합 점수와 유형/근접도/크기별 GT 양성 Recall 및 분모를 제공한다. 검수 Polygon과 모델 Box를 구분한다.")
    y=p.heading(x,y,cw,"4. Track 2 최종 평가")
    y=p.para(x,y,cw,"T2-01 기존 사고 영상 4개, 28개 요청은 Dev. 실제 최초 차량-보행자 접촉 프레임과 판단 시점 대상 ID를 검수한다. 중복 후보·대상 불명확은 제외 사유를 기록한다. 정수 frame index 및 최초 응답 v2를 사용한다.")
    y=p.para(x,y,cw,"T2-02 Reviewed, Positive, 충돌 전 2초 이내, 단일 가시 대상 조건이 공식 분모. TargetAcc, 직접 Box mIoU, Acc@0.5 및 단순 후보 기준선을 구분하여 보고한다. 실제 현재 위치 특정이며 미래 좌표 예측·차량 제어 안전성을 주장하지 않는다.")
    y=p.heading(x,y,cw,"5. 12/07 확인 상태")
    y=p.para(x,y,cw,"개별 채점, 검수 도구, scoped freeze, 추론 runner, 비교 API와 UI 및 PM 검산 구현 완료. 신규 Test 개별 GT 0장, 새 GPU Run 0건, Track 2 검수 전 28건. 실제 팀 서버 결과 인계 후 인수 상태를 갱신한다.")
    y=p.text(x,y,cw,"원본 명세 및 재현 코드: github.com/Spatzlyn/262RCOSE45700/tree/release/final-20261210",8.8,color=GRAY)
    assert y<790
    doc.save(out,garbage=4,deflate=True)


def poster(paths,out):
    doc=fitz.open(); w,h=2384,1684; p=Page(doc,w,h,paths)
    m=57; gap=35; c=(w-2*m-2*gap)/3
    p.rect(m,m,w-2*m,46,YELLOW)
    p.text(m+15,m+5,w-2*m-30,"2026 실전SW 프로젝트 / Team 1 / 카카오모빌리티 산학 프로젝트",27,True,NAVY)
    y=p.text(m,123,w-2*m,"한국 생활도로의 공간 이해와 사고 전 위험 대상 판단을 위한 VLM 평가 벤치마크",43,True,NAVY)+4
    y=p.text(m,y,w-2*m,"Korean Local-road VLM Evaluation Benchmark",25,color=GRAY)+4
    y=p.text(m,y,w-2*m,"윤유경(PM)   한태문(Data)   하경흠(Model)   문혜승(Backend)   고연오(Frontend)     |     2026.12.09 제출 전 초안",21,color=GRAY)+18
    p.rect(m,y,w-2*m,2,YELLOW); top=y+20
    fs=23
    def section(x,y,t):return p.heading(x,y,c,t,27)+8
    def para(x,y,t):return p.para(x,y,c,t,fs)+8
    def metric(x,y,a,b):
        y=p.text(x,y,c,a,46,True,NAVY)+1
        return p.text(x,y,c,b,21,color=GRAY)+9
    x=m; y=top
    y=section(x,y,"01 문제 정의와 목표")
    y=para(x,y,"보차도 구분이 불명확한 생활도로에서는 객체의 존재뿐 아니라 진행 공간과 연결부·가림의 관계를 이해해야 한다. 모델 개발자가 어떤 객체와 공간 판단을 놓쳤는지 확인하는 오프라인 평가 벤치마크를 구축한다.")
    y=section(x,y,"02 공간 관계와 근거")
    y=p.table(x,y,c,["관계","정답 개별 단위"],[["R1 점유","진행 공간 D에 실제 접지한 객체"],["R2 연결부","D와 연결되는 실제 경계"],["R3 가림","판단에 필요한 전방·측방 차단 단서"]],[1,2.6],21)
    y=para(x,y,"P/A/U 상태와 개별 근거를 분리하며, 연결부 이용자·가림 방향·병목은 보조 상태로 기록한다.")
    y=section(x,y,"03 데이터와 검수")
    y=metric(x,y,"10,034장","확보된 생활도로 원천 이미지")
    y=metric(x,y,"9장 / 63개","기존 승인 상태 정답 (Dev)")
    y=para(x,y,"12장/11개 촬영 그룹, 이미지 해시 12/12. 새 촬영 그룹 12장 선정 및 1차 검토 완료. 합의 후 고정 예정. 원천 Polygon 111개 중 위상 검사 95개 통과, 16개 검토 필요. 공식 점수는 Box IoU.")
    assert y<1585,("left",y)
    x=m+c+gap; y=top
    y=section(x,y,"04 개별 관계 평가")
    y=para(x,y,"동일 관계·종류, Box IoU ≥ 0.5의 일대일 매칭. TP 검출, FN 누락, FP 오검출을 구분하고 F2로 누락을 더 크게 반영한다.")
    p.rect(x,y,c,100,LIGHT)
    p.text(x+16,y+13,c-32,"F2 = 5TP / (5TP + 4FN + FP)\n종합 = 상태 정확도 50% + 가중 관계 F2 50%",24,True,NAVY)
    y+=114
    y=para(x,y,"검수된 이미지 접지 y 기준 near 2, mid 1.5, far/unknown 1. 유형·크기별 Recall과 분모를 보고한다. 실제 거리나 위험 확률은 아니다.")
    y=section(x,y,"05 Track 1 개발 결과")
    y=metric(x,y,"6/6","Rev6 최초 응답 형식 유효 (6개 Dev)")
    y=metric(x,y,"54.8%","판정 일치 23/42 (상태 및 보조 상태)")
    for label,a,n in [("R1",4,6),("R2",2,6),("R3",3,6)]:
        p.text(x,y+1,85,label,18,True,NAVY)
        p.rect(x+90,y+6,370,16,LIGHT);p.rect(x+90,y+6,370*a/n,16,GREEN)
        p.text(x+475,y,c-475,f"{a}/{n}",18,True,INK)
        y+=34
    y+=12
    y=section(x,y,"06 개발 실험 · 최초 응답 검사")
    y=p.table(x,y,c,["지시문","Gemma 4","Gemma 3"],[["기본","0/3","0/3"],["selfcheck01","2/3","0/3"],["rev6align01","1/3","0/3"]],[2,1,1],20)
    y=para(x,y,"Gemma 4 E4B와 3 4B의 구조·근거 검사 통과 수. 두 모델에 selfcheck01을 적용할 예정이며 독립 Test 정확도는 미산출.")
    assert y<1585,("middle",y)
    x=m+2*(c+gap); y=top
    y=section(x,y,"07 Track 2 사고 전 대상 판단")
    y=para(x,y,"차대보행자 사고 영상 4개, 28개 판단 시점. 관찰 시점까지의 영상에서 사고 관련 보행자를 식별하고 현재 위치를 특정한다.")
    y=p.table(x,y,c,["기존 Draft 진단","대상","mIoU"],[["직접 위치","16/28",".000"],["선택 ID → 후보 Box","16/28",".663"],["최대 면적 후보","23/28",".855"],["최하단 후보","19/28",".679"]],[2.3,1,1],19.5)
    y=para(x,y,"v2 원본 입력 28건 재확인. ID 형식 28건, 위치 형식 23건 통과. 시간·대상 검토 후 한 영상의 최대 6건이 후보로 남았다. 공식 점수 미산출.")
    y=section(x,y,"08 평가 플랫폼")
    for title in ["입력 Manifest","모델 추론 및 원문 Run","Reference 기반 채점 API","모델 비교 및 오류 위치 Viewer"]:
        p.rect(x+14,y,c-28,37,LIGHT)
        p.text(x+25,y+5,c-50,title,20,True,NAVY)
        y+=43
    y+=7
    y=para(x,y,"GT는 모델 입력에서 분리한다. TP(초록), FN(빨강), FP(주황) 근거와 실제 분모를 표시한다.")
    y=section(x,y,"09 결론과 한계")
    y=para(x,y,"출력 형식만으로 공간 판단을 보장할 수 없었다. 개별 누락과 오류 위치를 진단하고 모델 간 비교할 수 있는 구현을 완성했다. 표본이 작고 독립 평가가 남아 실제 차량 제어 안전성을 주장하지 않는다.")
    y=p.text(x,y,c,"GitHub: github.com/Spatzlyn/262RCOSE45700  /  release/final-20261210",16,color=GRAY)
    assert y<1585,("right",y)
    p.rect(m,1603,w-2*m,2,NAVY)
    p.text(m,1611,w-2*m,"출처: AI Hub 71784, 597 / Team 1 저장 Run 및 12/09 통합 기록. 기존 영상 진단과 신규 출력 검사의 분모를 구분했다.",17,color=GRAY)
    doc.save(out,garbage=4,deflate=True)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        f=fonts(Path(t))
        spec(f,a.out/"T1_SRS_v1.2_Addendum.pdf")
        poster(f,a.out/"Team1_Final_Poster_Draft.pdf")


if __name__=="__main__":
    main()
