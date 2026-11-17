"""North America from orbit, real NASA surface on the illustrated sky/satellite.

Run:  python build_nasa_earth_v2.py            -> 7680x4608 PNG (500 m NASA tiles)
      python build_nasa_earth_v2.py --date=2020-07-31   -> same, with that day's clouds (separate file)
      python build_nasa_earth_v2.py --preview  -> 1920x1152 quick look (global maps only)

Surface:      NASA Blue Marble Next Generation w/ topography and bathymetry, July 2004 (500 m tiles A1/B1)
Clouds:       NASA GIBS, VIIRS (Suomi NPP) corrected-reflectance true colour of a single day (CLOUD_DATE)
City lights:  NASA Black Marble 2016 (500 m tiles A1/B1)
Sky, sun, satellite and scan cone are kept from the illustrated background (not NASA data).
Lighting is schematic: night lights and the day surface are not from the same moment.
"""
import sys
from pathlib import Path
import numpy as np, cv2, requests
from PIL import Image

PREVIEW = '--preview' in sys.argv
ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'NASA_source_data'; CACHE.mkdir(exist_ok=True)
BG_CANDIDATES = [ROOT.parent / 'image' / 'earth.png', ROOT / 'illustrated_satellite_background.png']
W, H = (1920, 1152) if PREVIEW else (7680, 4608)


BM = 'https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography/july/'
BMB = BM.replace('bmng-topography/', 'bmng-topography-bathymetry/')   # same land, plus ocean-floor relief
NL = 'https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/144000/144898/'
os_env = __import__('os'); os_env.environ.setdefault('OPENCV_IO_MAX_IMAGE_PIXELS', str(2**31))


def fetch(url, name, min_size=500_000):
    dst = CACHE / name
    if dst.is_file() and dst.stat().st_size > min_size:
        return dst
    print('Downloading', url, flush=True)
    part = dst.with_suffix('.part')
    with requests.get(url, stream=True, timeout=(30, 300), headers={'User-Agent': 'Mozilla/5.0'}) as r:
        r.raise_for_status()
        with open(part, 'wb') as f:
            for b in r.iter_content(4 << 20):
                f.write(b)
    part.replace(dst)
    return dst


# ---------- geometry (all layout numbers are in units of the 1619-px-wide illustration) ----------
U = W / 1619.0
CX, CY, R = 298.06 * U, 1866.40 * U, (1816.24 + 9.0) * U   # horizon circle fitted to the illustration
P0 = (850.0 * U, 600.0 * U)          # this frame point ...
LAT0, LON0 = 39.0, -96.0             # ... shows this place
CLOUD_LAYER = 'VIIRS_SNPP_CorrectedReflectance_TrueColor'
DEFAULT_DATE = '2022-07-10'
CLOUD_DATE = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--date=')), DEFAULT_DATE)
OCEAN = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--ocean=')), 'bathy')   # 'bathy' or 'viirs'
OUT = ROOT / (('preview' if PREVIEW else 'North_America_NASA_composite_8K')
              + ('' if CLOUD_DATE == DEFAULT_DATE else '_clouds_' + CLOUD_DATE)
              + ('' if OCEAN == 'bathy' else '_ocean_' + OCEAN) + '.png')
SEA_MUTE = 0.60                          # 0 = vivid blue sea, 1 = fully muted grey-navy
CLOUD_T0, CLOUD_T1 = 0.46, 0.96          # VIIRS brightness where cloud starts / is fully opaque
ROLL = np.radians(-4.0)              # screen rotation of local north at P0 (+ = clockwise)
SUN = np.array([0.78, 0.36, -0.42]); SUN /= np.linalg.norm(SUN)   # camera coords (x right, y up, z to viewer)


def unit(v): return v / np.linalg.norm(v)

d0 = np.array([(P0[0] - CX) / R, (CY - P0[1]) / R, 0.0]); d0[2] = np.sqrt(1 - d0[0]**2 - d0[1]**2)
up = np.array([np.sin(ROLL), np.cos(ROLL), 0.0])
t_cam = unit(up - up.dot(d0) * d0)                      # where "north" should point on screen
la, lo = np.radians(LAT0), np.radians(LON0)
g0 = np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
n0 = np.array([-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)])
M = np.c_[g0, n0, np.cross(g0, n0)] @ np.c_[d0, t_cam, np.cross(d0, t_cam)].T   # camera -> earth
M = M.astype(np.float32)

