"""NASA-based North America 8K composite. Run: python build_nasa_earth.py
Dependencies: pip install numpy pillow opencv-python requests
Sources: NASA Earth Observatory Blue Marble July 2004; Black Marble 2016.
Earth surface and nightlight positions are based on NASA observed composites.
Sky/satellite/sun are retained from an illustrated background, NOT NASA photographs.
"""
import os, math, time
from pathlib import Path
import requests, numpy as np, cv2
from PIL import Image, ImageFilter

ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'NASA_source_data'; CACHE.mkdir(exist_ok=True)
OUT=ROOT/'North_America_NASA_composite_8K.png'
BG=ROOT/'illustrated_satellite_background.png'
BLUE_URL='https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography/july/world.topo.200407.3x21600x10800.jpg'
NIGHT_URL='https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/144000/144898/BlackMarble_2016_3km.jpg'
W,H=7680,4608

def fetch(url, filename):
    dst=CACHE/filename
    if dst.is_file() and dst.stat().st_size>500_000: return dst
    print('Downloading', url)
    with requests.get(url,stream=True,timeout=(30,150),headers={'User-Agent':'Mozilla/5.0 (NASA research visualization)'}) as r:
        r.raise_for_status()
        with open(dst.with_suffix('.part'),'wb') as f:
            for b in r.iter_content(chunk_size=2*1024*1024):
                if b: f.write(b)
    dst.with_suffix('.part').replace(dst)
    return dst

# Preserves the previously approved satellite and sunlight composition.
if BG.exists():
    scene=np.asarray(Image.open(BG).convert('RGB').resize((W,H),Image.Resampling.LANCZOS)).copy()
else:
    scene=np.zeros((H,W,3),np.uint8)
    scene[:]=[3,9,24]

blue=cv2.imread(str(fetch(BLUE_URL,'blue_marble_july_2004.jpg')),cv2.IMREAD_COLOR)
night=cv2.imread(str(fetch(NIGHT_URL,'black_marble_2016.jpg')),cv2.IMREAD_COLOR)
if blue is None or night is None: raise RuntimeError('Cannot read NASA images')
print('NASA maps loaded:',blue.shape,night.shape)

# The sphere is rendered into the composition using an orthographic projection.
# Approximate orbital camera aimed at 45N, 104W, rotated for Arctic prominence.
lat0,lon0=np.radians([46.,-107.]); roll=np.radians(-8.)
east=np.array([-np.sin(lon0),np.cos(lon0),0.],dtype=np.float32)
north=np.array([-np.sin(lat0)*np.cos(lon0),-np.sin(lat0)*np.sin(lon0),np.cos(lat0)],dtype=np.float32)
forward=np.array([np.cos(lat0)*np.cos(lon0),np.cos(lat0)*np.sin(lon0),np.sin(lat0)],dtype=np.float32)
E=east*np.cos(roll)+north*np.sin(roll)
N=-east*np.sin(roll)+north*np.cos(roll)
# Globe center lies below frame, yielding the familiar curved northern horizon.
cx,cy,R=3900.,5720.,5640.
# Direction to Sun in camera coordinates: sunlight enters from upper right.
sun=np.array([.80,.20,.38],np.float32); sun/=np.linalg.norm(sun)

# Retain only the sky/background outside globe, including satellite and sun.
# Seam-free atmosphere and planet are rendered with anti-aliased limb.
x=np.arange(W,dtype=np.float32)[None,:]
for y0 in range(0,H,160):
    y1=min(y0+160,H)
    yy=np.arange(y0,y1,dtype=np.float32)[:,None]
    sx=(x-cx)/R; sy=(cy-yy)/R
    rr=sx*sx+sy*sy
    m=rr<=1
    sz=np.sqrt(np.maximum(1-rr,0))
    xx=sx*E[0]+sy*N[0]+sz*forward[0]
    xy=sx*E[1]+sy*N[1]+sz*forward[1]
    xz=sx*E[2]+sy*N[2]+sz*forward[2]
    longitude=np.arctan2(xy,xx)
    latitude=np.arcsin(np.clip(xz,-1,1))
    u=((longitude/(2*np.pi)+.5)*blue.shape[1]).astype(np.float32)
    v=((.5-latitude/np.pi)*blue.shape[0]).astype(np.float32)
    nu=u/blue.shape[1]*night.shape[1]
    nv=v/blue.shape[0]*night.shape[0]
    daypix=cv2.remap(blue,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP).astype(np.float32)[:,:,::-1]
    nightpix=cv2.remap(night,nu,nv,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP).astype(np.float32)[:,:,::-1]
    # Night illumination is zero in daylight; soft 0.035-wide dawn/dusk transition.
    cosine=sx*sun[0]+sy*sun[1]+sz*sun[2]
    day=np.clip((cosine+.035)/.075,0,1)
    irradiance=np.maximum(cosine,0)**.43
    daylight=daypix*(.31+.78*irradiance[...,None])
    # Black Marble color includes faint dark surface and observed light emission.
    nighttime=nightpix*1.22
    rgb=daylight*day[...,None]+nighttime*(1-day[...,None])
    # Subtle atmospheric bright blue limb, restricted to the outer few pixels.
    limb=np.power(np.clip(1-sz,0,1),15)
    rgb+=limb[...,None]*np.array([10,50,88],np.float32)
    edge=np.clip((1-rr)*R/2.,0,1) # antialias planetary edge
    alpha=(m*edge)[...,None]
    prev=scene[y0:y1].astype(np.float32)
    scene[y0:y1]=np.clip(prev*(1-alpha)+rgb*alpha,0,255).astype(np.uint8)
    print(f'Projected {y1}/{H} rows',end='\r')

# Put the original illustrated satellite back over the globe in the upper right.
# The ROI has nearly-black sky; a feathered compositing mask avoids a hard rectangle.
if BG.exists():
    original=np.asarray(Image.open(BG).convert('RGB').resize((W,H),Image.Resampling.LANCZOS))
    # Satellite + scanner occupy the upper right, while the Earth below stays NASA-based.
    # In original background, satellite is around x=5900..6900, y=350..1050.
    ax0,ay0,ax1,ay1=5630,290,7030,1020
    Y,X=np.mgrid[ay0:ay1,ax0:ax1]
    ellipse=((X-6290)/710)**2+((Y-555)/360)**2
    mask=np.clip((1.05-ellipse)*10,0,1)[...,None].astype(np.float32)
    p=scene[ay0:ay1].astype(np.float32)
    p[:,ax0:ax1]=p[:,ax0:ax1]*(1-mask)+original[ay0:ay1,ax0:ax1]*mask
    scene[ay0:ay1]=p.clip(0,255).astype(np.uint8)

Image.fromarray(scene).save(OUT,optimize=False,compress_level=2)
print('\nSaved:',OUT,OUT.stat().st_size/1024**2,'MiB')
print('Data provenance: Blue Marble July 2004; Black Marble 2016; illustrated sky/satellite.')
