"""
Zona d'Ombra – aggiorna il sito a partire da Substack.

Cosa fa, ogni volta che gira:
1. scarica l'elenco di tutti gli articoli e il testo completo di ciascuno
2. scarica le immagini nuove e le converte in WebP leggeri (max 1400 px)
3. pulisce l'HTML di Substack (foto, didascalie, tweet, video, note)
4. sceglie il colore di ogni articolo dalla copertina (palette ZO)
5. assegna le sezioni: prima config/sezioni.json, poi i tag di Substack
6. scrive sito/articles.json (che sito/index.html legge)

Uso:  python scripts/build.py
"""
import json, re, os, html, hashlib, colorsys, subprocess, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote
from bs4 import BeautifulSoup, NavigableString
from PIL import Image, ImageOps
import pillow_heif; pillow_heif.register_heif_opener()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = "https://zonadombra.substack.com"
SITO = os.path.join(ROOT, "sito"); CFG = os.path.join(ROOT, "config")
os.makedirs(os.path.join(SITO, "img"), exist_ok=True)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "zonadombra-sito/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r: return r.read()

# ---------- 0. wordmark (scaricato dal Drive alla prima esecuzione) ----------
WM = os.path.join(SITO, "wordmark.png")
if not os.path.exists(WM):
    open("/tmp/wm.png", "wb").write(get("https://drive.usercontent.google.com/download?id=1BUJmdKjw5TPvTCZA0NcbmxPaytg6ZHtl&export=download&confirm=t"))
    w = Image.open("/tmp/wm.png").convert("RGBA"); w.crop(w.getbbox()).save(WM)

# ---------- 1. articoli ----------
A, cur = [], None
while True:
    d = json.loads(get(f"{PUB}/api/v1/archive?sort=new" + (f"&cursor={urllib.parse.quote(cur)}" if cur else "")))
    A += d["posts"]; cur = d.get("nextCursor")
    if not cur or not d["posts"]: break
with ThreadPoolExecutor(6) as ex:
    D = dict(zip([p["slug"] for p in A], ex.map(lambda p: json.loads(get(f"{PUB}/api/v1/posts/{p['slug']}")), A)))

# ---------- 2. immagini ----------
M = json.load(open(os.path.join(CFG, "imgmap.json")))
def norm(u):
    u = u or ""
    if "substackcdn.com/image/fetch/" in u: u = unquote(re.sub(r'^https://substackcdn\.com/image/fetch/[^/]+/', '', u))
    return u
def im(u): return M.get(norm(u).rsplit("/", 1)[-1])
urls = set()
for p in A:
    if p.get("cover_image"): urls.add(norm(p["cover_image"]))
    for img in BeautifulSoup(D[p["slug"]]["body_html"], "html.parser").select(".captioned-image-container img"):
        try: urls.add(norm(json.loads(img["data-attrs"])["src"]))
        except Exception: urls.add(norm(img.get("src", "")))
def nuova(u):
    n = u.rsplit("/", 1)[-1]; out = "img/" + hashlib.md5(n.encode()).hexdigest()[:10] + ".webp"
    tmp = os.path.join("/tmp", n); open(tmp, "wb").write(get(u))
    im_ = ImageOps.exif_transpose(Image.open(tmp))
    if im_.mode not in ("RGB", "RGBA"): im_ = im_.convert("RGBA" if "A" in im_.mode or im_.mode == "P" else "RGB")
    im_.thumbnail((1400, 1400)); im_.save(os.path.join(SITO, out), "WEBP", quality=78, method=5)
    return n, {"f": out, "w": im_.width, "h": im_.height}
todo = [u for u in urls if u and u.rsplit("/", 1)[-1] not in M]
with ThreadPoolExecutor(4) as ex:
    for n, v in ex.map(nuova, todo): M[n] = v
json.dump(M, open(os.path.join(CFG, "imgmap.json"), "w"), indent=0, sort_keys=True)
print(f"{len(A)} articoli, {len(todo)} immagini nuove")