# ---------- per-pixel lon/lat ----------
xs = np.arange(W, dtype=np.float32)[None, :]
ys = np.arange(H, dtype=np.float32)[:, None]
sx = (xs - CX) / R + 0 * ys
sy = (CY - ys) / R + 0 * xs
rr = sx * sx + sy * sy
sz = np.sqrt(np.maximum(1 - rr, 0)).astype(np.float32)
ex = sx * M[0, 0] + sy * M[0, 1] + sz * M[0, 2]
ey = sx * M[1, 0] + sy * M[1, 1] + sz * M[1, 2]
ez = sx * M[2, 0] + sy * M[2, 1] + sz * M[2, 2]
lon = np.degrees(np.arctan2(ey, ex)).astype(np.float32)
lat = np.degrees(np.arcsin(np.clip(ez, -1, 1))).astype(np.float32)
del ex, ey, ez
inside = rr < 1


def sample(img, lon_w, lat_n, span_lon, span_lat, mask, out, wrap):
    """Bilinear sample of an equirectangular image covering [lon_w, lon_w+span_lon] x [lat_n-span_lat, lat_n]."""
    h, w = img.shape[:2]
    for y0 in range(0, H, 256):
        sl = slice(y0, min(y0 + 256, H))
        m = mask[sl]
        if not m.any():
            continue
        u = (lon[sl] - lon_w) / span_lon * w - 0.5
        v = (lat_n - lat[sl]) / span_lat * h - 0.5
        px = cv2.remap(img, u, v, cv2.INTER_LINEAR,
                       borderMode=cv2.BORDER_WRAP if wrap else cv2.BORDER_REPLICATE)
        out[sl][m] = px[m]


def build_layer(global_url, global_name, tiles):
    out = np.zeros((H, W, 3), np.uint8)
    g = cv2.imread(str(fetch(global_url, global_name)), cv2.IMREAD_COLOR)
    sample(g, -180.0, 90.0, 360.0, 180.0, inside, out, True); del g
    if not PREVIEW:
        for url, name, lon_w in tiles:
            m = inside & (lat > 0.02) & (lon > lon_w + 0.02) & (lon < lon_w + 89.98)
            if not m.any():
                continue
            t = cv2.imread(str(fetch(url, name)), cv2.IMREAD_COLOR)
            if t is None:
                print('tile unreadable, keeping global map:', name); continue
            print('tile', name, t.shape, flush=True)
            sample(t, lon_w, 90.0, 90.0, 90.0, m, out, False); del t
    return out[:, :, ::-1].astype(np.float32)          # RGB float


day_tex = build_layer(BMB + 'world.topo.bathy.200407.3x21600x10800.jpg', 'bmb_global.jpg',
                      [(BMB + 'world.topo.bathy.200407.3x21600x21600.A1.jpg', 'bmb_A1.jpg', -180.0),
                       (BMB + 'world.topo.bathy.200407.3x21600x21600.B1.jpg', 'bmb_B1.jpg', -90.0)])
night_tex = build_layer(NL + 'BlackMarble_2016_3km.jpg', 'black_marble_2016.jpg',
                        [(NL + 'BlackMarble_2016_A1.jpg', 'nl_A1.jpg', -180.0),
                         (NL + 'BlackMarble_2016_B1.jpg', 'nl_B1.jpg', -90.0)])



