# reads boat/spec.json only (plus the crew points sampled from motion/*.glb) and tests that the numbers fit together
import json,os,re,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); S=json.load(open(HERE+'/spec.json')); import sys
if len(sys.argv)>1: exec(sys.argv[1])
AX=np.load(HERE+'/check_axes.npz'); Z=np.load(HERE+'/check_crew.npz'); W=S['about']['still_water_y']; bad=0
def ok(name,c,val=''):
    global bad; bad+=not c; print(('ok   ' if c else 'FAIL ')+name,val)
# 1 every number says where it comes from
def walk(d,path):
    miss=[]
    if isinstance(d,dict):
        og=d.get('origin')
        for k,v in d.items():
            if k=='origin' or k.endswith('note') or k in('what','name','use','look','carry','warning','formula','changes_from_old_hull','known_differences','text','optional'): continue
            if isinstance(og,dict) and k in og: continue
            if isinstance(v,dict): miss+=walk(v,path+'.'+k)
            elif isinstance(v,(int,float)) or (isinstance(v,list) and re.search(r'\d',json.dumps(v))): miss.append(path+'.'+k) if not isinstance(og,str) else None
            elif isinstance(v,list): 
                for q in v: miss+=walk(q,path+'.'+k)
    return miss
ms=[]
for k in S:
    if k in('about','sources','history','materials','known_differences','free_assets'): continue
    if k=='floors': [ms.extend(walk(f,k)) for f in S[k]]
    else: ms+=walk(S[k],k)
ok('every number has an origin',not ms,ms)
# 2 hull
H=S['hull']; sec=H['sections']; X=np.array([s['x'] for s in sec],float); PT=np.array([s['points'] for s in sec]); T=S['planking']['thickness']; R=S['rail']
def formula(x):
    u=(x+600)/1200; n=np.sin(np.pi*u); sm=lambda t:(lambda t:t*t*(3-2*t))(np.clip(t,0,1)); w=sm((-320-x)/180); m=sm((abs(x)-200)/100); return 34+46*abs(2*u-1)**4,66*np.maximum(n,.03)**(.55-.2*w),13+41*max(n,0)**.3+7*w+2.5*m,8/3+(4-8/3)*m+4*w
er=0
for s in sec:
    t,b,d,p=formula(s['x'])
    for z,y in s['points']: er=max(er,min(abs(z-b*np.sqrt(max(0,1-min(1,max(0,(t-y)/d))**p))),abs(y-(t-d*(1-min(1,(z/b)**2))**(1/p)))))
ok('sections follow the written formula',er<.15,round(er,3))
ok('points run outwards and upwards',(np.diff(PT[:,:,0],axis=1)>=0).all() and (np.diff(PT[:,:,1],axis=1)>=0).all())
ok('length and beam',X[-1]-X[0]==H['length'] and abs(2*PT[:,-1,0].max()-H['beam'])<.1 and abs(H['beam']+2*R['outboard_of_plank_face']-H['beam_over_rail'])<.01)
i0=list(X).index(0); ok('draught, freeboard, depth amidships',abs(W-PT[i0,0,1]-H['draught'])<.1 and abs(PT[i0,-1,1]-W-H['freeboard_amidships'])<.1 and abs(H['draught']+H['freeboard_amidships']-H['depth_amidships'])<.1)
def sect(x):   # straight-line loft
    i=np.clip(np.searchsorted(X,x)-1,0,len(X)-2); f=(x-X[i])/(X[i+1]-X[i]); return PT[i]*(1-f)+PT[i+1]*f
def outer(x,y): p=sect(x); return np.interp(y,p[:,1],p[:,0],left=-1)
def inner_poly(x):
    p=sect(x); d=np.gradient(p,axis=0); n=np.c_[-d[:,1],d[:,0]]; n/=np.hypot(*n.T)[:,None]; q=p+n*T; q[0]=[0,p[0,1]+T]; q[-1]=[p[-1,0]-T,p[-1,1]]; q[:,0]=np.clip(q[:,0],0,None); return q
