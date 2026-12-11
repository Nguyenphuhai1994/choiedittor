"""Editable ASS project model shared by browser preview and FFmpeg export."""
from pathlib import Path
import json,re,math,hashlib,shutil,uuid,subprocess,time,os
from PIL import ImageFont
APP=Path(__file__).resolve().parent;ROOT=Path(os.environ.get('CHOI_WORKSPACE',str(APP)));SOURCE=Path(os.environ.get('CHOI_LEGACY_SOURCE',str(ROOT/'outputs/maori-style-v5')));DATA=APP/'data';FONTS=DATA/'fonts';FONTS.mkdir(parents=True,exist_ok=True)
ASSET=Path(os.environ.get('CHOI_FONT_LIBRARY',str(DATA/'font-library')));DURATION=77.133333
SOURCE_ASS=DATA/'source.ass' if (DATA/'source.ass').exists() else SOURCE/'typography.ass'
HEADER=(SOURCE_ASS if SOURCE_ASS.exists() else APP/'templates/default.ass').read_text().split('Dialogue:')[0]
FONT_DB=DATA/'fonts.json'
def metadata(path,fid,label=None):
 face=ImageFont.truetype(str(path),100);family,style=face.getname();asc,desc=face.getmetrics()
 return dict(id=fid,name=label or f'{family} · {style}',family=family,style=style,file=Path(path).name,url=f'/fonts/{fid}',metricScale=100/(asc+desc))
def fonts():return json.loads(FONT_DB.read_text()) if FONT_DB.exists() else []
def init_fonts():
 rows=fonts()
 candidates=[os.environ.get('CHOI_DEFAULT_FONT',''),str(APP/'assets/default.ttf'),'/System/Library/Fonts/Supplemental/Arial.ttf','/Library/Fonts/Arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/arial.ttf')]
 default=next((Path(f) for f in candidates if f and Path(f).is_file()),None)
 for fid,name,label in [('headline','headline.ttf','Headline'),('caption','caption.otf','Caption'),('script','script.ttf','Script')]:
  if any(f['id']==fid for f in rows):continue
  source=SOURCE/'fonts'/name
  if not source.is_file():source=default
  if source is None:raise RuntimeError('Chưa có font mặc định. Đặt CHOI_DEFAULT_FONT tới một font .ttf/.otf rồi chạy lại.')
  dest=FONTS/(fid+source.suffix.lower());shutil.copyfile(source,dest);rows.append(metadata(dest,fid,label))
 FONT_DB.write_text(json.dumps(rows,ensure_ascii=False,indent=2));return rows
def timecode(s):
 h,m,sec=s.split(':');return int(h)*3600+int(m)*60+float(sec)
def stamp(t):
 q=round(max(t,0)*100);return f'{q//360000}:{q//6000%60:02}:{q//100%60:02}.{q%100:02}'
def value(tags,name,default):
 m=re.findall(r'\\'+re.escape(name)+r'(-?\d+(?:\.\d+)?)',tags);return float(m[-1]) if m else default
def tag_color(tags):
 m=re.findall(r'\\(?:1?c)&H([0-9A-Fa-f]{6})&',tags);h=m[-1] if m else 'FFFFFF';return '#'+h[4:6]+h[2:4]+h[:2]
def parse_source():
 fs=init_fonts();raw=[]
 for line in SOURCE_ASS.read_text().splitlines():
  if not line.startswith('Dialogue:'):continue
  a=line[9:].strip().split(',',9);payload=a[9];m=re.match(r'\{([^}]+)\}(.*)',payload);tags,txt=m.groups() if m else ('',payload)
  raw.append(dict(z=int(a[0]),start=timecode(a[1]),end=timecode(a[2]),style=a[3],tags=tags,text=txt))
 layers=[];shapes=[];glows={}
 for r in raw:
  if r'\p1' in r['tags']:
   if '1168' in r['text']:continue # use native font strikeout tied to the price
   shapes.append(r);continue
  key=(r['text'],r['start'],r['end'])
  if r['z']==2 and r'\blur12' in r['tags']:glows[key]=r;continue
  tags=r['tags'];move=re.search(r'\\move\(([^)]+)\)',tags);pos=re.search(r'\\pos\(([^)]+)\)',tags)
  coords=[float(x) for x in (move or pos).group(1).split(',')] if move or pos else [540,960]
  x,y=coords[2:4] if move else coords[:2]
  family=re.findall(r'\\fn([^\\]+)',tags);family=family[-1] if family else ('SVN-Gilroy' if r['style']=='Caption' else 'Anton')
  fid=next((f['id'] for f in fs if f['family']==family),'headline');caption=r['style']=='Caption'
  layers.append(dict(id=uuid.uuid4().hex[:12],text=r['text'].replace(r'\N','\n'),start=r['start'],end=r['end'],z=r['z'],x=x,y=y,size=value(tags,'fs',51 if caption else 145),fontId=fid,fontFamily=family,color=tag_color(tags),rotation=value(tags,'frz',0),stroke=value(tags,'bord',3 if caption else 0),shadow=value(tags,'shad',2 if caption else 0),opacity=1,enabled=True,animation='original',align=5,kind='caption' if caption else 'title',strike=r['text']=='66.500.000đ',original=r,glow=glows.get(key)))
 return dict(version=1,name='Maori V5 · Chỉnh sửa chữ',width=1080,height=1920,fps=30,duration=DURATION,layers=layers,graphics=shapes,showGraphics=True,header=HEADER)
