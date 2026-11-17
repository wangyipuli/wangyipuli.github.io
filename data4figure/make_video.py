"""Render the 24-hour ET video (style D2): python3 make_video.py [test]"""
import sys, numpy as np, tifffile, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
import cartopy.crs as ccrs, cartopy.feature as cfeature, cartopy.io.shapereader as shp
from shapely.ops import unary_union
from PIL import Image, ImageDraw
import imageio_ffmpeg
D='/Users/pupu/Desktop/web/data4figure/pt_20260405_ep65_ft_ep45/'
OUT='/Users/pupu/Desktop/web/data4figure/ET_diurnal_cycle_web.mp4'
FPS=30; PER_HOUR=15            # 24 h -> 12 s
TEST=len(sys.argv)>1
plt.rcParams['font.family']=['Arial']
PC=ccrs.PlateCarree(); EE=ccrs.EqualEarth()
def load(kind,h):
    a=tifffile.imread(f'{D}LE_{kind}_avg_{h:02d}.tif').astype('float32')
    return a[::-1] if kind=='ERA5' else a   # ERA5 tiffs are stored south-up

# ---- regions (Natural Earth: subregion 'Eastern Asia', continent 'North America') ----
recs=list(shp.Reader(shp.natural_earth('50m','cultural','admin_0_countries')).records())
def geoms(field,name): return [r.geometry for r in recs if r.attributes[field]==name]
REG={'East & SE Asia':unary_union([r.geometry for r in recs if r.attributes['SUBREGION'] in ('Eastern Asia','South-Eastern Asia')
                                  and r.attributes['ADMIN']!='Indonesia']),
     'North America':unary_union([r.geometry for r in recs if r.attributes['CONTINENT']=='North America' and r.attributes['ADMIN']!='Greenland'])}
REG={k:(g if hasattr(g,'geoms') else type('G',(),{'geoms':[g]})()) for k,g in REG.items()}
W,Hh,RES=7200,3000,0.05
def rasterize(geom):
    im=Image.new('1',(W,Hh),0); d=ImageDraw.Draw(im)
    for g in getattr(geom,'geoms',[geom]):
        d.polygon([((x+180)/RES,(90-y)/RES) for x,y in g.exterior.coords],fill=1)
    return np.array(im,bool)
MASK={k:rasterize(g) for k,g in REG.items()}
wlat=(np.cos(np.deg2rad(90-RES/2-RES*np.arange(Hh)))[:,None]*np.ones((1,W))).astype('float32')
def rmean(a,m):
    ok=m&np.isfinite(a); return float((a[ok]*wlat[ok]).sum()/wlat[ok].sum())

bg='#0d1b1e'; ink='#eaf2ef'; mute='#8fa5a3'; grid='#28423f'; C={'pred':'#ffb454','ERA5':'#5cc8ff'}
cm=LinearSegmentedColormap.from_list('t',['#12292c','#1f5a55','#2f9c7a','#8fd36b','#f3f59a']); n=Normalize(0,250)
fig=plt.figure(figsize=(16,9),dpi=120,facecolor=bg)
fig.text(0.972,0.022,'© 2026 Wangyipu Li',color=mute,fontsize=15,ha='right',va='center')
clock=fig.text(0.972,0.925,'',color=ink,fontsize=42,weight='bold',ha='right',va='center')

# ---- maps: warp every hour to Equal Earth once, then only swap pixel data per frame ----
HOURS=[6,7] if TEST else range(24)
warped={}; ims={}; series={r:{k:{} for k in C} for r in REG}
for y,k,t in ((0.515,'pred','This study'),(0.015,'ERA5','ERA5-Land')):
    ax=fig.add_axes([0.0,y,0.6,0.47],projection=EE); ax.set_extent([-180,180,-60,90],PC)
    ax.patch.set_facecolor(bg); ax.spines['geo'].set_visible(False)
    ax.add_feature(cfeature.LAND.with_scale('110m'),facecolor='#12292c',edgecolor='none',zorder=1)
    for h in HOURS:
        a=load(k,h)
        for r in REG: series[r][k][h]=rmean(a,MASK[r])
        im=ax.imshow(a,extent=[-180,180,-60,90],transform=PC,origin='upper',cmap=cm,norm=n,zorder=2,
                     interpolation='nearest',regrid_shape=1100)
        warped[k,h]=np.ma.filled(np.ma.masked_invalid(im.get_array()).astype('float32'),np.nan)
        if h==HOURS[0]: ims[k]=im
        else: im.remove()
        print(k,h,flush=True)
    ax.add_geometries([p for g in REG.values() for p in g.geoms if p.area>2],PC,facecolor='none',
                      edgecolor='#c9d6d3',linewidth=0.8,alpha=0.55,zorder=4)
    fig.text(0.02,y+0.035,'●',color=C[k],fontsize=17,va='center')
    fig.text(0.04,y+0.035,t,color=ink,fontsize=27,weight='bold',va='center')
