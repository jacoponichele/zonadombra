"""
Zona d'Ombra – audio degli articoli con Kokoro (voce open source "Nicola", gratis).

  python scripts/audio.py --shard 0 --of 6 [--tutti] [slug ...]
      genera sito/audio/<slug>.mp3 per la sua parte di articoli
      (senza --tutti salta quelli che hanno già l'audio; con degli slug fa solo quelli)
  python scripts/audio.py --json
      aggiorna sito/articles.json con i campi "au" (file) e "ad" (durata in secondi)
"""
import json, os, sys, re, subprocess, argparse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITO = os.path.join(ROOT, "sito"); AUD = os.path.join(SITO, "audio"); os.makedirs(AUD, exist_ok=True)
P = os.path.join(SITO, "articles.json")
VOCE = json.load(open(os.path.join(ROOT, "config", "voce.json")))

ap = argparse.ArgumentParser()
ap.add_argument("--shard", type=int, default=0); ap.add_argument("--of", type=int, default=1)
ap.add_argument("--tutti", action="store_true"); ap.add_argument("--json", action="store_true")
ap.add_argument("--out", default="")
ap.add_argument("slug", nargs="*")
o = ap.parse_args()

def durata(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True)
    return round(float(r.stdout.strip()))

A = json.load(open(P))
if o.json:
    for a in A:
        f = os.path.join(AUD, a["slug"] + ".mp3")
        if os.path.exists(f): a["au"] = f"audio/{a['slug']}.mp3"; a["ad"] = durata(f)
        else: a.pop("au", None); a.pop("ad", None)
    json.dump(A, open(P, "w"), ensure_ascii=False); print("articles.json aggiornato"); sys.exit()

from bs4 import BeautifulSoup
import numpy as np, soundfile as sf
from kokoro import KPipeline

def testo(a):
    s = BeautifulSoup(a["h"], "html.parser")
    for x in s.select(".subbox,.fn,.emb,.tw,figure,figcaption,sup"): x.decompose()
    parti = [a["t"] + "."] + ([a["d"]] if a.get("d") else [])
    for e in s.find_all(["p", "h2", "h3", "h4", "li", "blockquote"]):
        if e.name == "p" and e.find_parent(["li", "blockquote"]): continue
        t = re.sub(r"\s+", " ", e.get_text(" ")).strip()
        if t:
            if not t.endswith((".", "?", "!", "…", ":", ";", "»", "”", '"')): t += "."
            parti.append(t)
    return "\n".join(parti)

todo = [a for a in A if (a["slug"] in o.slug) if o.slug] if o.slug else \
       [a for a in A if o.tutti or not os.path.exists(os.path.join(AUD, a["slug"] + ".mp3"))]
todo.sort(key=lambda a: -len(a["h"]))
mine = todo[o.shard::o.of]
print(f"parte {o.shard+1}/{o.of}: {len(mine)} articoli")
pipe = KPipeline(lang_code="i")
for a in mine:
    pezzi = [np.asarray(au) for _, _, au in pipe(testo(a), voice=VOCE["voice_id"], speed=VOCE.get("velocita", 1.0), split_pattern=r"\n+")]
    pausa = np.zeros(int(24000 * 0.35), dtype=np.float32)
    wav = f"/tmp/{a['slug']}.wav"
    sf.write(wav, np.concatenate([x for p in pezzi for x in (p, pausa)]), 24000)
    dest = o.out or AUD; os.makedirs(dest, exist_ok=True)
    mp3 = os.path.join(dest, a["slug"] + ".mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-b:a", "48k", mp3], check=True)
    os.remove(wav); print("ok", a["slug"], durata(mp3), "s", flush=True)