def legacy_original():
 p=DATA/'original.json'
 if not p.exists():p.write_text(json.dumps(parse_source(),ensure_ascii=False,indent=2))
 return json.loads(p.read_text())
def legacy_project():
 p=DATA/'project.json';return json.loads(p.read_text()) if p.exists() else legacy_original()
def validate(p):
 if not isinstance(p,dict) or not isinstance(p.get('layers'),list) or len(p['layers'])>500:raise ValueError('Dự án không hợp lệ hoặc quá 500 lớp chữ.')
 p=json.loads(json.dumps(p));info=project_info(p.get('id','maori-v5'));p.update(id=info['id'],width=info['width'],height=info['height'],duration=float(p.get('duration',info['duration'])),fps=info['fps'],version=2,mediaUrl=info['mediaUrl']);duration=info['duration']
 duration=float(p.get('duration',duration));
 if not math.isfinite(duration) or not .1<=duration<=14400:raise ValueError('Thời lượng dự án không hợp lệ.')
 p['duration']=duration
 allowed={f['id'] for f in fonts()}
 ids=set()
 for l in p['layers']:
  if not isinstance(l.get('text'),str) or len(l['text'])>4000:raise ValueError('Nội dung chữ không hợp lệ.')
  if l.get('id') in ids or not re.fullmatch(r'[\w-]{1,80}',str(l.get('id',''))):raise ValueError('Mã lớp chữ không hợp lệ.')
  ids.add(l['id'])
  for name,low,high in [('start',0,duration),('end',0,duration),('x',-info['width'],info['width']*2),('y',-info['height'],info['height']*2),('size',8,1200),('rotation',-180,180),('opacity',0,1),('stroke',0,30),('shadow',0,30),('z',0,100)]:
   v=float(l.get(name,0))
   if not math.isfinite(v) or not low<=v<=high:raise ValueError(f'Giá trị {name} nằm ngoài giới hạn.')
   l[name]=v
  if l['end']-l['start']<.05:raise ValueError('Mỗi đoạn chữ cần dài ít nhất 0,05 giây.')
  if l.get('fontId') not in allowed:raise ValueError('Font chưa được tải vào dự án.')
  if not re.fullmatch(r'#[0-9a-fA-F]{6}',l.get('color','')):raise ValueError('Màu chữ không hợp lệ.')
  if l.get('animation') not in ['original','none','fade','slide','pop']:raise ValueError('Hiệu ứng không hợp lệ.')
  l['align']=int(l.get('align',5))
  if l['align'] not in [4,5,6]:l['align']=5
 from media_engine import validate_media
 if p.get('mediaTracks') is not None:validate_media(p)
 for l in p['layers']:
  keys=l.get('keyframes',[])
  if len(keys)>500:raise ValueError('Tối đa 500 keyframe trên mỗi đoạn chữ.')
  for k in keys:
   for name,low,high in [('time',0,l['end']-l['start']),('x',-info['width'],info['width']*2),('y',-info['height'],info['height']*2),('size',8,1200),('rotation',-180,180),('opacity',0,1)]:
    if name not in k or not math.isfinite(float(k[name])) or not low<=float(k[name])<=high+.001:raise ValueError('Keyframe chữ không hợp lệ.')
   if k.get('ease','linear') not in ['linear','ease','hold']:raise ValueError('Kiểu keyframe không hợp lệ.')
  l['keyframes']=sorted(keys,key=lambda k:k['time'])
 return p
def save_project(p):
 p=validate(p);dest=PROJECTS/p['id']/'project.json'
 if dest.exists():
  b=dest.parent/'backups';b.mkdir(exist_ok=True);shutil.copy2(dest,b/f'{time.time_ns()}.json')
  for q in sorted(b.glob('*.json'))[:-20]:q.unlink()
 temp=dest.with_name(dest.name+'.'+uuid.uuid4().hex+'.tmp');temp.write_text(json.dumps(p,ensure_ascii=False,indent=2));temp.replace(dest);return p
