"""
Zona d'Ombra – genera gli audio degli articoli con Piper (voce open source, gratis).

Per ogni articolo senza file in sito/audio/<slug>.mp3 (o solo per quelli indicati):
estrae il testo come lo legge il player, lo fa leggere a Piper, salva un MP3 leggero
e aggiorna sito/articles.json (campi "au" e "ad").

Uso:  python scripts/audio.py MODELLO.onnx [slug ...]
      (senza slug: tutti gli articoli che non hanno ancora l'audio)
"""
import json, os, sys, wave, subprocess, tempfile, re
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITO = os.path.join(ROOT, "sito"); AUD = os.path.join(SITO, "audio"); os.makedirs(AUD, exist_ok=True)
model, slugs = sys.argv[1], sys.argv[2:]

from piper import PiperVoice
voice = PiperVoice.load(model)

def testo(a):
    s = BeautifulSoup(a["h"], "html.parser")
    for x in s.select(".subbox,.fn,.emb,.tw,figure,figcaption,sup"): x.decompose()
    parti = [a["t"] + "."] + ([a["d"]] if a.get("d") else [])
    for e in s.find_all(["p", "h2", "h3", "h4", "li", "blockquote"]):
        if e.name == "p" and e.find_parent(["li", "blockquote"]): continue
        t = re.sub(r"\s+", " ", e.get_text(" ")).strip()
        if t:
            if e.name in ("h2", "h3", "h4") and not t.endswith((".", "?", "!")): t += "."
            parti.append(t)
    return "\n\n".join(parti)

def sintetizza(txt, wav):
    with wave.open(wav, "wb") as wf:
        if hasattr(voice, "synthesize_wav"): voice.synthesize_wav(txt, wf)   # piper-tts >= 1.3
        else: voice.synthesize(txt, wf)                                        # versioni precedenti

def durata(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True)
    return round(float(r.stdout.strip()))

P = os.path.join(SITO, "articles.json"); A = json.load(open(P))
fatti = 0
for a in A:
    mp3 = os.path.join(AUD, a["slug"] + ".mp3")
    if slugs and a["slug"] not in slugs: continue
    if not slugs and os.path.exists(mp3): continue
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "a.wav"); sintetizza(testo(a), wav)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-b:a", "64k", mp3], check=True)
    fatti += 1; print("audio:", a["slug"], durata(mp3), "s")
for a in A:
    mp3 = os.path.join(AUD, a["slug"] + ".mp3")
    if os.path.exists(mp3): a["au"] = f"audio/{a['slug']}.mp3"; a["ad"] = durata(mp3)
json.dump(A, open(P, "w"), ensure_ascii=False)
print(fatti, "audio generati")
