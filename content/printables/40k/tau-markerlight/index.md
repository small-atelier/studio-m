---
title: "T'au Markerlight Tokens"
date: 2026-12-15
draft: false
tags: ["3d-printing", "warhammer", "warhammer-40k", "tau", "multi-material"]
---

{{< lead >}}
Small double-sided tokens for the T'au Empire Markerlight rule in Warhammer 40,000 (11th edition): a reticle on one face, a triangle on the other.
{{< /lead >}}

{{< carousel images="gallery/*" aspectRatio="1-1" interval="3000" >}}

A 20mm hex, 3mm thick, white with a flush red inlay on both faces. No text: the icon is the whole token, so it reads from across the table and stays small beside a unit.

| Face | Icon |
|---|---|
| Front | Reticle |
| Back | Triangle |

Print the reticle face up: it has the finer gaps, and the top face resolves them better than the bed face.

## Downloads

Base + inlay STL pair and an Anycubic Slicer Next 3MF with the colours assigned (white base in slot 1, red inlay in slot 2). Swap the filaments in the slicer for other colours.

- Markerlight — [base](downloads/markerlight_base.stl) · [inlay](downloads/markerlight_inlay.stl) · [Anycubic 3MF](downloads/markerlight_anycubic.3mf)

## Remix

Triangle icon from [Lucide](https://lucide.dev); the reticle is drawn to match its stroke.

**Scripts** (Blender, headless): [build_tau_tokens.py]({{< script "army-tokens/build_tau_tokens.py" >}}) · [extract_icon_contours.py]({{< script "icon-trace/extract_icon_contours.py" >}})

**Icon contours** (the script reads them by relative path, so keep the folder layout from these URLs): [w40k_lc_reticle_contours.json]({{< script "assets/icons/w40k_lc_reticle_contours.json" >}}) · [w40k_lc_triangle_contours.json]({{< script "assets/icons/w40k_lc_triangle_contours.json" >}})