def remove_transform(s):
 while True:
  m=re.search(r'\\t\(',s)
  if not m:break
  depth=1;i=m.end()
  while i<len(s) and depth:
   if s[i]=='(':depth+=1
   elif s[i]==')':depth-=1
   i+=1
  s=s[:m.start()]+s[i:]
 return s
def event_text(l,glow=False):
 src=(l.get('glow') if glow else l.get('original')) or {};tags=src.get('tags','');orig=l.get('original') or {};ot=orig.get('tags','')
 # Keep the original animation and change only its anchor, not its travel.
 m=re.search(r'\\move\(([^)]+)\)',ot)
 if l['animation']=='original' and m:
  a=[float(x) for x in m.group(1).split(',')];dx=l['x']-a[2];dy=l['y']-a[3];a[:4]=[a[0]+dx,a[1]+dy,l['x'],l['y']];position=r'\move('+','.join(f'{v:g}' for v in a)+')'
 else:position=rf'\pos({l["x"]:g},{l["y"]:g})'
 tags=re.sub(r'\\(?:move|pos)\([^)]+\)','',tags)
 if l['animation']!='original':
  tags=remove_transform(tags);tags=re.sub(r'\\(?:fad|fade)\([^)]+\)|\\(?:fscx|fscy|blur)[\d.-]+','',tags)
  if l['animation']=='fade':tags+=r'\fad(180,140)'
  if l['animation']=='slide':position=rf'\move({l["x"]:g},{l["y"]+45:g},{l["x"]:g},{l["y"]:g},0,220)';tags+=r'\fad(100,100)'
  if l['animation']=='pop':tags+=r'\fscx115\fscy115\t(0,180,\fscx100\fscy100)\fad(80,100)'
 tags=re.sub(r'\\fn[^\\]+|\\fs(?!c)[\d.]+|\\(?:1?c)&H[0-9a-fA-F]+&|\\frz[\d.-]+|\\alpha&H[0-9a-fA-F]+&|\\an\d|\\s[01](?!\d)','',tags)
 family=l.get('fontFamily') or next(f['family'] for f in fonts() if f['id']==l['fontId']);family=family.replace('\\','').replace('{','').replace('}','')
 c=l['color'][1:];bgr=c[4:6]+c[2:4]+c[:2];opacity=l['opacity']*(.60 if glow else 1);alpha=round((1-opacity)*255)
 tags+=position+rf'\an{l["align"]}\fn{family}\fs{l["size"]:g}\c&H{bgr}&\frz{l["rotation"]:g}\alpha&H{alpha:02X}&\s{1 if l.get("strike") else 0}'
 if glow:tags+=r'\blur12\bord0\shad0'
 else:tags+=rf'\bord{l["stroke"]:g}\shad{l["shadow"]:g}'
 # Literal text is not allowed to become ASS override instructions.
 text=l['text'].replace('\\','＼').replace('{','｛').replace('}','｝').replace('\r','').replace('\n',r'\N')
 return '{'+tags+'}'+text

def keyframe_value(l,t):
 keys=l.get('keyframes',[]);v=dict(l)
 if not keys:return v
 a=b=keys[0]
 if t>=keys[-1]['time']:a=b=keys[-1]
 else:
  for x,y in zip(keys,keys[1:]):
   if x['time']<=t<=y['time']:a,b=x,y;break
 u=0 if b['time']==a['time'] else max(0,min(1,(t-a['time'])/(b['time']-a['time'])))
 if a.get('ease')=='ease':u=u*u*(3-2*u)
 if a.get('ease')=='hold':u=0
 for prop in ['x','y','size','rotation','opacity']:v[prop]=a[prop]+(b[prop]-a[prop])*u
 return v

