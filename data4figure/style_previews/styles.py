import sys, numpy as np, tifffile, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize, TwoSlopeNorm
import cartopy.crs as ccrs, cartopy.feature as cfeature
D='/Users/pupu/Desktop/web/data4figure/pt_20260405_ep65_ft_ep45/'
OUT=sys.argv[1]; H=int(sys.argv[2]) if len(sys.argv)>2 else 8
plt.rcParams['font.family']=['Arial']
PC=ccrs.PlateCarree(); EE=ccrs.EqualEarth()
def load(kind,h,step=2):
    a=tifffile.imread(f'{D}LE_{kind}_avg_{h:02d}.tif')[::step,::step].astype('float32')
    return a[::-1] if kind=='ERA5' else a  # ERA5 tiffs are stored south-up
lat=np.arange(90,-60,-0.05)[::8]+0.0; w=np.cos(np.deg2rad(lat))[:,None]
def gmean(a):
    m=np.isfinite(a); return np.nansum(a*w)/np.sum(m*w)
series={k:[gmean(load(k,h,8)) for h in range(24)] for k in ('pred','ERA5')}
pred,era=load('pred',H),load('ERA5',H)
VMAX=250
def mapax(fig,rect,arr,cmap,norm,ocean,land,coast,edge):
    ax=fig.add_axes(rect,projection=EE)
    ax.set_extent([-180,180,-60,90],PC)
    ax.patch.set_facecolor(ocean)
    ax.add_feature(cfeature.LAND.with_scale('110m'),facecolor=land,edgecolor='none',zorder=1)
    im=ax.imshow(arr,extent=[-180,180,-60,90],transform=PC,origin='upper',cmap=cmap,norm=norm,zorder=2,interpolation='nearest')
    ax.coastlines('110m',linewidth=0.45,color=coast,zorder=3)
    ax.spines['geo'].set_edgecolor(edge); ax.spines['geo'].set_linewidth(0.8)
    return ax,im
def cbar(fig,rect,im,ink,label,ticks=None,orient='horizontal'):
    cax=fig.add_axes(rect); cb=fig.colorbar(im,cax=cax,orientation=orient,extend='max' if ticks is None else 'both',ticks=ticks)
    cb.outline.set_visible(False); cb.ax.tick_params(colors=ink,labelsize=13,length=0,pad=6)
    cb.set_label(label,color=ink,fontsize=14,labelpad=8); return cb
LBL='Latent heat flux  (W m$^{-2}$)'

# ---------- A: Observatory (dark, magma, side by side) ----------
def A():
    bg='#0a0c12'; ink='#e8e6e1'; mute='#8b8f9a'
    fig=plt.figure(figsize=(16,9),dpi=120,facecolor=bg); n=Normalize(0,VMAX)
    for x,arr,t in ((0.025,pred,'Our model'),(0.515,era,'ERA5-Land')):
        ax,im=mapax(fig,[x,0.25,0.46,0.5],arr,'magma',n,'#11141d','#000004','#565a66','#2a2e3a')
        fig.text(x+0.005,0.74,t,color=ink,fontsize=24,ha='left',va='top',weight='bold')
    fig.text(0.025,0.925,'Diurnal cycle of evapotranspiration',color=ink,fontsize=30,weight='bold')
    fig.text(0.025,0.875,'Hourly mean latent heat flux over land',color=mute,fontsize=17)
    fig.text(0.975,0.895,f'{H:02d}:00',color=ink,fontsize=54,weight='bold',ha='right',va='center')
    fig.text(0.975,0.84,'UTC',color=mute,fontsize=17,ha='right')
    cbar(fig,[0.3,0.14,0.4,0.022],im,mute,LBL)
    fig.savefig(OUT+'/A_observatory.png',facecolor=bg); plt.close(fig)

# ---------- B: Paper (light, stacked, left text rail) ----------
def B():
    bg='#fbfaf7'; ink='#1c1c1a'; mute='#6d6b66'
    fig=plt.figure(figsize=(16,9),dpi=120,facecolor=bg); n=Normalize(0,VMAX)
    for y,arr,t in ((0.515,pred,'Our model'),(0.03,era,'ERA5-Land')):
        ax,im=mapax(fig,[0.33,y,0.65,0.455],arr,'YlGnBu',n,'#eef0ee','#fffff0','#55554f','#c9c7c0')
        fig.text(0.335,y+0.445,t,color=ink,fontsize=21,ha='left',va='top',weight='bold')
    fig.text(0.035,0.9,'Diurnal cycle of\nevapotranspiration',color=ink,fontsize=30,weight='bold',va='top',linespacing=1.15)
    fig.text(0.035,0.735,'Hourly mean latent heat\nflux over land',color=mute,fontsize=16,va='top')
    fig.text(0.035,0.47,f'{H:02d}:00',color=ink,fontsize=66,weight='bold',va='center')
    fig.text(0.037,0.39,'UTC',color=mute,fontsize=17)
    cbar(fig,[0.037,0.14,0.2,0.022],im,mute,LBL)
    fig.savefig(OUT+'/B_paper.png',facecolor=bg); plt.close(fig)