def inner(x,y): q=inner_poly(x); return float(np.interp(y,q[:,1],q[:,0],left=-1))
def segd(P,A,B):
    d=B-A; L=(d**2).sum(1); t=np.clip(((P[:,None]-A)*d).sum(2)/np.where(L>0,L,1),0,1); return np.sqrt(((P[:,None]-A-d*t[...,None])**2).sum(2)).min(1)
def rail(x): b,t=sect(x)[-1]; o,i,h,r=R['outboard_of_plank_face'],R['inboard_of_plank_face'],R['height'],R['corner_radius']; a=np.linspace(0,np.pi/2,9); return np.vstack([[b+o,t-.01],np.c_[b+o-r+r*np.cos(a),t+h-r+r*np.sin(a)],np.c_[b-i+r-r*np.sin(a),t+h-r+r*np.cos(a)],[b-i,t]])
mx=max(np.hypot(*(rail(x)[1:10]-(sect(x)[-1]+[0,2])).T).max() for x in range(-380,311,10)); ok('rail stays inside the old rail outline (radius 3.5)',mx<=3.55,round(float(mx),2))
def gaps(P,step=3,cap=60000):   # signed gap of points to hull+rail outside, and to the inner plank face inside
    P=P[::max(1,len(P)//cap)]; out=[];ins=[]
    for x in np.unique(np.round(P[:,0]/step)*step):
        q=P[np.abs(P[:,0]-x)<=step/2]; A=np.c_[abs(q[:,2]),q[:,1]]; s=sect(x); b,t=s[-1]
        o=(A[:,0]>np.interp(A[:,1],s[:,1],s[:,0],left=-1)-T/2)&(A[:,0]>b-R['inboard_of_plank_face'])if 0 else (A[:,0]>np.where(A[:,1]<t,np.interp(A[:,1],s[:,1],s[:,0],left=0)-T/2,b-.3))
        if o.any(): r=rail(x); c=np.vstack([s,r]); d=segd(A[o],c[:-1],c[1:]); k=(A[o][:,1]<t+R['height'])&(A[o][:,0]<b+R['outboard_of_plank_face'])&(A[o][:,1]>=t); k|=(A[o][:,1]<t)&(A[o][:,0]<np.interp(A[o][:,1],s[:,1],s[:,0],left=-1)); d=np.where(k,-d,d); j=d.argmin(); out.append((d[j],*q[o][j]))
        w=~o&(A[:,1]<t)
        if w.any(): c=inner_poly(x); d=segd(A[w],c[:-1],c[1:]); k=A[w][:,0]>np.interp(A[w][:,1],c[:,1],c[:,0],left=-1); d=np.where(k,-d,d); j=d.argmin(); ins.append((d[j],*q[w][j]))
    f=lambda a:tuple(np.round(min(a),1).tolist()) if a else None
    return f(out),f(ins)
# 3 crew
C=S['crew']; ok('six people, four seats',C['count']==6==len(C['rowers'])+2 and len(S['thwarts']['list'])==4 and S['paddle']['count']==4)
ok('seat spacing',set(np.diff([r['x'] for r in C['rowers']]))=={S['thwarts']['spacing']})
V=Z['Rower_v']*100; B=Z['Rower_bones'][Z['Rower_b']].astype(str); M=Z['Rower_mats'][Z['Rower_m']].astype(str); skin=M=='Palette'; pad=B=='paddle'; arm=np.isin(B,['upper_arm.L','upper_arm.R','forearm.L','forearm.R'])|np.char.startswith(B,'hand')|np.char.startswith(B,'index')|np.char.startswith(B,'middle')|np.char.startswith(B,'ring')|np.char.startswith(B,'pinky')|np.char.startswith(B,'thumb')
fl={f['name']:f for f in S['floors']}; feet=np.isin(B,['foot.L','foot.R','toe.L','toe.R'])&skin; hi=max(formula(x)[0] for x in(-400,320))+15
for r in C['rowers']:
    m=1 if r['paddles_to']=='starboard' else -1; put=lambda g:(lambda P:np.c_[P[:,0]+r['x'],P[:,1]+r['y'],P[:,2]*m+r['z']])(V[g&(V[:,1]<40)])
    a,_=gaps(put(pad)); b=gaps(put(skin&arm&(V[:,2]>25)))[0]; c=gaps(put(skin&~arm&~pad)); ok(r['name']+' paddle / arm / body gap to hull',a[0]>.6 and b[0]>.6 and c[1][0]>0 and (c[0] is None or c[0][0]>-.5),(a,b,c))
    f=put(feet); n=r['x']; rb=fl['rower boards']; lo=f[f[:,1]<rb['top_y']+.8]; hx=[inner(x,rb['top_y']-rb['thickness']) for x in (lo[:,0].min(),lo[:,0].max())]; ok(r['name']+' back foot stands on the boards',rb['x_from']<=lo[:,0].min() and lo[:,0].max()<=rb['x_to'] and abs(f[:,1].min()-rb['top_y'])<=1 and min(hx)>=abs(lo[:,2]).max()-1.5,(np.round(f[:,1].min()-rb['top_y'],1),'foot edge',np.round(abs(lo[:,2]).max(),1),'board half width',np.round(hx,1)))
    fb=S['foot_blocks']; q=f[(f[:,0]>r['x']+45)]; ok(r['name']+' front foot on its block',abs(q[:,1].min()-fb['top_y'])<=1 and q[:,0].min()>=r['x']+fb['forward_of_seat'][0]-1 and q[:,0].max()<=r['x']+fb['forward_of_seat'][1]+1 and (q[:,2]*m-r['z']*m).min()>=fb['sideways_from_sitting_line'][0]-1 and (q[:,2]*m-r['z']*m).max()<=fb['sideways_from_sitting_line'][1]+1,np.round([q[:,1].min()-fb['top_y']],1))
    t=next(t for t in S['thwarts']['list'] if t['seat']==r['name']); y0=S['thwarts']['top_y']; k=[inner(t[e],y0-2) for e in('x_from','x_to')]; w=np.interp(r['x'],[t['x_from'],t['x_to']],[t['length_back_edge']/2,t['length_front_edge']/2]); ok(r['name']+' seat board reaches the planks, hips fit on it',abs(t['length_back_edge']/2-k[0])<.8 and abs(t['length_front_edge']/2-k[1])<.8 and abs(r['z'])+C['body']['hip_half_width']<=w+.5 and t['x_from']<=r['x']<=t['x_to'],'half length %.1f, hip edge %.1f'%(w,abs(r['z'])+19))
    sh=np.isin(B,['shin.L','shin.R'])&skin; P=put(sh); i=(P[:,0]>t['x_from'])&(P[:,0]<t['x_to'])&(P[:,1]<y0)&(P[:,1]>y0-S['thwarts']['thickness']); ok(r['name']+' lower legs pass the seat board',i.sum()==0,int(i.sum()))
    fr=[x for x in S['frames']['x'] if r['x']-25<x<r['x']+90]; P=put(skin&~arm&~pad); dmin=min([inner(x,yy)-S['frames']['depth']-abs(q2).max() for x in fr for yy in (0,10,20,30) for q2 in [P[(abs(P[:,0]-x)<2.5)&(abs(P[:,1]-yy)<2)][:,2]] if len(q2)]); ok(r['name']+' legs clear the frames',dmin>0,round(float(dmin),1))
L=C['drummer']; bx=[(rb0['x_from'],rb0['x_to'],rb0['top_y']-rb0['thickness'],rb0['name']) for rb0 in S['floors']]
for a,b,y,n in bx: k=[inner(x,y) for x in np.linspace(a,b,9)]; ok('boards lie above the planks: '+n,min(k)>=8,'half width at the ends %.1f %.1f, least %.1f'%(k[0],k[-1],min(k)))
def place(n,o,face): P=Z[n+'_v']*100; return np.c_[P[:,0]*face+o['x'],P[:,1]+o['y'],P[:,2]*face+o['z']]
D=place('Drummer',L,-1); DB=Z['Drummer_bones'][Z['Drummer_b']].astype(str); DS=Z['Drummer_mats'][Z['Drummer_m']].astype(str)=='Palette'; ft=np.isin(DB,['foot.L','foot.R','toe.L','toe.R'])&DS; d=fl['drum deck']; F=D[ft]
ok('drummer feet on the drum deck, inside the boat',abs(F[:,1].min()-d['top_y'])<=1 and d['x_from']<=F[:,0].min() and F[:,0].max()<=d['x_to'] and min(inner(F[:,0].max(),d['top_y']),inner(F[:,0].min(),d['top_y']))>abs(F[:,2]).max(),(np.round(F[:,1].min()-d['top_y'],1),'foot edge %.1f, inner planks %.1f'%(abs(F[:,2]).max(),inner(F[:,0].max(),d['top_y']))))
g=gaps(D[DS&(D[:,1]<60)]); ok('drummer body clear of planks',(g[1] is None or g[1][0]>0) and (g[0] is None or g[0][0]>0),g)
U=S['drum']; ds=np.char.startswith(DB,'stick'); rr=np.hypot(D[:,0]-U['centre_x'],D[:,2]); leg=~ds&(D[:,1]>U['body_bottom_y'])&(D[:,1]<U['skin_top_y']); ok('drummer legs clear the drum',rr[leg].min()>U['body_radius_greatest'],round(float(rr[leg].min()-U['body_radius_greatest']),1))
st=D[ds]; low=st[:,1].min(); ok('sticks reach the skin, inside its edge',abs(low-U['skin_top_y'])<1.5 and np.hypot(U['sticks']['lands_at_x']-U['centre_x'],7)+U['sticks']['ball_radius']<U['skin_radius'],round(float(low-U['skin_top_y']),1))
Q=S['drum_stand']; ok('stand ring and drum meet, ring above the feet',abs(Q['ring']['bottom_y']+Q['ring']['height']-U['body_bottom_y'])<.01 and F[np.hypot(F[:,0]-U['centre_x'],F[:,2])<Q['ring']['radius']+1][:,1].max()<Q['ring']['bottom_y'],round(float(F[np.hypot(F[:,0]-U['centre_x'],F[:,2])<Q['ring']['radius']+1][:,1].max()),1))
for l in Q['legs']: g=np.hypot(np.clip(abs(F[:,0]-l['x'])-l['size']/2,0,None),np.clip(abs(F[:,2]-l['z'])-l['size']/2,0,None)).min(); ok('stand leg clears the feet, stands under the ring, inside the boat',g>1 and abs(np.hypot(l['x']-U['centre_x'],l['z'])-Q['ring']['radius'])<4 and inner(l['x'],Q['deck_y'])>abs(l['z'])+3,round(float(g),1))
ok('drum fits between the planks',min(inner(x,y) for x in(320,345,370) for y in(18,37,40))>U['body_radius_greatest'],round(min(inner(x,37) for x in(320,345,370))-U['body_radius_greatest'],1))
P=V[:]+[C['rowers'][3]['x'],22,0]; a=P[(P[:,1]>U['body_bottom_y'])&(P[:,1]<U['skin_top_y']+5)]; a=np.c_[a[:,0],-a[:,2]+C['rowers'][3]['z']]; ok('drum clear of the front rower and his paddle',np.hypot(a[:,0]-U['centre_x'],a[:,1]).min()>U['body_radius_greatest'],round(float(np.hypot(a[:,0]-U['centre_x'],a[:,1]).min()-U['body_radius_greatest']),1))
# 4 paddle and water
p=S['paddle']; k=p['stroke']; ok('water is 12 below the seat',k['seat_y']-W==k['water_below_seat']==12 and k['seat_y']==S['thwarts']['top_y'])
dep=W-(k['seat_y']+k['deepest_tip'][1]); tip=V[pad][:,1].min()+22; ok('paddle tip goes under water from the seat',42<=dep<=47 and abs((W-tip)-dep)<1.5,'depth %.0f in the spec, %.1f in the motion; blade %d long'%(dep,W-tip,p['blade']['length']))
ok('at the catch the tip is already in the water',k['seat_y']+k['catch_tip'][1]<W,W-(22+k['catch_tip'][1])); ok('blade widths',abs(2*max(p['blade']['half_width_from_shoulder_to_tip'])-p['blade']['width'])<.01 and p['blade']['length']+p['hands_apart']<p['length_grip_to_tip'])
def rod(ax,L0,L1,rad,o,m): 
    u=np.arange(L0,L1,2.); P=(ax[:,None,0]+ax[:,None,1]*u[None,:,None]/100).reshape(-1,3); return np.c_[P[:,0]+o['x'],P[:,1]+o['y'],P[:,2]*m+o['z']]
for r in C['rowers']:
    P=rod(AX['paddle'],0,117,0,r,1 if r['paddles_to']=='starboard' else -1); P=P[P[:,1]<60]; g=gaps(P)[0]; ok(r['name']+' whole paddle shaft clear of rail and planks',g[0]-1.8>.6,(round(g[0]-1.8,1),g[1:]))
# 5 steersman and oar
O=S['steering_oar']; h,v,t=[np.array(O[x]) for x in('handle_end','pivot','tip')]; ok('oar length matches its end points',abs(np.linalg.norm(t-h)-O['length'])<1,round(float(np.linalg.norm(t-h)),1)); u=(t-h)/np.linalg.norm(t-h); ok('pivot lies on the oar',np.linalg.norm(np.cross(v-h,u))<1); ok('oar blade reaches the water',W-t[1]>30,W-t[1])
A=place('Steersman',C['steersman'],1); AB=Z['Steersman_bones'][Z['Steersman_b']].astype(str); sk=Z['Steersman_mats'][Z['Steersman_m']].astype(str)=='Palette'; OR=rod(AX['oar'],0,309,0,C['steersman'],1); g=gaps(OR[(OR[:,1]<90)&(OR[:,0]>-600)],2); ok('oar shaft clears the stern through its swing',g[0][0]-2.6>0 and g[1] is None,(round(g[0][0]-2.6,1),g))
f=A[np.isin(AB,['foot.L','foot.R','toe.L','toe.R'])&sk]; d=fl['steersman deck']; k=min(inner(f[:,0].min(),d['top_y']),inner(f[:,0].max(),d['top_y'])); ok('steersman stands on his deck, inside the boat',abs(f[:,1].min()-d['top_y'])<=1 and d['x_from']<=f[:,0].min() and f[:,0].max()<=d['x_to'] and k>abs(f[:,2]).max(),'foot edge %.1f, inner planks %.1f'%(abs(f[:,2]).max(),k))
body=~np.isin(AB,['oar','cord','motor','prop']); g=gaps(A[body&sk&(A[:,1]<60)]); ok('steersman body clear of planks',(g[1] is None or g[1][0]>0) and (g[0] is None or g[0][0]>0),g); ok('crutch reaches from the plank to the pivot',abs(outer(O['pivot'][0],40)-0+0)>0 and abs(sect(-537)[-1,0]+O['crutch']['reach_from_plank']-v[2])<.3)
# 6 flag, tail, head, lanterns
f=S['flags']['team_flag']; ok('flag pole stands on the planks',0<=f['pole_bottom_y']-sect(f['pole_x'])[0,1]-T<8,round(float(f['pole_bottom_y']-sect(f['pole_x'])[0,1]-T),1)); o=OR; q=o[(o[:,1]>25)]; ok('oar and steersman clear of the pole',np.hypot(q[:,0]-f['pole_x'],q[:,2]).min()>f['pole_radius'] and np.hypot(A[body][:,0]-f['pole_x'],A[body][:,2]).min()>f['pole_radius'],np.round([np.hypot(q[:,0]-f['pole_x'],q[:,2]).min(),np.hypot(A[body][:,0]-f['pole_x'],A[body][:,2]).min()],1))
N=S['dragon_tail']; tl=np.array(N['line']); top=(tl[:,1]+tl[:,2]).max()+N['fin_height'][0]; ok('flag flies above the tail and the steersman',f['flag_top_y']-f['flag_height']>top and f['flag_top_y']-f['flag_height']>A[body][:,1].max(),'flag from %d, tail to %.0f, head to %.0f'%(f['flag_top_y']-f['flag_height'],top,A[body][:,1].max()))
ok('tail root and neck root fit in the hull',tl[0,2]<=sect(tl[0,0])[-1,0] and S['dragon_head']['neck_line'][0][2]<=sect(500)[-1,0]-T,(round(float(sect(tl[0,0])[-1,0]),1),round(float(sect(500)[-1,0]-T),1))); q=o[(abs(o[:,0]-tl[0,0])<30)]; ok('oar clears the tail root',min(np.hypot(q[:,1]-np.interp(-q[:,0],-tl[:2,0],tl[:2,1]),q[:,2]))>tl[0,2],round(float(min(np.hypot(q[:,1]-np.interp(-q[:,0],-tl[:2,0],tl[:2,1]),q[:,2]))-tl[0,2]),1))
E_=S['dragon_head']; j,s=E_['head_joint'],E_['snout_tip']; r=np.hypot(s['x']-j['x'],s['y']-j['y']); ok('snout reaches the prize point',r<E_['size']['back_of_skull_to_snout']<r+30 and abs(np.degrees(np.arctan2(j['y']-s['y'],s['x']-j['x']))-j['pitch_down'])<6,(round(r,1),round(float(np.degrees(np.arctan2(j['y']-s['y'],s['x']-j['x']))),1)))
nk=np.array(E_['neck_line']); ok('neck meets the head',np.hypot(*(nk[-1,:2]-[j['x'],j['y']]))<nk[-1,2]+15); ok('drummer back clear of the neck',D[:,0].max()<nk[0,0]-nk[0,2],round(float(nk[0,0]-nk[0,2]-D[:,0].max()),1))
G=S['lanterns']; x,y,z=G['bow_pair'][0]; i=nk[abs(nk[:,1]-y).argmin()]; ok('lanterns hang clear of the neck and under their yard',abs(z)-G['radius']>i[2] and G['yard']['y']-y>=G['height']/2+G['yard']['radius'] and G['yard']['length']/2>abs(z),abs(z)-G['radius']-i[2])
for a,b in S['flags']['bow_pennants']['poles']: ok('pennant pole clear of neck and drummer',a>D[:,0].max()+2 and np.hypot(a-500,b)>27 and inner(a,30)>abs(b),round(inner(a,30),1))
b=S['reserved']['motor_box']; ok('motor box clears the steersman feet and Seat0',b['x_from']>=fl['steersman deck']['x_to'] and b['x_to']<=min(t['x_from'] for t in S['thwarts']['list']),(b['x_to'],min(t['x_from'] for t in S['thwarts']['list'])))
# 7 floating
ys=np.linspace(-25,W,71); xs=np.arange(-598,600,4); vol=sum(np.trapezoid(2*np.clip([outer(x,y) for y in ys],0,None),ys) for x in xs)*4/1e6; ok('water volume as written in known_differences',abs(vol-1.9)<.1,round(float(vol),2)); y2=ys[::-1]
for dy in np.arange(0,30,.5):
    q=np.linspace(-25,W-dy,40); vv=sum(np.trapezoid(2*np.clip([outer(x,y) for y in q],0,None),q) for x in xs[::3])*12/1e6
    if vv<.8: print('     a real 800 kg boat of this shape floats %.1f cm higher'%dy); break
area=sum(np.hypot(*np.diff(sect(x),axis=0).T).sum()*2 for x in xs)*4/1e4; print('     plank area %.1f m2, planks at 450 kg/m3: %.0f kg'%(area,area*T/100*450)); print('FAILED' if bad else 'ALL CHECKS PASS',bad)
