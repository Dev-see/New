# Lampwork Studio

A zero-dependency, single-file browser simulator for **lampworking** (torch-worked
glass beads). Use it to test color combinations, patterns and techniques before you
melt real glass at the torch.

Open `index.html` in any modern browser — there is no build step.

## How it works

The bead surface is stored as an *unwrapped cylinder* texture (`u` = around the
circumference, `v` = along the mandrel). Every tool paints onto that texture; the
render loop wraps it back onto a shaded, rotating 3D barrel and adds a molten glow
driven by the heat model.

## Controls

- **Tools:** Base (dip-coat), Dot, Stringer, **Wig-wag** (back-and-forth zig-zag
  of stringer), Rake, **Implode** (drop a stacked flower setup and collapse it into
  a 3-D marble/flower), **Compress** (melt dots flush / marver the pattern smooth),
  Frit, Encase, Twist, Turn.
- **Torch & Heat:** toggle the torch (or hold **Space**). Glass must be hot
  (molten) before Rake/Twist will move it — just like real glass.
- **Mandrel:** auto-rotate with adjustable speed, or scroll / drag with the Turn
  tool to position the bead by hand.
- **Glass:** 22 Effetre/CiM-inspired colors — opaque, transparent and reactive
  "silver" glass.
- **Shapes:** Round, Bicone, Tube, Spacer, Barrel, Lentil.
- **Studio:** Undo (**Z**), Reset base, New bead, and **Save PNG** to export your
  design.

## Try a classic

1. Base-coat in Cobalt.
2. Switch to White, place a ring of Dots around the bead (turn off auto-rotate for
   precise placement).
3. Turn the torch on until the bead is *molten*.
4. Rake alternately up and down through the dots to pull them into a feather.
