"""Genera brevi prove di voce con Kokoro (open source) in prove/<voce>.mp3.
Uso: python scripts/prova_voci.py slug voce1 voce2 ..."""
import json, os, sys, re, subprocess
import numpy as np, soundfile as sf
from bs4 import BeautifulSoup
from kokoro import KPipeline
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
slug, voci = sys.argv[1], sys.argv[2:]
a = next(x for x in json.load(open(os.path.join(ROOT, "sito", "articles.json"))) if x["slug"] == slug)
s = BeautifulSoup(a["h"], "html.parser")
ps = [re.sub(r"\s+", " ", p.get_text(" ")).strip() for p in s.find_all("p") if not p.find_parent(["figure", "aside"])]
txt = a["t"] + ". " + a.get("d", "") + "\n\n" + "\n\n".join(p for p in ps if p)
txt = txt[:900].rsplit(".", 1)[0] + "."
pipe = KPipeline(lang_code="i")
os.makedirs(os.path.join(ROOT, "prove"), exist_ok=True)
for v in voci:
    parti = [np.asarray(audio) for _, _, audio in pipe(txt, voice=v, speed=1.0)]
    wav = f"/tmp/{v}.wav"; sf.write(wav, np.concatenate(parti), 24000)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-b:a", "96k", os.path.join(ROOT, "prove", f"kokoro-{v}.mp3")], check=True)
    print("ok", v)