# ---------- 3. pulizia HTML ----------
SEC={"Calcio":"calcio","calcio":"calcio","basket":"basket","Basket":"basket","motori":"motori","Motori":"motori","culto":"culto","Culto":"culto","interviste":"interviste","metodologia di allenamento":"metodologia","metodologia":"metodologia","Un barlume di speranza":"barlume"}
def e(s): return html.escape(s or "",quote=True)
def card(kind,title,url,text=""):
    return f'<a class="emb" href="{e(url)}" target="_blank" rel="noopener"><span class="emb-k">{e(kind)}</span><span class="emb-t">{e(title)}</span>'+(f'<span class="emb-x">{e(text)}</span>' if text else '')+'</a>'
def clean(d):
    s=BeautifulSoup(d["body_html"],"html.parser"); url=d["canonical_url"]
    for x in s.select("button,svg,form,input,.subscription-widget-wrap,.subscription-widget-wrap-editor,[data-component-name=SubscribeWidgetToDOM],.image-link-expand"): x.decompose()
    for fig in s.select(".captioned-image-container"):
        img=fig.find("img"); src=""
        try: src=json.loads(img["data-attrs"])["src"]
        except Exception: src=img.get("src","") if img else ""
        info=im(src); cap=fig.find("figcaption")
        capt=cap.get_text(" ",strip=True) if cap else ""
        if info:
            new=f'<figure><img src="{info["f"]}" width="{info["w"]}" height="{info["h"]}" loading="lazy" alt="{e(capt)}">'+(f'<figcaption>{e(capt)}</figcaption>' if capt else '')+'</figure>'
        else: new=""
        fig.replace_with(BeautifulSoup(new,"html.parser"))
    for el in s.select("[data-component-name]"):
        c=el.get("data-component-name"); 
        try: a=json.loads(el.get("data-attrs") or "{}")
        except Exception: a={}
        if c=="Twitter2ToDOM":
            t=f'<blockquote class="tw"><span class="tw-h"><b>{e(a.get("name"))}</b> @{e(a.get("username"))}</span><span class="tw-b">{e(html.unescape(a.get("full_text","")))}</span><a href="{e(a.get("url",""))}" target="_blank" rel="noopener">Apri su X</a></blockquote>'
            el.replace_with(BeautifulSoup(t,"html.parser"))
        elif c=="Youtube2ToDOM":
            vid=a.get("videoId",""); el.replace_with(BeautifulSoup(card("Video · YouTube","Guarda il video","https://www.youtube.com/watch?v="+vid),"html.parser"))
        elif c=="VideoPlaceholder":
            el.replace_with(BeautifulSoup(card("Video","Guarda il video su Substack",url),"html.parser"))
        elif c=="InstagramToDOM":
            el.replace_with(BeautifulSoup(card("Instagram","Apri il post su Instagram",a.get("instagram_url") or ("https://www.instagram.com/p/"+a.get("instagram_id","")) ),"html.parser"))
        elif c=="TikTokCreateTikTokEmbed":
            el.replace_with(BeautifulSoup(card("TikTok","Apri il video su TikTok",a.get("url") or url),"html.parser"))
        elif c=="EmbeddedPostToDOM":
            el.replace_with(BeautifulSoup(card("Articolo",a.get("title","Articolo collegato"),a.get("url") or url,a.get("publication_name","")),"html.parser"))
        elif c=="EmbeddedPublicationToDOMWithSubscribe":
            el.replace_with(BeautifulSoup(card("Newsletter",a.get("name","Newsletter"),a.get("base_url") or url,a.get("hero_text","")),"html.parser"))
        elif c=="FootnoteAnchorToDOM":
            el.replace_with(BeautifulSoup(f'<sup class="fna">{e(el.get_text(strip=True))}</sup>',"html.parser"))
        elif c=="FootnoteToDOM":
            num=el.select_one(".footnote-number"); n=num.get_text(strip=True) if num else ""
            if num: num.decompose()
            el.replace_with(BeautifulSoup(f'<div class="fn"><span class="fn-n">{e(n)}</span><div>{el.decode_contents()}</div></div>',"html.parser"))
        elif c=="MentionToDOM":
            el.replace_with(NavigableString(el.get_text()))
    for x in s.select("iframe,picture source,script,style"): x.decompose()
    for h in s.find_all("h1"): h.name="h2"
    for a in s.find_all("a"):
        if a.get("href","").startswith("http"): a["target"]="_blank"; a["rel"]="noopener"
        for k in list(a.attrs):
            if k not in ("href","target","rel","class"): del a[k]
    for el in s.find_all(True):
        keep={"img":("src","width","height","loading","alt"),"a":("href","target","rel","class")}.get(el.name,("class",))
        for k in list(el.attrs):
            if k not in keep: del el[k]
        if el.name not in ("a","blockquote","span","div","figure","figcaption","sup","b") and "class" in el.attrs and el.name not in ("div",): 
            if not any(c in ("tw","tw-h","tw-b","emb","emb-k","emb-t","emb-x","fna","fn","fn-n") for c in el["class"]): del el["class"]
    out=str(s)
    out=re.sub(r'<div>\s*<hr/?>\s*</div>','<hr>',out)
    out=re.sub(r'<div( class="[^"]*")?>\s*</div>','',out)
    out=re.sub(r'<p>\s*</p>','',out)
    out=re.sub(r'\s+',' ',out)
    return out

