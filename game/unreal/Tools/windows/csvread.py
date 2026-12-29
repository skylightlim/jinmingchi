# 读引擎的 CSV：python3 csvread.py 文件.csv [丢掉前面几成，默认 0.4]。打印各线程、显卡各步、渲染线程各步的平均 / 95% / 最差
import sys
L=[l.rstrip('\n') for l in open(sys.argv[1],encoding='utf-8-sig',errors='replace') if l.strip()]; cut=float(sys.argv[2]) if len(sys.argv)>2 else .4
if '[HasHeaderRowAtEnd]' in L[-1]: H=L[-2].split(','); D=L[1:-2]
else: H=L[0].split(','); D=[l for l in L[1:] if not l.startswith('[')]
D=[l.split(',') for l in D]; D=D[int(len(D)*cut):]
def col(i):
    v=[]
    for r in D:
        try: v.append(float(r[i]))
        except (ValueError,IndexError): pass
    return sorted(v)
def show(n,v): print(f'{n[:52]:52s} {sum(v)/len(v):8.2f} {v[int(len(v)*.95)]:8.2f} {v[-1]:8.2f}')
S={h:col(i) for i,h in enumerate(H) if h and h!='EVENTS'}; S={h:v for h,v in S.items() if v}
print(f'{len(D)} 帧'+' '*46+'average    95%    worst')
for n in ('FrameTime','GPUTime','GameThreadTime','RenderThreadTime','RHIThreadTime'):
    if n in S: show(n,S[n])
for title,pre in (('显卡各步 ms','GPU/'),('渲染线程各步 ms','Exclusive/RenderThread/'),('显存 MB','GPUMem/')):
    got=sorted(((sum(v)/len(v),n) for n,v in S.items() if n.startswith(pre)),reverse=True)[:16]
    if got: print('--',title); [show(n[len(pre):],S[n]) for _,n in got]
