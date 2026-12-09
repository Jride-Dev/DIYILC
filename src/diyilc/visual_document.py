"""Bounded document extraction; called in the disposable analysis worker, never at startup."""
import base64,io,math,re
from xml.etree import ElementTree as ET

MAX_BYTES=20_000_000
MAX_PIXELS=12_000_000
MAX_PAGES=20

def numbers(text):return [float(v) for v in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?',text)]

def page_range(text,count):
    result=set()
    for token in text.split(','):
        parts=token.strip().split('-')
        if len(parts)>2 or not all(p.isdigit() for p in parts):raise ValueError('Use page numbers or ranges such as 1-3,5')
        a=int(parts[0]);b=int(parts[-1])
        if not 1<=a<=b<=count<=MAX_PAGES:raise ValueError('Page range outside document limits')
        result.update(range(a-1,b))
    return sorted(result)

def image_bytes(image):
    from PySide6.QtCore import QBuffer,QIODevice
    buffer=QBuffer();buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer,'PNG'):raise ValueError('Could not encode document preview')
    return base64.b64encode(bytes(buffer.data())).decode()

def transform_svg(text):
    from PySide6.QtGui import QTransform
    transform=QTransform();pos=0
    for match in re.finditer(r'(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^)]*)\)',text):
        if text[pos:match.start()].strip(' ,\t\r\n'):raise ValueError('Unsupported SVG transform')
        pos=match.end();kind=match[1];v=numbers(match[2])
        if not all(math.isfinite(n) for n in v):raise ValueError('Nonfinite SVG transform')
        t=QTransform()
        if kind=='matrix' and len(v)==6:t=QTransform(*v)
        elif kind=='translate' and len(v) in (1,2):t.translate(v[0],v[1] if len(v)==2 else 0)
        elif kind=='scale' and len(v) in (1,2):t.scale(v[0],v[-1])
        elif kind=='rotate' and len(v) in (1,3):
            if len(v)==3:t.translate(v[1],v[2])
            t.rotate(v[0])
            if len(v)==3:t.translate(-v[1],-v[2])
        elif kind in ('skewX','skewY') and len(v)==1:t.shear(math.tan(math.radians(v[0])) if kind=='skewX' else 0,math.tan(math.radians(v[0])) if kind=='skewY' else 0)
        else:raise ValueError('Unsupported SVG transform arguments')
        transform=t*transform
    if text[pos:].strip(' ,\t\r\n'):raise ValueError('Unsupported SVG transform')
    return transform

def path_points(data):
    """Extract exact straight segments; preserve curves as unresolved geometric evidence."""
    tokens=re.findall(r'[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?',data)
    if re.sub(r'[\s,]','',data)!= ''.join(tokens):raise ValueError('Unsupported SVG path syntax')
    count={'M':2,'L':2,'H':1,'V':1,'C':6,'S':4,'Q':4,'T':2,'A':7};i=0;command='';x=y=0;start=(0,0);parts=[];current=[];curves=False
    while i<len(tokens):
        if tokens[i].isalpha():command=tokens[i];i+=1
        upper=command.upper()
        if upper=='Z':
            current.append(start);parts.append(current);current=[];x,y=start;command='';continue
        if upper not in count:raise ValueError('Unsupported SVG path command '+command)
        n=count[upper];values=tokens[i:i+n]
        if len(values)!=n or any(v.isalpha() for v in values):raise ValueError('Incomplete SVG path')
        v=list(map(float,values));i+=n
        if upper in ('H','V'):nx,ny=(v[0]+(x if command.islower() else 0),y) if upper=='H' else (x,v[0]+(y if command.islower() else 0))
        else:nx,ny=v[-2]+(x if command.islower() else 0),v[-1]+(y if command.islower() else 0)
        if upper=='M':
            if current:parts.append(current)
            current=[];start=(nx,ny);command='l' if command.islower() else 'L'
        if upper not in ('M','L','H','V'):curves=True
        current.append((nx,ny));x,y=nx,ny
    if current:parts.append(current)
    return parts,curves