def build_clouds():
    """Real clouds of one day: VIIRS (Suomi NPP) true-colour mosaic from NASA GIBS, fetched in 30-degree tiles."""
    out = np.zeros((H, W, 3), np.uint8)
    n = 600 if PREVIEW else 3000
    for lw in range(-180, 180, 30):
        for ls in range(-90, 90, 30):
            m = inside & (lon >= lw) & (lon < lw + 30) & (lat >= ls) & (lat < ls + 30)
            if not m.any():
                continue
            url = ('https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap'
                   f'&LAYERS={CLOUD_LAYER}&STYLES=&FORMAT=image/jpeg&SRS=EPSG:4326'
                   f'&BBOX={lw},{ls},{lw + 30},{ls + 30}&WIDTH={n}&HEIGHT={n}&TIME={CLOUD_DATE}')
            f = fetch(url, f'viirs_{CLOUD_DATE}_{n}_{lw}_{ls}.jpg', min_size=5000)
            t = cv2.imread(str(f), cv2.IMREAD_COLOR)
            sample(t, float(lw), float(ls + 30), 30.0, 30.0, m, out, False)
    # VIIRS leaves thin black no-data slivers between neighbouring orbits; fill them from their surroundings
    gap = ((out.max(axis=2) < 8) & inside).astype(np.uint8)
    if gap.any():
        gap = cv2.dilate(gap, np.ones((3, 3), np.uint8), iterations=max(1, int(round(U))))
        print('filling VIIRS gaps:', int(gap.sum()), 'px', flush=True)
        out = cv2.inpaint(out, gap, max(3, int(round(3 * U))), cv2.INPAINT_TELEA)
    return out[:, :, ::-1].astype(np.float32) / 255.0


cloud_rgb = build_clouds()

# ---------- shading ----------
cosz = (sx * SUN[0] + sy * SUN[1] + sz * SUN[2]).astype(np.float32)
dayw = np.clip((cosz + 0.06) / 0.16, 0, 1); dayw = dayw * dayw * (3 - 2 * dayw)        # twilight blend
light = np.clip((cosz + 0.03) / 0.42, 0, 1) ** 0.62                                    # schematic sunlight

d = day_tex / 255.0
lum = d.mean(axis=2, keepdims=True)
d = np.clip(lum + (d - lum) * 1.32, 0, 1)            # saturation
d = d ** 0.80                                        # lift the dark Blue Marble mid-tones
# the bathymetry map paints the sea a bright flat blue; pull it down to a deep navy but keep the sea-floor relief
wt = np.clip((d[..., 2] - np.maximum(d[..., 0] * 1.35, d[..., 1] * 1.02)) / 0.10, 0, 1)[..., None]
# the map's near-black sea-floor escarpments are water too (they fail the blueness test above)
wt = np.maximum(wt, np.clip((0.15 - d.max(axis=2)) / 0.05, 0, 1)[..., None])
sea = (d ** 1.35) * np.array([0.30, 0.52, 0.80], np.float32) + np.array([0.0, 0.010, 0.035], np.float32)
sea_l = sea @ np.array([0.25, 0.60, 0.15], np.float32)                       # mute the blue: blend toward a grey-navy
sea = sea * (1 - SEA_MUTE) + sea_l[..., None] * np.array([0.62, 0.92, 1.30], np.float32) * SEA_MUTE
if OCEAN == 'viirs':        # observed sea colour of CLOUD_DATE (VIIRS true colour) instead of the painted bathymetry map
    sea = np.clip(cloud_rgb, 0, 1) ** 0.85 * 1.25
d = d * (1 - wt) + sea * wt
dayc = d * (0.10 + 1.08 * light[..., None])
# warm rim of light right at the terminator
tw = np.exp(-((cosz - 0.03) / 0.07) ** 2)[..., None]
dayc = dayc * (1 + tw * np.array([0.22, 0.06, -0.10], np.float32))

n = night_tex / 255.0
nl = n.max(axis=2, keepdims=True)
glow = np.clip((nl - 0.20) / 0.6, 0, 1) ** 1.15
nightc = n * np.array([0.26, 0.36, 0.62], np.float32) * 0.8 + glow * np.array([1.15, 0.80, 0.38], np.float32)

# clouds: opacity from how bright and colourless the VIIRS pixel is; drawn white, lit like the surface
cmin = cloud_rgb.min(axis=2)
ca = np.clip((cmin - CLOUD_T0) / (CLOUD_T1 - CLOUD_T0), 0, 1); ca = ca * ca * (3 - 2 * ca)
k = 5.0 * U                                                   # shadow offset, away from the sun
shadow = np.roll(ca, (int(round(k * SUN[1] * 1.2)), int(round(-k * SUN[0] * 1.2))), axis=(0, 1))
dayc *= (1 - 0.30 * np.clip(shadow - ca, 0, 1))[..., None]
cloud_day = (0.38 + 0.62 * cloud_rgb.mean(axis=2, keepdims=True) ** 1.5) * (0.14 + 0.90 * light[..., None]) \
            * (1 + tw * np.array([0.25, 0.05, -0.12], np.float32))
