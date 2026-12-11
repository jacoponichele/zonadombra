# Zona d'Ombra – sito

Vetrina di **Zona d'Ombra** (Independent sport writing, est. 2026).

Anteprima: https://zonadombra.jacoponichele.workers.dev
Gli articoli si scrivono e si pubblicano su [Substack](https://zonadombra.substack.com): il sito li riprende da solo.

## Come funziona
- `sito/` è il sito pubblicato da Cloudflare (Workers, solo file statici: vedi `wrangler.jsonc`).
- `scripts/build.py` legge Substack, scarica le immagini nuove e riscrive `sito/articles.json`.
- `.github/workflows/aggiorna.yml` lancia lo script ogni 30 minuti e salva le novità: Cloudflare ripubblica in automatico.
- `config/sezioni.json` decide le sezioni di ogni articolo (calcio, basket, motori, culto, metodologia, interviste, barlume).
  Un articolo nuovo che non è qui prende le sezioni dai tag di Substack.

## Aggiornare a mano
GitHub → Actions → "Aggiorna articoli da Substack" → **Run workflow**.

## Anteprima privata
Finché il sito è in anteprima, `sito/index.html` contiene `noindex` e `sito/robots.txt` blocca i motori di ricerca.
Al lancio pubblico vanno tolti entrambi.