# ---------- 4-6. colore, sezioni, hero ----------
PAL = {"pink": "#f5a8e6", "yellow": "#d4d456", "violet": "#9d95d0", "olive": "#a6a87c", "white": "#f2f0ea"}
def colore(p):
    cp = p.get("coverImagePalette") or {}; pal = cp.get("LightVibrant") or cp.get("Vibrant")
    if not pal: return PAL["white"]
    r, g, b = [v / 255 for v in pal["rgb"]]; hh, l, s = colorsys.rgb_to_hls(r, g, b); deg = hh * 360
    if s < .15: return PAL["white"]
    if deg < 20 or deg >= 345: return PAL["pink"]
    if deg < 75: return PAL["yellow"]
    if deg < 165: return PAL["olive"]
    if deg < 270: return PAL["violet"]
    return PAL["pink"]
SEZ = json.load(open(os.path.join(CFG, "sezioni.json")))
arts = []
for p in A:
    d = D[p["slug"]]
    tags = [t["name"] for t in d.get("postTags") or []]
    s = SEZ.get(p["slug"]) or [SEC[t] for t in tags if t in SEC]
    cov = im(p.get("cover_image")) if p.get("cover_image") else None
    h = re.sub(r'<a href="#[^"]*"[^>]*>(.*?)</a>', r"\1", clean(d))
    hero = cov
    m = re.match(r'\s*<figure><img[^>]*/?>(?:<figcaption>.*?</figcaption>)?</figure>', h)
    if m:
        tag = m.group(0)
        hero = {"f": re.search(r'src="([^"]+)"', tag).group(1), "w": int(re.search(r'width="(\d+)"', tag).group(1)), "h": int(re.search(r'height="(\d+)"', tag).group(1))}
        h = h[m.end():]
    arts.append({"slug": p["slug"], "t": p["title"], "d": p.get("subtitle") or p.get("description") or "",
                 "a": ", ".join(b["name"] for b in p.get("publishedBylines") or []), "p": p["post_date"][:10],
                 "w": p["wordcount"], "s": s, "c": colore(p),
                 "img": cov["f"] if cov else "", "iw": cov["w"] if cov else 0, "ih": cov["h"] if cov else 0,
                 "hi": hero["f"] if hero else "", "hw": hero["w"] if hero else 0, "hh": hero["h"] if hero else 0,
                 "u": d["canonical_url"], "cm": p.get("comment_count", 0), "h": h})
# ---------- audio: se esiste sito/audio/<slug>.mp3 l'articolo usa quello ----------
def durata(f):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True)
        return round(float(r.stdout.strip()))
    except Exception: return 0
for a in arts:
    f = os.path.join(SITO, "audio", a["slug"] + ".mp3")
    if os.path.exists(f): a["au"] = f"audio/{a['slug']}.mp3"; a["ad"] = durata(f)
json.dump(arts, open(os.path.join(SITO, "articles.json"), "w"), ensure_ascii=False)
print("sito/articles.json aggiornato")