def extract_svg(raw):
    from PySide6.QtGui import QTransform
    if re.search(rb'<!DOCTYPE|<!ENTITY|<\?xml-stylesheet',raw,re.I):raise ValueError('SVG declarations/external stylesheets are not allowed')
    root=ET.fromstring(raw);allowed={'svg','g','line','polyline','polygon','path','rect','circle','ellipse','text','tspan','title','desc'}
    for node in root.iter():
        tag=node.tag.split('}')[-1]
        if tag not in allowed:raise ValueError('Unsupported/unsafe SVG element '+tag)
        for key,value in node.attrib.items():
            if key.lower().split('}')[-1].startswith('on') or key.split('}')[-1] in ('href','filter','mask','clip-path') or re.search(r'url\s*\(|@import|javascript:',value,re.I):raise ValueError('External/active SVG content is not supported')
        if tag=='tspan' and ('x' not in node.attrib or 'y' not in node.attrib):raise ValueError('Flowed SVG tspan text requires explicit x/y anchors; convert text to positioned spans')
        if any(k in node.attrib for k in ('dx','dy','textLength')):raise ValueError('Unsupported SVG text positioning; explicit x/y anchors required')
    box=numbers(root.get('viewBox',''))
    if box:
        if len(box)!=4:raise ValueError('Invalid SVG viewBox')
        left,top,width,height=box
    else:
        def length(value):
            match=re.fullmatch(r'([\d.]+)(px|pt|mm|cm|in)?',value)
            if not match:raise ValueError('Unsupported SVG dimensions')
            return float(match[1])*{'px':1,'pt':96/72,'mm':96/25.4,'cm':96/2.54,'in':96,None:1}[match[2]]
        left=top=0;width=length(root.get('width','800'));height=length(root.get('height','600'))
    if not all(math.isfinite(v) for v in (left,top,width,height)) or min(width,height)<=0 or max(width,height)>100000:raise ValueError('SVG dimensions outside limits')
    shapes=[];texts=[]
    offset=QTransform().translate(-left,-top)
    def walk(node,parent):
        tag=node.tag.split('}')[-1]
        if tag=='svg' and node is not root:raise ValueError('Nested SVG viewports are not yet supported')
        matrix=transform_svg(node.get('transform',''))*parent
        def mapped(points):return [tuple(matrix.map(float(x),float(y))) for x,y in points]
        data={'element_id':node.get('id',''),'method':'svg-native','primitive':tag,'transform':[matrix.m11(),matrix.m12(),matrix.m21(),matrix.m22(),matrix.dx(),matrix.dy()]}
        if tag=='line':data['points']=mapped([(float(node.get('x1',0)),float(node.get('y1',0))),(float(node.get('x2',0)),float(node.get('y2',0)))]);shapes.append(data)
        elif tag in ('polyline','polygon'):
            v=numbers(node.get('points',''))
            if len(v)%2:raise ValueError('Odd SVG point count')
            points=list(zip(v[::2],v[1::2]));data['points']=mapped(points+points[:1] if tag=='polygon' else points);shapes.append(data)
        elif tag=='path':
            parts,curves=path_points(node.get('d',''))
            for points in parts:shapes.append(dict(data,points=mapped(points),curves=curves,original_path=node.get('d','')))
        elif tag in ('rect','circle','ellipse'):
            x=float(node.get('x',node.get('cx',0)));y=float(node.get('y',node.get('cy',0)))
            w=float(node.get('width',node.get('r',node.get('rx',1))));h=float(node.get('height',node.get('r',node.get('ry',1))))
            if tag!='rect':x-=w;y-=h;w*=2;h*=2
            shapes.append(dict(data,points=mapped([(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)]),curves=tag!='rect'))
        elif tag in ('text','tspan') and node.text and node.text.strip():
            x=numbers(node.get('x','0'));y=numbers(node.get('y','0'));point=mapped([(x[0],y[0])])[0]
            texts.append(dict(data,text=node.text.strip(),position=point))
        for child in node:walk(child,matrix)
        if len(shapes)+len(texts)>3000:raise ValueError('SVG primitive limit exceeded')
    walk(root,offset)
    return width,height,shapes,texts

