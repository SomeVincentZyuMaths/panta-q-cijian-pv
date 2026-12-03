"""Subpixel placement with one transform for the paint, contact edge and reflection."""
from math import cos, sin, radians
import cv2 as cv
import numpy as np
from PIL import Image
import objects as o


def tile(sprite,x,y,scale=1.,roll=0.):
    box=sprite.getchannel('A').getbbox()
    if not box: raise ValueError('Empty painted mark')
    x0,y0,x1,y1=box; ang=radians(roll); c,s=scale*cos(ang),scale*sin(ang)
    m=np.array([[c,-s],[s,c]])
    org=m@np.array([x0-o.MID,y0-o.MID])+[x,y]
    corner=np.array([[0,0],[x1-x0,0],[0,y1-y0],[x1-x0,y1-y0]])@m.T+org
    left,top=np.floor(corner.min(0)-2).astype(int);right,bottom=np.ceil(corner.max(0)+2).astype(int)
    src=cv.cvtColor(np.asarray(sprite.crop(box)),cv.COLOR_RGBA2mRGBA)
    tr=np.column_stack((m,org-[left,top])).astype('float32')
    raw=cv.warpAffine(src,tr,(right-left,bottom-top),flags=cv.INTER_LINEAR)
    return Image.fromarray(cv.cvtColor(raw,cv.COLOR_mRGBA2RGBA)),(int(left),int(top))


def put(im,mark):
    rgba,xy=mark;im.paste(rgba,xy,rgba)


def mirror(im,mark,waterline,t,strength=.20,squash=.39):
    obj,(left,top)=mark; w,h=obj.size; level=int(round(waterline))
    keep=min(h,level-top)
    if keep<4: return
    # The unmirrored waterline and boat are evaluated in the same world coordinates.
    flip=obj.crop((0,0,w,keep)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    rh=max(3,round(keep*squash));raw=np.asarray(flip.resize((w,rh),Image.Resampling.BILINEAR))
    yy,xx=np.mgrid[:rh,:w].astype('float32');fy=yy/max(1,rh)
    dx=(.55+2.6*fy)*np.sin(.58*yy-1.6*t)+(.32+1.4*fy)*np.sin(.23*yy+.85*t)
    a=cv.remap(cv.cvtColor(raw,cv.COLOR_RGBA2mRGBA),xx+dx,yy,cv.INTER_LINEAR)
    a=cv.cvtColor(a,cv.COLOR_mRGBA2RGBA);gate=strength*(1-fy)**1.3*(.65+.35*np.cos(.76*yy-t*.55))
    a[:,:,3]=np.uint8(a[:,:,3]*gate);a[:,:,:3]=np.uint8(a[:,:,:3]*.78+np.array([173,189,184])*.22)
    shadow=Image.fromarray(a);im.paste(shadow,(left,level),shadow)


def ease(x):
    x=min(1,max(0,x));return x*x*(3-2*x)