def compile_ass(p):
 p=validate(p);lines=[]
 if p.get('showGraphics',True):
  for g in original_project(p['id']).get('graphics',[]):lines.append((g['start'],g['z'],f'Dialogue: {g["z"]},{stamp(g["start"])},{stamp(g["end"])},{g["style"]},,0,0,0,,{{{g["tags"]}}}{g["text"]}'))
 for l in p['layers']:
  if not l.get('enabled',True):continue
  for glow in ([True,False] if l.get('glow') else [False]):
   z=max(0,int(l['z'])-(1 if glow else 0));style=(l.get('original') or {}).get('style','Caption' if l.get('kind')=='caption' else 'Main')
   if l.get('keyframes'):
    # Static events per output frame provide exact x/y animation in both libass
    # preview and export. ASS transforms cannot animate arbitrary positions.
    fps=p['fps'];count=math.ceil((l['end']-l['start'])*fps)
    for i in range(count):
     t=i/fps;v=keyframe_value(l,t);v.update(animation='none',original={'tags':'','style':style},glow=None);start=l['start']+t;end=min(l['end'],start+1/fps)
     lines.append((start,z,f'Dialogue: {z},{stamp(start)},{stamp(end)},{style},,0,0,0,,{event_text(v,glow)}'))
   else:
    lines.append((l['start'],z,f'Dialogue: {z},{stamp(l["start"])},{stamp(l["end"])},{style},,0,0,0,,{event_text(l,glow)}'))
 header=HEADER.replace('PlayResX: 1080',f'PlayResX: {p["width"]}').replace('PlayResY: 1920',f'PlayResY: {p["height"]}');return header+'\n'.join(v[2] for v in sorted(lines,key=lambda a:(a[0],a[1])))+'\n'

def catalog():
 index=DATA/'font-library.json'
 if index.exists():return json.loads(index.read_text())
 rows=[];seen=set()
 for p in ASSET.rglob('*'):
  if p.suffix.lower() not in ['.ttf','.otf'] or p.name.lower() in seen:continue
  seen.add(p.name.lower());rows.append(dict(id=hashlib.sha1(str(p).encode()).hexdigest()[:16],name=p.stem,path=str(p)))
 rows.sort(key=lambda r:r['name'].casefold());index.write_text(json.dumps(rows,ensure_ascii=False));return rows
def add_font(path,fid=None,label=None):
 path=Path(path);fid=fid or uuid.uuid4().hex[:16];dest=FONTS/(fid+path.suffix.lower());shutil.copyfile(path,dest);m=metadata(dest,fid,label)
 # Full face name resolves the intended weight when a family has many styles.
 if m['style'].lower() not in ['regular','normal']:m['family']=f'{m["family"]} {m["style"]}'
 rows=fonts();rows=[r for r in rows if r['id']!=fid]+[m];FONT_DB.write_text(json.dumps(rows,ensure_ascii=False,indent=2));return m

def prepare_clean():
 dest=APP/'media/clean.mp4'
 if valid_video(dest):return dest
 WORK=ROOT/'work/style-v5/render';base=WORK/'picture.mp4'
 if not valid_video(base):raise RuntimeError('Thiếu cache hình V5 để tạo nền sạch.')
 # Recover the exact full picture and its three baked motion transitions.
 inputs=['-threads','2','-i',str(base),'-i',str(SOURCE/'maori-style-v5.mp4'),'-loop','1','-i',str(WORK/'gradient.png')]
 g=['[0:v][2:v]overlay=0:0:shortest=1[v0]'];prev='v0'
 for j,cut in enumerate([7.033333,36.85,62.02]):
  p=WORK/f'bridge-{cut:.2f}.mp4';at=(round(cut*30)-6)/30;k=j+3;inputs+=['-i',str(p)]
  g+=[f'[{k}:v]scale=1080:1920,setpts=PTS-STARTPTS+{at}/TB[t{j}]',f'[{prev}][t{j}]overlay=0:0:eof_action=pass:enable=\'between(t,{at},{at+.4-1/30})\'[v{j+1}]'];prev=f'v{j+1}'
 g.append(f'[{prev}]format=yuv420p[out]');temp=dest.with_suffix('.tmp.mp4')
 with (DATA/'prepare.log').open('w') as log:
  r=subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','warning',*inputs,'-filter_complex_threads','1','-filter_complex',';'.join(g),'-map','[out]','-map','1:a','-t',str(DURATION),'-r','30','-c:v','libx264','-preset','veryfast','-crf','18','-threads','4','-c:a','copy','-movflags','+faststart',str(temp)],stdout=log,stderr=log)
 if r.returncode:raise RuntimeError('Không tạo được nền video: '+(DATA/'prepare.log').read_text()[-1000:])
 temp.replace(dest);return dest
def valid_video(p):
 return p.exists() and p.stat().st_size>1000 and subprocess.run(['ffprobe','-v','error',str(p)],capture_output=True).returncode==0

# Reusable project library: media, original text and edits belong to a project.
# Shared fonts and the renderer do not depend on a particular video.
PROJECTS=DATA/'projects';PROJECTS.mkdir(exist_ok=True)
def project_dir(pid):
 if not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',pid):raise ValueError('Mã dự án không hợp lệ.')
 return PROJECTS/pid