def extract_pdf(raw,index):
    from pypdf import PdfReader
    reader=PdfReader(io.BytesIO(raw),strict=True)
    if reader.is_encrypted:raise ValueError('Encrypted PDFs are not supported')
    count=len(reader.pages)
    if not 1<=count<=MAX_PAGES or not 0<=index<count:raise ValueError('PDF page count/index outside limits (maximum 20)')
    page=reader.pages[index]
    if page.rotation:
        from pypdf import PdfWriter
        writer=PdfWriter();page=writer.add_page(page);page.transfer_rotation_to_content()
    box=page.cropbox;width=float(box.width);height=float(box.height);left=float(box.left);top=float(box.top)
    if min(width,height)<=0 or max(width,height)>100000:raise ValueError('Invalid PDF page geometry')
    shapes=[];texts=[];current=[];start=None;images=0;curves=False;operations=0;form_objects=False
    def point(x,y,m):return (float(x)*m[0]+float(y)*m[2]+m[4]-left,top-(float(x)*m[1]+float(y)*m[3]+m[5]))
    def operand(op,args,cm,tm):
        nonlocal current,start,images,curves,operations,form_objects
        operations+=1
        if operations>100000:raise ValueError('PDF operator limit exceeded')
        if op==b'm':
            if len(current)>1:shapes.append({'primitive':'path','points':current,'curves':curves,'method':'pdf-native'})
            current=[point(*args[:2],cm)];start=current[0];curves=False
        elif op==b'l':current.append(point(*args[:2],cm))
        elif op in (b'c',b'v',b'y'):current.append(point(*args[-2:],cm));curves=True
        elif op==b'h' and start:current.append(start)
        elif op==b're':
            x,y,w,h=map(float,args);shapes.append({'primitive':'rect','points':[point(a,b,cm) for a,b in [(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)]],'method':'pdf-native'})
        elif op in (b'S',b's',b'f',b'F',b'f*',b'B',b'B*',b'b',b'b*',b'n'):
            if len(current)>1:shapes.append({'primitive':'path','points':current,'curves':curves,'method':'pdf-native'})
            current=[];curves=False
        elif op==b'Do':
            obj=page.get('/Resources',{}).get('/XObject',{}).get(args[0])
            if obj and obj.get_object().get('/Subtype')=='/Image':images+=1
            elif obj:form_objects=True
        if len(shapes)>3000:raise ValueError('PDF path limit exceeded')
    def text(value,cm,tm,font,size):
        if value.strip():
            x,y=point(tm[4],tm[5],cm);texts.append({'text':value.strip(),'position':(x,y),'font_size':float(size),'method':'pdf-native'})
        if len(texts)>3000:raise ValueError('PDF text limit exceeded')
    page.extract_text(visitor_operand_before=operand,visitor_text=text)
    mode='MIXED PDF' if images and (shapes or texts) else 'RASTER PDF' if images else 'VECTOR PDF'
    return {'width':width,'height':height,'page_count':count,'classification':mode,'shapes':shapes,'texts':texts,'warnings':['PDF Form XObject extraction is incomplete; rendered content requires manual review'] if form_objects else [],'coordinate_system':'top-left cropped page points; page rotation normalized'}

