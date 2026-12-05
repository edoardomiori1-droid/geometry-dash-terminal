# Geometry Dash — Terminal Edition

Un clone completo di **Geometry Dash** a **60 FPS** in TrueColor ANSI (24-bit) direttamente nel terminale, scritto in puro Python 3 (zero dipendenze esterne).

## Avvio rapido

```bash
cd /home/antigravity/geometry_dash
python3 main.py
```

### Opzioni da riga di comando

```bash
python3 main.py --level 1              # Avvia subito il livello 1 (1-4 o nome)
python3 main.py --level neon --practice # Avvia in modalità Pratica
python3 main.py --level 4 --autoplay   # Guarda il bot AI completare il livello
python3 main.py --endless              # Modalità infinita procedurale
python3 main.py --ascii                # Modalità compatibile puro ASCII (senza Unicode)
python3 main.py --fps 60               # Imposta il framerate target
```

## Comandi

| Tasto | Azione |
| --- | --- |
| `SPACE` / `↑` / `W` | Salta (Cubo) / Attiva Jump Orb / Vola su (Navicella) |
| `↓` / `S` | Picchiata controllata in modalità Navicella |
| `Z` / `C` | Piazza un Checkpoint (in modalità Pratica) |
| `X` | Rimuovi l'ultimo Checkpoint (in modalità Pratica) |
| `R` | Riavvio istantaneo |
| `P` / `ESC` | Pausa e toggle modalità Pratica |

## Contenuti e meccaniche

- **4 livelli fatti a mano** (tutti verificati al 100%):
  1. **Stereo Terminal** (`EASY ★☆☆☆☆`) — Spikes, blocchi a scala, Jump Pad gialli e prima sezione Navicella.
  2. **Neon Pulse** (`NORMAL ★★☆☆☆`) — Jump Orb, portali di velocità e corridoi synthwave.
  3. **Polargeist Core** (`HARD ★★★☆☆`) — Inversione di gravità, catene di orb e tunnel stretti.
  4. **Cataclysmic Bit** (`INSANE ★★★★☆`) — Velocità 1.5x, gravità invertita e tunnel ad alta velocità.
- **Endless Dash**: generatore procedurale infinito con record salvato.
- **Personalizzazione**: 6 icone Cubo + 8 palette neon salvate in `~/.geometry_dash_terminal.json`.
- **Modalità Pratica & Demo AI**: checkpoint posizionabili e bot autopilot per guardare o testare i livelli.

## Test automatici

```bash
python3 -m unittest discover -s tests -v
```
