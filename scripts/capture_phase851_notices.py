"""Development-only capture of published Qt PDF third-party license texts."""
from html.parser import HTMLParser
from urllib.request import urlopen
from urllib.parse import urljoin
from pathlib import Path
import json

class Parser(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.links=[];self.depth=0;self.text=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.links.extend(v for k,v in attrs if k=='href' and '3rdparty' in v)
        if tag=='pre':self.depth+=1
    def handle_endtag(self,tag):
        if tag=='pre':self.depth-=1
    def handle_data(self,value):
        if self.depth:self.text.append(value)

root=Path(__file__).resolve().parents[1]/'src/diyilc/assets/licenses';url='https://doc-snapshots.qt.io/qtpdf/qtpdf-licensing.html'
parser=Parser();parser.feed(urlopen(url,timeout=30).read().decode());records=[]
for href in sorted(set(parser.links)):
    target=urljoin(url,href);item=Parser();item.feed(urlopen(target,timeout=30).read().decode());text=''.join(item.text)
    if not text.strip():raise ValueError('No license text found at '+target)
    path=root/(Path(href).stem+'.txt');path.write_text('Source: '+target+'\n\n'+text,encoding='utf-8');records.append({'file':path.name,'source':target})
(root/'qt-pdf-notice-sources.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8');print('Captured',len(records),'Qt PDF third-party notices')
