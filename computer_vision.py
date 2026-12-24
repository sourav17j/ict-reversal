"""Experimental chart-image heuristics. Pixel-derived prices are never asserted."""
from io import BytesIO
import numpy as np
from PIL import Image, UnidentifiedImageError

def inspect_chart(image_bytes):
    if len(image_bytes)>12*1024*1024: raise ValueError("Image exceeds 12 MB limit.")
    try: image=Image.open(BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError,OSError) as e: raise ValueError("Unsupported or corrupted image.") from e
    if image.width<250 or image.height<150: raise ValueError("Chart image is too small for analysis.")
    arr=np.asarray(image); h,w,_=arr.shape
    try:
        import cv2
        hsv=cv2.cvtColor(arr,cv2.COLOR_RGB2HSV)
        # Green/red pixel candidates are common chart themes, not guaranteed candle colors.
        green=((hsv[:,:,0]>35)&(hsv[:,:,0]<95)&(hsv[:,:,1]>70)&(hsv[:,:,2]>70))
        red=(((hsv[:,:,0]<12)|(hsv[:,:,0]>170))&(hsv[:,:,1]>70)&(hsv[:,:,2]>70))
        edges=cv2.Canny(cv2.cvtColor(arr,cv2.COLOR_RGB2GRAY),60,150)
        edge_density=float(edges.mean()/255)
    except ImportError:
        green=np.zeros((h,w),dtype=bool); red=np.zeros((h,w),dtype=bool); edge_density=None
    annotated=image.copy()
    return {"image":image,"annotated":annotated,"width":w,"height":h,"quality":"usable" if edge_density is None or edge_density>0.01 else "low contrast",
            "green_pixel_fraction":float(green.mean()),"red_pixel_fraction":float(red.mean()),"edge_density":edge_density,
            "warning":"Experimental color/edge heuristics only. Chart candles, swings, FVGs and prices are not reliably identified without chart-specific calibration."}