ca = ca * 0.96
dayc = dayc * (1 - ca[..., None]) + cloud_day * ca[..., None]
nightc = nightc * (1 - 0.55 * ca[..., None]) + ca[..., None] * np.array([0.020, 0.028, 0.050], np.float32)
del cloud_rgb

rgb = dayc * dayw[..., None] + nightc * (1 - dayw[..., None])
del day_tex, night_tex, d, n

# atmosphere over the surface: haze that thickens toward the limb, lit by the sun
mu = np.clip(sz, 0, 1)
haze = (1 - mu) ** 3.2
sunlit = np.clip((cosz + 0.25) / 0.6, 0.10, 1)[..., None]
rgb = rgb * (1 - 0.80 * haze[..., None]) + haze[..., None] * sunlit * np.array([0.30, 0.58, 1.0], np.float32) * 1.05
rim = np.exp(-(1 - np.sqrt(np.clip(rr, 0, 1))) * R / (5.0 * U))[..., None]          # thin bright limb line
rgb += rim * sunlit * np.array([0.55, 0.80, 1.0], np.float32) * 0.75

# ---------- composite on the illustrated sky ----------
bg_path = next(p for p in BG_CANDIDATES if p.exists())
print('background:', bg_path)
scene = np.asarray(Image.open(bg_path).convert('RGB').resize((W, H), Image.Resampling.LANCZOS)).astype(np.float32) / 255.0

rad = np.sqrt(rr) * R
alpha = np.clip(R - rad + 0.5, 0, 1)[..., None]
scene = scene * (1 - alpha) + rgb * alpha

# glow just outside the limb (the illustration's own halo is mostly kept; this ties the two together)
out_d = np.clip(rad - R, 0, None)
ang_light = np.clip(((sx * SUN[0] + sy * SUN[1]) / np.maximum(np.sqrt(rr), 1e-6) + 0.25) / 0.6, 0.10, 1)
halo = (0.85 * np.exp(-out_d / (4.0 * U)) + 0.30 * np.exp(-out_d / (16.0 * U))) * (rad >= R)
scene += (halo * ang_light)[..., None] * np.array([0.30, 0.60, 1.0], np.float32)

# scan cone continued onto the globe: wedge from the dish between the two illustrated cone edges
AP = np.array([1297.0, 177.0]) * U
e1 = unit(np.array([1050.0, 214.0]) * U - AP); e2 = unit(np.array([1256.0, 330.0]) * U - AP)
vx, vy = xs - AP[0] + 0 * ys, ys - AP[1] + 0 * xs
dist = np.hypot(vx, vy)
c1 = (e1[0] * vy - e1[1] * vx) / np.maximum(dist, 1)      # signed sine to each edge
c2 = (e2[0] * vy - e2[1] * vx) / np.maximum(dist, 1)
sgn = np.sign(e1[0] * e2[1] - e1[1] * e2[0])
inw = np.clip(-c1 * sgn / 0.03, 0, 1) * np.clip(c2 * sgn / 0.03, 0, 1) * ((vx * (e1[0] + e2[0]) + vy * (e1[1] + e2[1])) > 0)
edge_line = np.exp(-(c1 / 0.012) ** 2) + np.exp(-(c2 / 0.012) ** 2)
reach = np.clip((430 * U - dist) / (150 * U), 0, 1)
cone = (0.20 * inw + 0.12 * edge_line * (inw > 0)) * reach * alpha[..., 0]
scene = scene * (1 - cone[..., None]) + cone[..., None] * np.array([0.80, 0.92, 1.0], np.float32)

img = (np.clip(scene, 0, 1) * 255 + 0.5).astype(np.uint8)
Image.fromarray(img).save(OUT, compress_level=3 if not PREVIEW else 6)
print('Saved', OUT, f'{OUT.stat().st_size / 2**20:.1f} MiB')