def process_image(image,options):
    import cv2,numpy as np
    from PySide6.QtGui import QImage,QPainter
    cv2.setNumThreads(1)
    if image.hasAlphaChannel():
        opaque=QImage(image.size(),QImage.Format.Format_RGB32);opaque.fill(0xffffffff);painter=QPainter(opaque);painter.drawImage(0,0,image);painter.end();image=opaque
    image=image.convertToFormat(QImage.Format.Format_RGB888);array=np.frombuffer(image.constBits(),dtype=np.uint8).reshape(image.height(),image.bytesPerLine())[:,:image.width()*3].reshape(image.height(),image.width(),3).copy()
    adjusted=np.clip(array.astype(np.float32)*float(options.get('contrast',1))+float(options.get('brightness',0)),0,255).astype(np.uint8)
    gray=cv2.cvtColor(adjusted,cv2.COLOR_RGB2GRAY);smooth=cv2.medianBlur(gray,3)
    binary=cv2.adaptiveThreshold(smooth,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY,31,10)
    lines=cv2.HoughLinesP(255-binary,1,np.pi/180,threshold=25,minLineLength=18,maxLineGap=0)
    segments=lines.reshape(-1,4)[:500].tolist() if lines is not None else []
    contours,_=cv2.findContours(255-binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    boxes=[]
    for contour in sorted(contours,key=cv2.contourArea,reverse=True)[:1000]:
        x,y,w,h=cv2.boundingRect(contour)
        if 8<w<image.width()*.6 and 8<h<image.height()*.6:boxes.append([x,y,w,h])
        if len(boxes)>=200:break
    angles=[math.degrees(math.atan2(y2-y1,x2-x1)) for x1,y1,x2,y2 in segments]
    residual=[((angle+45)%90)-45 for angle in angles if abs(((angle+45)%90)-45)<15]
    angle=float(np.median(residual)) if residual else 0
    display=binary if options.get('threshold') else gray if options.get('grayscale') else adjusted
    if display.ndim==2:result=QImage(display.data,display.shape[1],display.shape[0],display.strides[0],QImage.Format.Format_Grayscale8).copy()
    else:result=QImage(display.data,display.shape[1],display.shape[0],display.strides[0],QImage.Format.Format_RGB888).copy()
    return result,segments,boxes,angle

def analyze(raw,suffix,index=0,options=None):
    from PySide6.QtCore import QBuffer,QByteArray,QIODevice,QSize,QRectF
    from PySide6.QtGui import QImage,QImageReader,QPainter
    options=options or {}
    if len(raw)>MAX_BYTES:raise ValueError('Visual source exceeds 20 MB')
    document={'page_count':1,'classification':'RASTER IMAGE','shapes':[],'texts':[],'warnings':[],'coordinate_system':'original image pixels'}
    if suffix=='.pdf':
        # Native structure is examined before rendering, never inferred from rasterized text.
        document=extract_pdf(raw,index)
        from PySide6.QtPdf import QPdfDocument
        buffer=QBuffer();buffer.setData(QByteArray(raw));buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        pdf=QPdfDocument();pdf.load(buffer)
        if pdf.status()!=QPdfDocument.Status.Ready:raise ValueError('PDF rendering failed')
        size=pdf.pagePointSize(index);scale=min(2,1600/max(size.width(),size.height()));width=max(1,round(size.width()*scale));height=max(1,round(size.height()*scale));image=pdf.render(index,QSize(width,height))
        if image.isNull():raise ValueError('Empty PDF render')
        pdf.close()
        opaque=QImage(image.size(),QImage.Format.Format_RGB32);opaque.fill(0xffffffff);painter=QPainter(opaque);painter.drawImage(0,0,image);painter.end();image=opaque
    elif suffix=='.svg':
        w,h,shapes,texts=extract_svg(raw);document.update(width=w,height=h,shapes=shapes,texts=texts,classification='VECTOR SVG',coordinate_system='SVG viewBox with origin offset; nested transforms resolved')
        from PySide6.QtSvg import QSvgRenderer
        renderer=QSvgRenderer(QByteArray(raw))
        if not renderer.isValid():raise ValueError('Invalid SVG render')
        scale=min(2,1600/max(w,h));image=QImage(max(1,round(w*scale)),max(1,round(h*scale)),QImage.Format.Format_RGB32);image.fill(0xffffffff);painter=QPainter(image);renderer.render(painter,QRectF(0,0,image.width(),image.height()));painter.end()
    elif suffix in ('.png','.jpg','.jpeg'):
        buffer=QBuffer();buffer.setData(QByteArray(raw));buffer.open(QIODevice.OpenModeFlag.ReadOnly);reader=QImageReader(buffer);reader.setAllocationLimit(64);size=reader.size()
        if not size.isValid() or size.width()*size.height()>MAX_PIXELS or max(size.width(),size.height())>10000:raise ValueError('Image dimensions exceed 12 MP / 10000 px limits')
        document.update(width=size.width(),height=size.height());reader.setAutoTransform(False)
        scale=min(1,1600/max(size.width(),size.height()));reader.setScaledSize(QSize(max(1,round(size.width()*scale)),max(1,round(size.height()*scale))));image=reader.read()
        if image.isNull():raise ValueError('Could not decode image')
    else:raise ValueError('Use PDF, SVG, PNG, JPG or JPEG')
    processed,segments,boxes,angle=process_image(image,options)
    sx=document['width']/image.width();sy=document['height']/image.height()
    document.update(page=index,preview_width=image.width(),preview_height=image.height(),original_png=image_bytes(image),processed_png=image_bytes(processed),deskew_angle=angle)
    document['raster_segments']=[[(v[0]*sx,v[1]*sy),(v[2]*sx,v[3]*sy)] for v in segments]
    document['raster_regions']=[(x*sx,y*sy,w*sx,h*sy) for x,y,w,h in boxes]
    return document

def propose(document):
    from .visual_review import VisualCandidate
    page=document['page'];items=[]
    for text in document['texts']:
        x,y=text['position'];items.append(VisualCandidate(category='text',page=page,bounds=(x,y-12,max(10,len(text['text'])*6),15),text=text['text'],method=text['method']))
        match=re.fullmatch(r'(RV|SW|PU|[RCQLBJUV])\d+[A-Z]?',text['text'].strip(),re.I)
        if match:
            kind={'R':'resistor','C':'capacitor','L':'inductor','B':'battery','RV':'potentiometer','Q':'transistor','J':'mono_jack','U':'ic','V':'tube','SW':'selector','PU':'single_coil_pickup'}[match[1].upper()]
            items.append(VisualCandidate(page=page,bounds=(x-20,y-25,65,50),reference=text['text'],kind=kind,method='reference-prefix hint; geometry requires review',confidence=.4,unresolved=['Symbol body, value and explicit source terminals require review']))
    shapes=document['shapes'] if document['shapes'] else [{'points':p,'method':'raster Hough; not a conductor','primitive':'line'} for p in document['raster_segments']]
    for shape in shapes[:600]:
        points=shape.get('points',[])
        if len(points)<2:continue
        xs,ys=zip(*points);items.append(VisualCandidate(category='path',page=page,bounds=(min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)),points=points,method=shape['method']+'; unclassified '+shape['primitive'],state='UNRESOLVED',unresolved=['Outline, annotation or conductor? Explicit terminal tracing required']))
    if not document['texts']:
        for box in document['raster_regions'][:100]:
            items.append(VisualCandidate(category='path',page=page,bounds=box,state='UNRESOLVED',
                method='unclassified raster geometry; not a component or conductor',
                unresolved=['Region may be text, symbol or noise; inspect source pixels'],
                evidence={'region_class':'UNKNOWN','suppressed':True,'noncomponent_geometry':True}))
    # Geometric intersections are UNKNOWN proposals; no conductive union is performed here.
    paths=[c for c in items if c.category=='path' and len(c.points)==2][:200];seen=set()
    for i,a in enumerate(paths):
        for b in paths[i+1:]:
            p,q=a.points;r,s=b.points;dx=q[0]-p[0];dy=q[1]-p[1];ex=s[0]-r[0];ey=s[1]-r[1];det=dx*ey-dy*ex
            if abs(det)<1e-8:continue
            t=((r[0]-p[0])*ey-(r[1]-p[1])*ex)/det;u=((r[0]-p[0])*dy-(r[1]-p[1])*dx)/det
            if 0<t<1 and 0<u<1:
                point=(p[0]+t*dx,p[1]+t*dy);key=(round(point[0],1),round(point[1],1))
                if key in seen:continue
                seen.add(key);items.append(VisualCandidate(category='crossing',page=page,points=[point],routes=[a.id,b.id],state='UNRESOLVED',method='geometric intersection; electrical status UNKNOWN',unresolved=['Confirm actual conductors and explicitly decide connected or unconnected']))
            if len(seen)>=100:break
        if len(seen)>=100:break
    for shape in document['shapes']:
        if shape.get('primitive')=='circle':
            points=shape['points'];xs,ys=zip(*points);w=max(xs)-min(xs);h=max(ys)-min(ys)
            if 1<=w<=8 and 1<=h<=8:items.append(VisualCandidate(category='junction',page=page,points=[((min(xs)+max(xs))/2,(min(ys)+max(ys))/2)],state='UNRESOLVED',method='small native circle; possible dot, not verified',unresolved=['Circle may be a junction or annotation']))
    return items