# ---------- C: Triptych (light, model / ERA5 / difference) ----------
def C():
    bg='#ffffff'; ink='#16181d'; mute='#666b75'
    fig=plt.figure(figsize=(16,9),dpi=120,facecolor=bg); n=Normalize(0,VMAX)
    cm=LinearSegmentedColormap.from_list('le',['#f4f1ea','#f6d98b','#ee9b4a','#d2553f','#8f2244','#3f1037'])
    for x,arr,t in ((0.02,pred,'Our model'),(0.51,era,'ERA5-Land')):
        ax,im=mapax(fig,[x,0.47,0.47,0.4],arr,cm,n,'#eef1f4','#f4f1ea','#4a4e57','#c8ccd3')
        fig.text(x+0.235,0.875,t,color=ink,fontsize=20,ha='center',weight='bold')
    dn=TwoSlopeNorm(0,-80,80)
    dcm=LinearSegmentedColormap.from_list('d',['#1f4e8c','#6f9fd0','#e9e9e6','#e0906a','#a8322a'])
    ax,imd=mapax(fig,[0.265,0.035,0.47,0.4],pred-era,dcm,dn,'#eef1f4','#e9e9e6','#4a4e57','#c8ccd3')
    fig.text(0.5,0.44,'Model − ERA5-Land',color=ink,fontsize=20,ha='center',weight='bold')
    fig.text(0.02,0.94,'Diurnal cycle of evapotranspiration',color=ink,fontsize=28,weight='bold',va='center')
    fig.text(0.98,0.94,f'{H:02d}:00 UTC',color=ink,fontsize=34,weight='bold',ha='right',va='center')
    cbar(fig,[0.05,0.2,0.17,0.02],im,mute,LBL)
    cbar(fig,[0.78,0.2,0.17,0.02],imd,mute,'Difference  (W m$^{-2}$)',ticks=[-80,-40,0,40,80])
    fig.savefig(OUT+'/C_triptych.png',facecolor=bg); plt.close(fig)

# ---------- D: Pulse (dark teal, maps + global-mean curve) ----------
def Dd():
    bg='#0d1b1e'; ink='#eaf2ef'; mute='#8fa5a3'; c1='#ffb454'; c2='#5cc8ff'
    fig=plt.figure(figsize=(16,9),dpi=120,facecolor=bg); n=Normalize(0,VMAX)
    cm=LinearSegmentedColormap.from_list('t',['#12292c','#1f5a55','#2f9c7a','#8fd36b','#f3f59a'])
    for x,arr,t,c in ((0.025,pred,'Our model',c1),(0.515,era,'ERA5-Land',c2)):
        ax,im=mapax(fig,[x,0.36,0.46,0.47],arr,cm,n,'#0a1517','#12292c','#587472','#28423f')
        fig.text(x+0.012,0.845,'●',color=c,fontsize=15,va='center'); fig.text(x+0.03,0.845,t,color=ink,fontsize=22,weight='bold',va='center')
    fig.text(0.025,0.93,'Diurnal cycle of evapotranspiration',color=ink,fontsize=28,weight='bold',va='center')
    fig.text(0.975,0.93,f'{H:02d}:00 UTC',color=ink,fontsize=34,weight='bold',ha='right',va='center')
    ax=fig.add_axes([0.07,0.075,0.56,0.225],facecolor=bg)
    hrs=np.arange(24)
    for k,c in (('pred',c1),('ERA5',c2)):
        ax.plot(hrs,series[k],color=c,lw=2.2,alpha=0.35)
        ax.plot(hrs[:H+1],series[k][:H+1],color=c,lw=2.6)
        ax.plot(H,series[k][H],'o',color=c,ms=9,mec=bg,mew=2)
    ax.axvline(H,color=mute,lw=0.8,alpha=0.6)
    ax.set_xlim(0,23); ax.set_xticks(range(0,24,3)); ax.set_xticklabels([f'{h:02d}' for h in range(0,24,3)])
    ax.tick_params(colors=mute,labelsize=12,length=0); ax.grid(axis='y',color='#28423f',lw=0.6)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_title('Global land mean  (W m$^{-2}$)',color=mute,fontsize=14,loc='left',pad=8)
    ax.set_xlabel('Hour (UTC)',color=mute,fontsize=12)
    cbar(fig,[0.71,0.19,0.25,0.022],im,mute,LBL)
    fig.savefig(OUT+'/D_pulse.png',facecolor=bg); plt.close(fig)
A();B();C();Dd(); print('done', series['pred'][H], series['ERA5'][H])
