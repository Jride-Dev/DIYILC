"""Optional installed Windows OCR. No Python ABI binding, model download or cloud fallback."""
import base64,json,os,subprocess,sys,tempfile,time
from pathlib import Path
from importlib.resources import files

def windows_ocr(document,enabled=True,scale=2):
    status={'engine':'Windows.Media.Ocr','available':False,'model_downloaded':False,'confidence_is_probability':False,'words':[]}
    if not enabled:return dict(status,reason='OCR disabled by user')
    if sys.platform!='win32':return dict(status,reason='Windows OCR is unavailable on this platform; native text/manual tools remain available')
    powershell=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    if not powershell.exists():return dict(status,reason='Windows PowerShell/WinRT bridge unavailable')
    started=time.monotonic()
    try:
        from PySide6.QtGui import QImage
        from PySide6.QtCore import Qt
        image=QImage.fromData(base64.b64decode(document['original_png']));width=image.width();height=image.height()
        factor=min(scale,2400/max(width,height));image=image.scaled(max(1,round(width*factor)),max(1,round(height*factor)),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
        with tempfile.TemporaryDirectory(prefix='DIYILC-ocr-') as folder:
            folder=Path(folder);input_path=folder/'page.png';output=folder/'words.json';image.save(str(input_path))
            result=subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-WindowStyle','Hidden','-File',str(files('diyilc')/'assets/recognition/windows_ocr.ps1'),'-ImagePath',str(input_path),'-OutputPath',str(output)],capture_output=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
            if not output.exists() or output.stat().st_size>2_000_000:return dict(status,reason='OCR returned no bounded result')
            raw=json.loads(output.read_text(encoding='utf-8-sig'))
        if not raw.get('success'):return dict(status,reason=raw.get('error','Installed OCR language unavailable'))
        sx=document['width']/image.width();sy=document['height']/image.height()
        for word in raw['words'][:3000]:
            text=word['text'].strip()
            if text and len(text)<=256:status['words'].append({'text':text,'position':(word['x']*sx,(word['y']+word['height'])*sy),'bounds':(word['x']*sx,word['y']*sy,word['width']*sx,word['height']*sy),'method':'windows-ocr; uncalibrated text proposal'})
        status.update(available=True,language=raw['language'],elapsed_ms=round((time.monotonic()-started)*1000,2),scale=factor)
        return status
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:return dict(status,reason='OCR fallback: '+str(exc),elapsed_ms=round((time.monotonic()-started)*1000,2))


def offline_ocr(document,enabled=True):
    """Lazy optional local models. Explicit paths prohibit engine download fallback."""
    if not enabled:return windows_ocr(document,False)
    started=time.monotonic()
    try:
        import importlib.util
        spec=importlib.util.find_spec('rapidocr')
        if not spec or not spec.origin:return windows_ocr(document,True)
        root=Path(spec.origin).parent;models=root/'models'
        paths={'Det':models/'PP-OCRv6_det_small.onnx','Rec':models/'PP-OCRv6_rec_small.onnx','Cls':models/'ch_ppocr_mobile_v2.0_cls_mobile.onnx'}
        if not all(p.is_file() for p in paths.values()):return dict(windows_ocr(document,True),rapidocr_fallback='Local OCR models missing; no download attempted')
        import hashlib
        manifest=json.loads((files('diyilc')/'assets/recognition/model_manifest.json').read_text(encoding='utf-8'))
        for entry in manifest['models']:
            local=models/entry['file']
            if not local.is_file() or hashlib.sha256(local.read_bytes()).hexdigest()!=entry['sha256']:return dict(windows_ocr(document,True),rapidocr_fallback='OCR model hash mismatch; no download attempted')
        from rapidocr.main import RapidOCR
        import cv2,numpy as np
        params={k+'.model_path':str(p) for k,p in paths.items()}
        params.update({'EngineConfig.onnxruntime.intra_op_num_threads':2,'EngineConfig.onnxruntime.inter_op_num_threads':1,'Global.log_level':'error','Det.limit_side_len':1280,'Det.limit_type':'max','Rec.rec_batch_num':2})
        engine=RapidOCR(params=params)
        image=cv2.imdecode(np.frombuffer(base64.b64decode(document['original_png']),np.uint8),cv2.IMREAD_COLOR)
        result=engine(image);words=[]
        sx=document['width']/image.shape[1];sy=document['height']/image.shape[0]
        if result.boxes is not None:
            for text,box in list(zip(result.txts,result.boxes))[:3000]:
                x=float(min(p[0] for p in box))*sx;y=float(min(p[1] for p in box))*sy
                right=float(max(p[0] for p in box))*sx;bottom=float(max(p[1] for p in box))*sy
                if text and len(text)<=256:
                    import math
                    angle=math.degrees(math.atan2(float(box[1][1]-box[0][1]),float(box[1][0]-box[0][0])))
                    words.append({'text':str(text),'position':(x,bottom),'bounds':(x,y,right-x,bottom-y),'rotation':angle,'quadrilateral':[(float(a)*sx,float(b)*sy) for a,b in box],'method':'RapidOCR local model; uncalibrated text proposal'})
        return {'engine':'RapidOCR 3.10 / ONNX Runtime','available':True,'model_downloaded':False,'words':words,'elapsed_ms':round((time.monotonic()-started)*1000,2),'confidence_is_probability':False}
    except Exception as exc:
        if 'engine' in locals():
            del engine
            import gc
            gc.collect()
        result=windows_ocr(document,True);result['rapidocr_fallback']=type(exc).__name__+': '+str(exc);return result
