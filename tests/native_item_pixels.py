"""Compare rendered positions of the fixture's orange mesh in the real POV."""
import bpy
import sys
from pathlib import Path

def center(path):
    image = bpy.data.images.load(str(path))
    pixels = image.pixels[:]
    width = image.size[0]
    rows = [i//(width*4) for i in range(0,len(pixels),4)
            if pixels[i] > pixels[i+2]+.12 and pixels[i] > pixels[i+1]+.03]
    assert len(rows) > 100, (path.name,len(rows))
    return sum(rows)/len(rows)

before,up,moving,down = [center(p) for p in sorted(Path(sys.argv[-1]).glob("tick_*.png"))]
assert up > before+20 and moving > down+20 and abs(moving-up)<8, (before,up,moving,down)
print("PIXELS_OK",before,up,moving,down)