cax=fig.add_axes([0.67,0.775,0.3,0.018]); cb=fig.colorbar(ims['pred'],cax=cax,orientation='horizontal',extend='max')
cb.outline.set_visible(False); cb.ax.tick_params(colors=mute,labelsize=17,length=0,pad=6)
cb.set_label('Latent heat flux  (W m$^{-2}$)',color=mute,fontsize=18,labelpad=10); cb.ax.xaxis.set_label_position('top')

# ---- charts ----
if TEST:
    for r in REG:
        for k in C: series[r][k]={h:series[r][k].get(h,50+30*np.sin(h/4)) for h in range(24)}
S={r:{k:np.array([series[r][k][h%24] for h in range(25)]) for k in C} for r in REG}   # hour 24 wraps to 00
YMAX=np.ceil(max(v.max() for r in S.values() for v in r.values())/20+0.25)*20   # keep headroom above the peak
hrs=np.arange(25); art={}
for rect,r,xl in (([0.67,0.44,0.3,0.2],'East & SE Asia',False),([0.67,0.105,0.3,0.2],'North America',True)):
    ax=fig.add_axes(rect,facecolor=bg)
    for k in ('ERA5','pred'):
        ax.plot(hrs,S[r][k],color=C[k],lw=2.6,alpha=0.3)
        ln,=ax.plot([],[],color=C[k],lw=3.4); dot,=ax.plot([],[],'o',color=C[k],ms=12,mec=bg,mew=2,zorder=5)
        art[r,k]=(ln,dot)
    art[r,'v']=ax.axvline(0,color=mute,lw=0.8,alpha=0.6)
    ax.set_xlim(0,24); ax.set_ylim(-5,YMAX); ax.set_yticks(np.arange(0,YMAX+1,40))
    ax.set_xticks(range(0,25,6)); ax.set_xticklabels([f'{h:02d}' for h in range(0,25,6)])
    ax.tick_params(colors=mute,labelsize=17,length=0); ax.grid(axis='y',color=grid,lw=0.6)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_title(r,color=ink,fontsize=25,weight='bold',loc='left',pad=12)
    ax.set_title('land mean, W m$^{-2}$',color=mute,fontsize=16,loc='right',pad=12)
    if xl: ax.set_xlabel('Hour (UTC)',color=mute,fontsize=17)

def draw(t):                      # t = fractional UTC hour, 0 <= t < 24
    h0=int(t); f=t-h0; h1=(h0+1)%24
    for k in C:
        ims[k].set_data(np.ma.masked_invalid((1-f)*warped[k,h0]+f*warped[k,h1]))
    xs=np.append(hrs[:h0+1],t)
    for r in REG:
        for k in C:
            yt=(1-f)*S[r][k][h0]+f*S[r][k][h0+1]
            art[r,k][0].set_data(xs,np.append(S[r][k][:h0+1],yt)); art[r,k][1].set_data([t],[yt])
        art[r,'v'].set_xdata([t,t])
    clock.set_text(f'{h0:02d}:{int(round(f*60)):02d} UTC')
    fig.canvas.draw()
    return np.asarray(fig.canvas.buffer_rgba())[...,:3]

if TEST:
    Image.fromarray(draw(6.5)).save('/Users/pupu/Desktop/web/data4figure/style_previews/video_test_frame.png'); sys.exit()
wr=imageio_ffmpeg.write_frames(OUT,(1920,1080),fps=FPS,codec='libx264',pix_fmt_in='rgb24',pix_fmt_out='yuv420p',
                               macro_block_size=1,output_params=['-crf','17','-preset','slow','-movflags','+faststart'])
wr.send(None)
N=24*PER_HOUR
for i in range(N):
    wr.send(np.ascontiguousarray(draw(i/PER_HOUR)).tobytes())
    if i%30==0: print('frame',i,'/',N,flush=True)
wr.close(); print('wrote',OUT)
