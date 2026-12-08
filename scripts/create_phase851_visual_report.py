"""Assemble actual workspace and VTK captures into the requested report figure."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--prefix',default='');args=p.parse_args();root=Path(__file__).resolve().parents[1];folder=Path(args.root)
canvas=Image.new('RGB',(2000,1890),'#172330');draw=ImageDraw.Draw(canvas);heading=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',32);small=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',22)
draw.text((30,20),'DIYILC 8.5.1 — assisted visual reconstruction',font=heading,fill='white');draw.text((30,65),'Manual source review + independent authored test oracles. Generic packages remain provisional.',font=small,fill='#b8d1df')
for index,name in enumerate(('pedal','amplifier','guitar')):
    y=115+index*585;draw.text((30,y),name.title()+' source review',font=small,fill='white');draw.text((1280,y),'Generated native 3D layout',font=small,fill='white')
    for suffix,x,width in [('-workspace.png',20,1240),('-3d.png',1280,700)]:
        matches=list(folder.rglob(args.prefix+name+suffix))
        if not matches:raise ValueError('Missing actual capture '+name+suffix)
        image=Image.open(matches[0]).convert('RGB');image.thumbnail((width,535));canvas.paste(image,(x,y+35))
canvas.save(root/'docs/phase8_5_1_visual_examples.png');print(root/'docs/phase8_5_1_visual_examples.png')
