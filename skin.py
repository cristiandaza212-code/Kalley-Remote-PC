"""Antialiased translucent graphite panels for the remote."""
from PIL import Image, ImageDraw, ImageFilter, ImageColor
from functools import lru_cache

def rgb(s):
    return ImageColor.getrgb(s)

def gradient(size, top, bottom, alpha=255):
    w,h=size
    a,b=rgb(top),rgb(bottom)
    im=Image.new("RGBA",size)
    d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/max(1,h-1)
        color=tuple(round(a[i]*(1-t)+b[i]*t) for i in range(3))+(alpha,)
        d.line((0,y,w,y),fill=color)
    return im

@lru_cache(maxsize=64)
def glass(w,h,r,accent=False,button=False):
    factor=2
    W,H=max(4,w*factor),max(4,h*factor)
    radius=min(r*factor,W//2,H//2)
    shape=Image.new("L",(W,H));d=ImageDraw.Draw(shape)
    d.rounded_rectangle((2,2,W-3,H-3),radius=radius,fill=255)
    if accent:
        top,bottom,edge=("#334a54","#111b25","#84dce7")
    elif button:
        top,bottom,edge=("#3a3945","#171a22","#8c8b9d")
    else:
        top,bottom,edge=("#2e303b","#11141c","#71788a")
    layer=gradient((W,H),top,bottom,222 if button else 205)
    im=Image.new("RGBA",(W,H))
    im.paste(layer,(0,0),shape)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((2,2,W-3,H-3),radius=radius,outline=rgb(edge)+(220,),width=2)
    if W>32 and H>20:
        d.line((radius,5,W-radius,5),fill=(230,230,255,85),width=1)
    return im.resize((w,h),Image.Resampling.LANCZOS)

@lru_cache(maxsize=12)
def dial(size,active=""):
    S=max(8,size*2);c=S/2;outer=S/2-5;inner=outer*.405
    im=Image.new("RGBA",(S,S));d=ImageDraw.Draw(im)
    circle=(c-outer,c-outer,c+outer,c+outer)
    d.ellipse(circle,fill=(18,23,30,237),outline=(158,169,187,235),width=3)
    for i in range(int(outer-4),int(inner),-1):
        t=(i-inner)/(outer-inner)
        val=int(29+19*t)
        d.ellipse((c-i,c-i,c+i,c+i),fill=(val,val+3,val+12,230))
    for ang in (45,135,225,315):
        import math
        theta=math.radians(ang)
        d.line((c+inner*math.cos(theta),c+inner*math.sin(theta),
                c+(outer-3)*math.cos(theta),c+(outer-3)*math.sin(theta)),fill=(117,124,145,205),width=2)
    glow=Image.new("RGBA",(S,S));g=ImageDraw.Draw(glow)
    g.ellipse((c-inner-5,c-inner-5,c+inner+5,c+inner+5),outline=(105,235,245,200),width=7)
    im=Image.alpha_composite(im,glow.filter(ImageFilter.GaussianBlur(7)))
    d=ImageDraw.Draw(im)
    d.ellipse((c-inner,c-inner,c+inner,c+inner),fill=(21,39,48,252),outline=(125,235,246,255),width=4)
    d.arc((c-inner+8,c-inner+8,c+inner-8,c+inner-8),195,345,fill=(218,246,255,140),width=2)
    return im.resize((size,size),Image.Resampling.LANCZOS)
