# Paints the core's ground in GAME space: parks/river/building pads resampled from the Mapbox mosaic,
# streets drawn from the same centrelines the game drives on, at the game's widths, with sidewalks and lane paint.
import cv2, numpy as np, json, math
M=cv2.imread('tools/mosaic.png')[:,:,::-1].astype(np.int16); meta=json.load(open('tools/mosaic.json'))
REAL=json.loads(open('src/realmap.js').read()[len('const REAL='):-2]); x0,z0,x1,z1=REAL['core']
N=4096; ppu=N/max(x1-x0,z1-z0); LON0,LAT0=-86.44133,36.99317; WS=512*2**meta['Z']
# inverse map: texture px -> game -> meters -> lon/lat -> mosaic px
u=np.arange(N,dtype=np.float64); gx=x0+(u+.5)/ppu; gz=z0+(u+.5)/ppu; GX,GZ=np.meshgrid(gx,gz)
rg=np.hypot(GX,GZ); rm=-1200*np.log(np.clip(1-rg/600,1e-6,1)); k=np.where(rg>1e-6,rm/np.maximum(rg,1e-6),2)
mx=GX*k; mz=GZ*k; lon=LON0+mx/(math.cos(math.radians(LAT0))*111320); lat=LAT0-mz/110540
s=np.sin(np.radians(lat)); PX=((lon+180)/360*WS-meta['X0']).astype(np.float32); PY=((0.5-np.log((1+s)/(1-s))/(4*math.pi))*WS-meta['Y0']).astype(np.float32)
def warp(mask): return cv2.remap(mask.astype(np.float32),PX,PY,cv2.INTER_LINEAR,borderValue=0)>.5
r,g,b=M[:,:,0],M[:,:,1],M[:,:,2]
water=((r>=214)&(r<=224)&(abs(r-g)<=2)&(b>=r)).astype(np.uint8); water=cv2.morphologyEx(water,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
n,lab,st,_=cv2.connectedComponentsWithStats(water); water=np.isin(lab,[i for i in range(1,n) if st[i,4]>4000])
park=((b-r>=2)&(r>=230)&(r<=238)).astype(np.uint8); park=cv2.morphologyEx(park,cv2.MORPH_OPEN,np.ones((4,4),np.uint8))
bld=((r>=229)&(r<=234)&(abs(r-g)<=1)&(abs(r-b)<=1)).astype(np.uint8); bld=cv2.morphologyEx(bld,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
W_,P_,B_=warp(water),warp(park),warp(cv2.dilate(bld,np.ones((5,5),np.uint8)))
rng=np.random.default_rng(3); noise=cv2.resize(cv2.GaussianBlur(rng.normal(0,1,(N//16,N//16)).astype(np.float32),(0,0),2),(N,N)); fine=rng.normal(0,1,(N,N)).astype(np.float32)
img=np.zeros((N,N,3),np.float32)
def fill(m,c,nz=0,fz=0):
    for i in range(3): img[:,:,i][m]=c[i]+(noise[m]*nz if nz else 0)+(fine[m]*fz if fz else 0)
fill(np.ones((N,N),bool),(100,158,72),9,3)
fill(P_,(84,152,64),7,3)
fill(B_,(168,164,156),0,3)                      # lots / pads around buildings
fill(W_,(48,112,156),4)
bank=cv2.dilate(W_.astype(np.uint8),np.ones((15,15),np.uint8)).astype(bool)&~W_; fill(bank,(126,138,98),0,3)
# streets from the shared centrelines, game widths
T=lambda pts: (np.array([[(p[0]-x0)*ppu,(p[1]-z0)*ppu] for p in pts])*16).astype(np.int32)
W={'hwy':16,'major':10,'street':7,'res':5.5,'square':7}
side=np.zeros((N,N),np.uint8); asph=np.zeros((N,N),np.uint8); paint=np.zeros((N,N),np.uint8); edge=np.zeros((N,N),np.uint8)
inC=lambda p: x0-30<p[0]<x1+30 and z0-30<p[1]<z1+30
roads=[r_ for r_ in REAL['roads'] if any(inC(p) for p in r_['pts'])]
for r_ in roads:
    w=W.get(r_['kind'],7)*ppu; pts=T(r_['pts'])
    cv2.polylines(side,[pts],False,255,int(w+4.6*ppu),cv2.LINE_AA,4)
for r_ in roads:
    w=W.get(r_['kind'],7)*ppu; pts=T(r_['pts']); cv2.polylines(asph,[pts],False,255,int(w),cv2.LINE_AA,4)
    if r_['kind'] in ('major','hwy'): cv2.polylines(paint,[pts],False,255,max(2,int(.45*ppu)),cv2.LINE_AA,4)
sd=side>127; ap=asph>127
fill(sd,(208,205,198),0,4)
curb=cv2.dilate(asph,np.ones((5,5),np.uint8))>127; fill(curb&~ap,(150,148,144))
fill(ap,(54,58,66),3,5)
pm=(paint>110)&ap; fill(pm,(232,186,52))
img=np.clip(img,0,255).astype(np.uint8)
cv2.imwrite('tools/ground.jpg',img[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,80])
json.dump({'x0':x0,'z0':z0,'size':N/ppu},open('tools/ground.json','w')); open('src/ground.js','w').write('const GROUNDBOX='+json.dumps({'x0':x0,'z0':z0,'size':N/ppu})+';\n'); print(N/ppu)
