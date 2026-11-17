import sys, numpy as np, tifffile, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
import cartopy.crs as ccrs, cartopy.feature as cfeature, cartopy.io.shapereader as shp
from shapely.geometry import box
from shapely.ops import unary_union
from PIL import Image, ImageDraw
D='/Users/pupu/Desktop/web/data4figure/pt_20260405_ep65_ft_ep45/'
OUT=sys.argv[1]; H=int(sys.argv[2])
plt.rcParams['font.family']=['Arial']
PC=ccrs.PlateCarree(); EE=ccrs.EqualEarth()
def load(kind,h,step=2):
    a=tifffile.imread(f'{D}LE_{kind}_avg_{h:02d}.tif')[::step,::step].astype('float32')
    return a[::-1] if kind=='ERA5' else a   # ERA5 tiffs are stored south-up

# ---- regions from Natural Earth countries (Russia east of 60E counted as Asia) ----
recs=list(shp.Reader(shp.natural_earth('50m','cultural','admin_0_countries')).records())
def cont(name): return [r.geometry for r in recs if r.attributes['CONTINENT']==name]
rus=[r.geometry for r in recs if r.attributes['ADMIN']=='Russia'][0]
REG={'Asia':unary_union(cont('Asia')+[rus.intersection(box(60,0,180,90)),rus.intersection(box(-180,0,-168,90))]),
     'North America':unary_union(cont('North America'))}
ST=4; RES=0.05*ST; W,Hh=7200//ST,3000//ST
def rasterize(geom):
    im=Image.new('1',(W,Hh),0); d=ImageDraw.Draw(im)
    for g in getattr(geom,'geoms',[geom]):
        d.polygon([((x+180)/RES,(90-y)/RES) for x,y in g.exterior.coords],fill=1)
    return np.array(im,bool)
MASK={k:rasterize(g) for k,g in REG.items()}
wlat=np.cos(np.deg2rad(90-RES/2-RES*np.arange(Hh)))[:,None]*np.ones((1,W))
def rmean(a,m):
    ok=m&np.isfinite(a); return float((a[ok]*wlat[ok]).sum()/wlat[ok].sum())
series={r:{k:[rmean(load(k,h,ST),MASK[r]) for h in range(24)] for k in ('pred','ERA5')} for r in REG}
pred,era=load('pred',H),load('ERA5',H)

bg='#0d1b1e'; ink='#eaf2ef'; mute='#8fa5a3'; grid='#28423f'; c1='#ffb454'; c2='#5cc8ff'
cm=LinearSegmentedColormap.from_list('t',['#12292c','#1f5a55','#2f9c7a','#8fd36b','#f3f59a']); n=Normalize(0,250)
YMAX=np.ceil(max(max(v) for r in series.values() for v in r.values())/20)*20

def mapax(fig,rect,arr,outline=False):
    ax=fig.add_axes(rect,projection=EE); ax.set_extent([-180,180,-60,90],PC)
    ax.patch.set_facecolor(bg)                     # ocean = page background
    ax.add_feature(cfeature.LAND.with_scale('110m'),facecolor='#12292c',edgecolor='none',zorder=1)
    im=ax.imshow(arr,extent=[-180,180,-60,90],transform=PC,origin='upper',cmap=cm,norm=n,zorder=2,interpolation='nearest')
    ax.coastlines('110m',linewidth=0.45,color='#587472',zorder=3)
    if outline:
        ax.add_geometries([p for g in REG.values() for p in g.geoms if p.area>20],PC,facecolor='none',edgecolor='#c9d6d3',linewidth=0.55,alpha=0.55,zorder=4)
    ax.spines['geo'].set_visible(False)   # no globe outline
    return im
def chart(fig,rect,region,xlabel=True):
    ax=fig.add_axes(rect,facecolor=bg); hrs=np.arange(24)
    for k,c in (('ERA5',c2),('pred',c1)):
        y=series[region][k]
        ax.plot(hrs,y,color=c,lw=2,alpha=0.3); ax.plot(hrs[:H+1],y[:H+1],color=c,lw=2.6)
        ax.plot(H,y[H],'o',color=c,ms=9,mec=bg,mew=2,zorder=5)
    ax.axvline(H,color=mute,lw=0.8,alpha=0.6)
    ax.set_xlim(0,23); ax.set_ylim(-5,YMAX); ax.set_yticks(np.arange(0,YMAX+1,40))
    ax.set_xticks(range(0,24,3)); ax.set_xticklabels([f'{h:02d}' for h in range(0,24,3)])
    ax.tick_params(colors=mute,labelsize=12,length=0); ax.grid(axis='y',color=grid,lw=0.6)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_title(region,color=ink,fontsize=18,weight='bold',loc='left',pad=10)
    ax.set_title('land mean, W m$^{-2}$',color=mute,fontsize=13,loc='right',pad=10)
    if xlabel: ax.set_xlabel('Hour (UTC)',color=mute,fontsize=12)
def cbar(fig,rect,im,label_top=False):
    cax=fig.add_axes(rect); cb=fig.colorbar(im,cax=cax,orientation='horizontal',extend='max')
    cb.outline.set_visible(False); cb.ax.tick_params(colors=mute,labelsize=12,length=0,pad=5)
    if label_top:
        cb.set_label('Latent heat flux  (W m$^{-2}$)',color=mute,fontsize=13,labelpad=8); cb.ax.xaxis.set_label_position('top')
def head(fig):
    fig.text(0.025,0.94,'Diurnal cycle of evapotranspiration',color=ink,fontsize=28,weight='bold',va='center')
    fig.text(0.975,0.94,f'{H:02d}:00 UTC',color=ink,fontsize=34,weight='bold',ha='right',va='center')
def tag(fig,x,y,t,c):
    fig.text(x,y,'●',color=c,fontsize=14,va='center'); fig.text(x+0.017,y,t,color=ink,fontsize=21,weight='bold',va='center')

def L1():   # maps on top, the two regional charts below
    fig=plt.figure(figsize=(16,9),dpi=120,facecolor=bg); head(fig)
    for x,arr,t,c in ((0.025,pred,'Our model',c1),(0.515,era,'ERA5-Land',c2)):
        im=mapax(fig,[x,0.445,0.46,0.39],arr); tag(fig,x+0.01,0.855,t,c)
    cbar(fig,[0.43,0.405,0.2,0.014],im)
    fig.text(0.42,0.412,'Latent heat flux  (W m$^{-2}$)',color=mute,fontsize=13,ha='right',va='center')
    chart(fig,[0.06,0.085,0.4,0.2],'Asia'); chart(fig,[0.555,0.085,0.4,0.2],'North America')
    fig.savefig(f'{OUT}/D1_maps_over_charts_{H:02d}.png',facecolor=bg); plt.close(fig)
def L2():   # maps stacked left, charts stacked right, regions outlined
    fig=plt.figure(figsize=(16,9),dpi=120,facecolor=bg); head(fig)
    for y,arr,t,c in ((0.465,pred,'Our model',c1),(0.035,era,'ERA5-Land',c2)):
        im=mapax(fig,[0.015,y,0.56,0.405],arr,outline=True); tag(fig,0.03,y+0.03,t,c)
    cbar(fig,[0.635,0.8,0.33,0.014],im,label_top=True)
    chart(fig,[0.635,0.455,0.33,0.22],'Asia',xlabel=False); chart(fig,[0.635,0.1,0.33,0.22],'North America')
    fig.savefig(f'{OUT}/D2_final_example_{H:02d}.png',facecolor=bg); plt.close(fig)
L2(); print('ok',YMAX,{r:[round(max(v)) for v in s.values()] for r,s in series.items()})