def project_info(pid):
 q=project_dir(pid)/'info.json'
 if not q.exists():raise ValueError('Không tìm thấy dự án.')
 return json.loads(q.read_text())
def original_project(pid='maori-v5'):return json.loads((project_dir(pid)/'original.json').read_text())
def project(pid='maori-v5'):
 q=project_dir(pid)/'project.json';return json.loads(q.read_text()) if q.exists() else original_project(pid)
def list_projects():
 result=[]
 for q in PROJECTS.glob('*/info.json'):
  info=json.loads(q.read_text());p=project(info['id']);info.update(name=p.get('name',info['name']),duration=p['duration'],layers=len(p['layers']),modified=(q.parent/'project.json').stat().st_mtime if (q.parent/'project.json').exists() else q.stat().st_mtime);result.append(info)
 return sorted(result,key=lambda r:r['modified'],reverse=True)
def probe(path):
 d=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],text=True));v=next((v for v in d['streams'] if v['codec_type']=='video'),None)
 if not v:raise ValueError('Tệp không có video.')
 duration=float(d['format'].get('duration',v.get('duration',0)));w=int(v['width']);h=int(v['height'])
 rotation=next((abs(int(s.get('rotation',0))) for s in v.get('side_data_list',[]) if 'rotation' in s),0)
 if rotation%180:w,h=h,w
 a,b=(v.get('avg_frame_rate','30/1') or '30/1').split('/');fps=float(a)/float(b) if float(b) else 30
 if not .1<=duration<=14400 or not 16<=w<=7680 or not 16<=h<=7680:raise ValueError('Video cần dài 0,1 giây–4 giờ, tối đa 8K.')
 return dict(width=w,height=h,duration=duration,fps=round(fps,3),hasAudio=any(s['codec_type']=='audio' for s in d['streams']))
def create_project(video,name=None,copy=True):
 video=Path(video);meta=probe(video);pid=uuid.uuid4().hex[:16];folder=project_dir(pid);folder.mkdir();dest=folder/('video'+video.suffix.lower())
 if copy:shutil.copy2(video,dest)
 else:video.replace(dest)
 info=dict(id=pid,name=name or video.stem,**meta,mediaFile=dest.name,mediaUrl=f'/projects/{pid}/media');(folder/'info.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
 p=dict(version=2,id=pid,name=info['name'],width=meta['width'],height=meta['height'],duration=meta['duration'],fps=meta['fps'],mediaUrl=info['mediaUrl'],layers=[],graphics=[],showGraphics=False)
 (folder/'original.json').write_text(json.dumps(p,ensure_ascii=False));save_project(p);return p
def migrate_library():
 init_fonts();folder=project_dir('maori-v5')
 if not (folder/'info.json').exists() and (APP/'media/clean.mp4').is_file() and SOURCE_ASS.is_file():
  folder.mkdir(exist_ok=True);meta=probe(APP/'media/clean.mp4');info=dict(id='maori-v5',name='Maori V5',**meta,mediaFile=str(APP/'media/clean.mp4'),mediaUrl='/projects/maori-v5/media');(folder/'info.json').write_text(json.dumps(info,ensure_ascii=False))
  for name,p in [('original.json',legacy_original()),('project.json',legacy_project())]:
   p.update(id='maori-v5',version=2,mediaUrl=info['mediaUrl']);(folder/name).write_text(json.dumps(p,ensure_ascii=False,indent=2))
 return list_projects()
def media_path(pid):
 info=project_info(pid);p=Path(info['mediaFile']);return p if p.is_absolute() else project_dir(pid)/p
def import_text(pid,p):
 current=project(pid);current.update(name=p.get('name',current['name']),layers=p.get('layers',[]),showGraphics=False)
 # General imports allow structured editable text, never drawing commands.
 for l in current['layers']:
  l.setdefault('id',uuid.uuid4().hex[:12]);l.setdefault('kind','title');l.setdefault('enabled',True);l.setdefault('animation','fade');l.setdefault('align',5);l.setdefault('z',3);l.setdefault('rotation',0);l.setdefault('opacity',1);l.setdefault('stroke',0);l.setdefault('shadow',2);l.setdefault('fontId','headline');l.setdefault('fontFamily',next(f['family'] for f in fonts() if f['id']==l['fontId']));l.setdefault('x',current['width']/2);l.setdefault('y',current['height']/2);l.setdefault('size',current['height']*.09);l.setdefault('color','#FFFFFF');l['glow']=None;l['original']={'tags':'','style':'Caption' if l['kind']=='caption' else 'Main'}
 return save_project(current)

if __name__=='__main__':
 print(migrate_library())
