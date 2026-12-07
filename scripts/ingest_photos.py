"""Download approved Commons photos and produce transparent catalog images."""
import json, io, re, html, pathlib, time
import requests
from PIL import Image, ImageOps
from rembg import remove, new_session

ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'images'
OUT.mkdir(exist_ok=True)
SOURCES=[
 ('911-rs-27','Porsche Carrera RS white - blue.jpg'),
 ('930-turbo','P911 Turbo white Sideview.JPG'),
 ('959','Porsche 959 Komfort at Canepa Motorsports Museum Scotts Valley dllu.jpg'),
 ('carrera-gt',"Flickr - wbaiv - Porsche Carrera GT, left (port, 'drivers') side profile.jpg"),
 ('992-gt3-rs','Porsche 911 992 GT3 RS.jpg'),
]
s=requests.Session()
s.headers['User-Agent']='SPEC32 catalog photo ingestion/1.0 (https://spec32.ai/)'
session=new_session('u2net')
credits={}
def plain(value):
    return html.unescape(re.sub('<[^>]+>','',value)).strip()
for slug,title in SOURCES:
    res=s.get('https://commons.wikimedia.org/w/api.php',params={'action':'query','format':'json','titles':'File:'+title,'prop':'imageinfo','iiprop':'url|extmetadata','iiurlwidth':1280},timeout=60)
    res.raise_for_status()
    info=next(iter(res.json()['query']['pages'].values()))['imageinfo'][0]
    md=info['extmetadata']
    license=plain(md.get('LicenseShortName',{}).get('value',''))
    license_url=plain(md.get('LicenseUrl',{}).get('value',''))
    artist=plain(md.get('Artist',{}).get('value',''))
    if not re.match(r'^CC BY(?:-SA)? [234]\\.[0-9](?: |$)|^CC0',license,re.I) or not artist or not license_url:
        raise RuntimeError(f'Unapproved license metadata for {title}: {license}')
    response=s.get(info.get('thumburl',info['url']),timeout=90)
    response.raise_for_status()
    raw=ImageOps.exif_transpose(Image.open(io.BytesIO(response.content))).convert('RGB')
    raw.thumbnail((1280,1280))
    cut=remove(raw,session=session).convert('RGBA')
    alpha=cut.getchannel('A')
    bounds=alpha.point(lambda a:255 if a>32 else 0).getbbox()
    if not bounds: raise RuntimeError(f'Empty mask for {title}')
    cut=cut.crop(bounds)
    if cut.width/cut.height<1.5: raise RuntimeError(f'Unexpected aspect ratio for {title}')
    cut.thumbnail((920,380),Image.Resampling.LANCZOS)
    canvas=Image.new('RGBA',(1000,440))
    canvas.alpha_composite(cut,((1000-cut.width)//2,410-cut.height))
    canvas.save(OUT/(slug+'.webp'),quality=92,method=6)
    credits[slug]={'source':info['descriptionurl'],'artist':artist,'license':license,'license_url':license_url,'changes':'Background removed, cropped and resized; orientation not yet verified.'}
    time.sleep(2)
(ROOT/'photo-credits.json').write_text(json.dumps(credits,indent=2,ensure_ascii=False))
print('Created five photographic cutouts; review orientation and masks before final approval.')
