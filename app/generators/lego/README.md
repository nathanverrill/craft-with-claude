# LEGO models

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang. Not a LEGO product.

The source of every LEGO model made so far, in the `.brick` format (see the `brick-model` skill). Each file's header names where it came from (`# source:`) and whose technique designed it (`# designed by:`). Check and export any of them with `python3 -m bridge lego <file>`, which writes the `.ldr` model, a BrickLink wanted list, pictures and the per-part credit to `app/out/`.

| Model | Files | How it was made |
|---|---|---|
| Monaco: the Grand Hotel (Fairmont) hairpin and tunnel, 1,450 parts | `monaco/monaco_hairpin_kobe.py` → `.brick` | Designed from the Minecraft build in Rok Žgalin Kobe's technique (the `kobe` agent) |
| Monaco modular section A: Mirabeau and the wooded hill, 1,425 parts | `monaco/monaco_mirabeau_kobe.py` → `.brick` | Kobe's technique, with Wayne R. Tyler's landscaping (`tyler-places`, `tyler-terrain`) |
| Monaco modular section B: the Fairmont and the tunnel, 996 parts | `monaco/monaco_tunnel_kobe.py` → `.brick` | The same |
| How the Monaco sections join | `monaco/monaco_modular_plan.md` | Seams, height ledger, Technic-pin joints, budgets |
| Spa: Eau Rouge, 6,873 parts | `from_world/spa_eau_rouge.brick` | Converted block for block from the world: `python3 -m bridge lego --box 2709 104 -656 2836 138 -529 --name spa_eau_rouge` (world-v10) |
| Williams F1 car | `williams_f1.brick` | Designed by hand in parts |
| Washington Monument | `washington_monument.brick` | Designed by hand in parts |

Rebuild a Monaco model with no AI: `python3 app/generators/lego/monaco/monaco_hairpin_kobe.py` (and the same for the two sections); each script writes its `.brick` beside itself.
