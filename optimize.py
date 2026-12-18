import re, base64, hashlib, io, os
from PIL import Image
root=os.path.expanduser('~/workspace/towncrier-website')
src=open(os.path.join(root,'index.src.html')).read() if os.path.exists(os.path.join(root,'index.src.html')) else open(os.path.join(root,'index.html')).read()
os.makedirs(os.path.join(root,'assets'),exist_ok=True)
count=0
dims={}
def repl(m):
    global count
    typ,b64=m.group(1),m.group(2)
    try: raw=base64.b64decode(b64)
    except: return m.group(0)
    h=hashlib.md5(raw).hexdigest()[:12]
    try:
        im=Image.open(io.BytesIO(raw)); im.load()
    except: return m.group(0)
    w,hh=im.size
    # cap dimensions: photos 1200 wide, small logos keep
    maxw=1200
    if w>maxw:
        im=im.resize((maxw,int(hh*maxw/w)),Image.LANCZOS)
    has_alpha=im.mode in ('RGBA','LA') or (im.mode=='P' and 'transparency' in im.info)
    if has_alpha:
        im=im.convert('RGBA'); ext='png'; fn=f'assets/{h}.png'
        im.save(os.path.join(root,fn),optimize=True)
    else:
        im=im.convert('RGB'); ext='webp'; fn=f'assets/{h}.webp'
        im.save(os.path.join(root,fn),quality=76,method=6)
    count+=1
    dims[fn]=(im.size[0],im.size[1])
    return fn
out=re.sub(r'data:image/([a-zA-Z]+);base64,([A-Za-z0-9+/=]+)',repl,src)
# charset first + meta description + preconnect fonts
out=re.sub(r'<meta charset[^>]*>','',out,count=1)
desc='<meta name="description" content="Town Crier Marketing Stratford — digital marketing, SEO, social media, websites and targeted campaigns for Stratford and Perth County businesses.">'
if 'name="description"' not in out:
    out=out.replace('</title>','</title>\n'+desc,1)
out=re.sub(r'(<head[^>]*>)',r'\1<meta charset="utf-8">',out,count=1)
# lazy load images except first few (header/carousel): add loading=lazy decoding async to img tags without loading
imgs=list(re.finditer(r'<img\b[^>]*>',out))
# process reverse, skip first 8
for i,m in enumerate(reversed(imgs)):
    idx=len(imgs)-1-i
    tag=m.group(0)
    if 'loading=' in tag: continue
    if idx<8:
        new=tag.replace('<img','<img fetchpriority="high"',1) if idx==0 else tag
    else:
        new=tag.replace('<img','<img loading="lazy" decoding="async"',1)
    out=out[:m.start()]+new+out[m.end():]
for m in reversed(list(re.finditer(r'<img\b[^>]*>',out))):
    tag=m.group(0)
    srcm=re.search(r'src="(assets/[^"]+)"',tag)
    if srcm and srcm.group(1) in dims and 'width=' not in tag:
        w,h=dims[srcm.group(1)]
        new=tag.replace('<img',f'<img width="{w}" height="{h}"',1)
        out=out[:m.start()]+new+out[m.end():]
# fetchpriority on first carousel webp (LCP): first img with assets/*.webp after header
m=re.search(r'<img\b[^>]*src="assets/[a-z0-9]+\.webp"[^>]*>',out)
if m and 'fetchpriority' not in m.group(0):
    out=out[:m.start()]+m.group(0).replace('<img','<img fetchpriority="high"',1)+out[m.end():]
# async google fonts
out=re.sub(r'<link([^>]*fonts\.googleapis\.com[^>]*)>', r'<link\1 media="print" onload="this.media=\'all\'">', out)
# lazy iframes
out=re.sub(r'<iframe(?![^>]*loading=)', '<iframe loading="lazy"', out)

# --- Agentic browsing / accessibility tree fixes ---
from urllib.parse import urlparse
def label_from_href(href):
    try:
        u=urlparse(href)
        host=u.netloc.replace('www.','')
        name=host.split('.')[0].replace('-',' ').title() if host else ''
        path=u.path.strip('/').replace('-',' ').replace('/',' ')
        return (name+' '+path).strip().title() or 'Link'
    except: return 'Link'
def fix_link(m):
    tag,inner=m.group(1),m.group(2)
    text=re.sub(r'<[^>]+>','',inner).strip()
    altm=re.search(r'alt="([^"]*)"',inner)
    if text or (altm and altm.group(1).strip()) or 'aria-label' in tag:
        return m.group(0)
    hrefm=re.search(r'href="([^"]*)"',tag)
    label=label_from_href(hrefm.group(1) if hrefm else '')
    newtag=tag.replace('<a',f'<a aria-label="{label}"',1)
    newinner=re.sub(r'alt=""',f'alt="{label}"',inner,count=1)
    return newtag+newinner+'</a>'
out=re.sub(r'(<a\b[^>]*>)(.*?)</a>',fix_link,out,flags=re.S)
# empty buttons (carousel dots etc.)
btn_i=[0]
def fix_btn(m):
    tag,inner=m.group(1),m.group(2)
    if re.sub(r'<[^>]+>','',inner).strip() or 'aria-label' in tag:
        return m.group(0)
    btn_i[0]+=1
    cls=re.search(r'class="([^"]*)"',tag)
    label='Carousel slide '+str(btn_i[0]) if cls and ('dot' in cls.group(1) or 'slide' in cls.group(1)) else 'Button '+str(btn_i[0])
    return tag.replace('<button',f'<button aria-label="{label}"',1)+inner+'</button>'
out=re.sub(r'(<button\b[^>]*>)(.*?)</button>',fix_btn,out,flags=re.S)
# llms.txt for agents (served at site root once custom domain points here)
llms="""# Town Crier Marketing Stratford

> Digital marketing agency in Stratford, Ontario: SEO, social media management, targeted digital campaigns, website development, and AI support for Stratford and Perth County businesses.

## Pages
- [Home](https://www.towncriermarketing.ca/)
- [Services](https://www.towncriermarketing.ca/services)
- [Websites](https://www.towncriermarketing.ca/websites)
- [Shop Local Links](https://www.towncriermarketing.ca/shop-local-links)
- [Contact](https://www.towncriermarketing.ca/contact-us)

## Contact
125 Downie St, Stratford, Ontario N5A 1X2 | 519-949-8689 | info@towncriermarketing.ca
"""
open(os.path.join(root,'llms.txt'),'w').write(llms)


# reserve space to cut CLS
css='<style>img{height:auto}.content-img img,.wall-item img{aspect-ratio:auto}figure.content-img{min-height:1px}</style>'
if 'reserve space' not in out:
    out=out.replace('</head>',css+'</head>',1)

open(os.path.join(root,'index.html'),'w').write(out)
print('images extracted',count,'html KB',len(out)//1024)
