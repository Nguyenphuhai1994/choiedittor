"""Reusable video/audio timeline, clip cache, compositing and recoverable trash."""
import json,hashlib,math,subprocess,uuid,shutil,time,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np,cv2
import engine as E
TRANSITIONS=['cut','dissolve','fadeblack','fadewhite','wipeleft','wiperight','zoom','original']
def uid():return uuid.uuid4().hex[:12]
def assets(pid):
 p=E.project_dir(pid)/'assets.json';return json.loads(p.read_text()) if p.exists() else []
def register(pid,path,name=None,copy=False):
 path=Path(path);rows=assets(pid);found=next((a for a in rows if a['path']==str(path.resolve())),None)
 if found:return found
 meta=probe_media(path);aid=uid()
 if copy:
  folder=E.project_dir(pid)/'assets';folder.mkdir(exist_ok=True);dest=folder/(aid+path.suffix.lower());shutil.copy2(path,dest);path=dest
 a=dict(id=aid,path=str(path.resolve()),name=name or path.name,**meta,url=f'/projects/{pid}/asset/{aid}');rows.append(a);(E.project_dir(pid)/'assets.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));return a
def probe_media(path):
 d=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],text=True));v=next((s for s in d['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')),None);a=any(s['codec_type']=='audio' for s in d['streams']);duration=float(d['format'].get('duration',0))
 if not (a or v) or not .03<duration<14401:raise ValueError('Tệp cần có video hoặc âm thanh, dài tối đa 4 giờ.')
 return dict(duration=duration,hasVideo=bool(v),hasAudio=a,width=v['width'] if v else 0,height=v['height'] if v else 0)
def clip(asset,start=0,source=0,duration=None,**kw):
 d=duration if duration is not None else asset['duration']-source
 return dict(id=uid(),assetId=asset['id'],name=asset['name'],start=start,end=start+d,sourceIn=source,speed=1,enabled=True,scale=1,x=0,y=0,opacity=1,rotation=0,volume=1,fadeIn=0,fadeOut=0,transition='cut',transitionDuration=.35,**kw)
def track(name,kind,clips):return dict(id=uid(),name=name,kind=kind,enabled=True,muted=False,volume=1,clips=clips)
def init_timeline(pid):
 p=E.project(pid)
 if p.get('mediaTracks') is not None:
  remember_video_baseline(p);return p
 tracks=[]
 if pid=='maori-v5' and (E.ROOT/'outputs/maori-style-v5/edit-map.json').exists():
  plan=json.loads((E.ROOT/'outputs/maori-style-v5/edit-map.json').read_text());shots=[]
  for i,s in enumerate(plan['shots']):
   path=E.ROOT/f'work/style-v5/render/shot-{i:02}.mp4'
   if not path.exists():continue
   a=register(pid,path,name=f'Cảnh {i+1:02} · {Path(s["path"]).name}');c=clip(a,s['at'],0,s['duration']);c['transition']='original' if any(abs(s['at']-t)<.04 for t in [7.033333,36.85,62.02]) else 'cut';shots.append(c)
  tracks.append(track('Video chính','video',shots));original=json.loads((E.ROOT/'work/edit-plan.json').read_text());voices=[]
  for v in original['voices']:
   at=v['at']-2.4
   if at<-.05:continue
   a=register(pid,v['path']);c=clip(a,max(0,at),v['start'],v['duration']);c['normalizeVoice']=True;voices.append(c)
  tracks.append(track('Thoại gốc / Voice off','audio',voices))
  a=register(pid,plan['music']);c=clip(a,0,plan['music_start'],p['duration']);c.update(volume=.4,fadeIn=.15,fadeOut=1,normalizeMusic=True,duck=True);tracks.append(track('Nhạc nền','audio',[c]))
  src=Path(__import__('os').environ.get('CHOI_RESOURCE_LIBRARY',str(E.DATA/'resource-library')));sound=[]
  for at,name,vol in [(0.02,'mixkit-air-in-a-hit-2161.wav',.11),(6.85,'mixkit-fast-whip-strike-1511.wav',.12),(36.66,'mixkit-paper-slide-1530.wav',.09),(61.83,'mixkit-fast-whip-strike-1511.wav',.10),(67.78,'mixkit-bubble-pop-up-alert-notification-2357.wav',.08),(74.23,'mixkit-paper-slide-1530.wav',.1)]:
   path=next(src.rglob(name),None)
   if path:
    a=register(pid,path);c=clip(a,at,0,min(.65,a['duration']));c.update(volume=vol,fadeOut=.3);sound.append(c)
  tracks.append(track('SFX','audio',sound))
 else:
  a=register(pid,E.media_path(pid));tracks.append(track('Video chính','video',[clip(a)]))
  tracks.append(track('Âm thanh gốc','audio',[clip(a)] if a['hasAudio'] else []));tracks.append(track('Nhạc nền','audio',[]));tracks.append(track('SFX','audio',[]))
 p['mediaTracks']=tracks;p['duration']=E.project_info(pid)['duration'];p['mediaBaseline']=signature(p);p['previewSignature']=p['mediaBaseline'];p['previewUrl']=p['mediaUrl'];p['version']=3
 dest=E.project_dir(pid)/'project.json';shutil.copy2(dest,dest.with_suffix('.pre-multitrack.json'));dest.write_text(json.dumps(p,ensure_ascii=False,indent=2));remember_video_baseline(p);return p
def signature(p):
 def norm(v):
  if isinstance(v,bool):return v
  if isinstance(v,(int,float)):return float(round(v,6))
  if isinstance(v,list):return [norm(x) for x in v]
  if isinstance(v,dict):return {k:norm(x) for k,x in v.items()}
  return v
 return hashlib.sha256(json.dumps(norm(dict(tracks=p.get('mediaTracks',[]),duration=p['duration'],width=p['width'],height=p['height'],fps=p['fps'])),sort_keys=True).encode()).hexdigest()[:24]
def video_state(p):
 return json.loads(json.dumps(dict(tracks=[t for t in p.get('mediaTracks',[]) if t['kind']=='video'],duration=p['duration'],width=p['width'],height=p['height'],fps=p['fps'])),parse_int=float,parse_float=float)
def remember_video_baseline(p):
 dest=E.project_dir(p['id'])/'video-baseline.json'
 if not dest.exists() and signature(p)==p.get('mediaBaseline'):dest.write_text(json.dumps(video_state(p)))
def validate_media(p):
 rows={a['id']:a for a in assets(p['id'])};tracks=p.get('mediaTracks',[])
 if len(tracks)>32:raise ValueError('Tối đa 32 track media.')
 ids=set();n=0
 for t in tracks:
  if t.get('kind') not in ['video','audio']:raise ValueError('Loại track không hợp lệ.')
  if t.get('id') in ids:raise ValueError('Mã track trùng.')
  ids.add(t.get('id'));t['volume']=finite(t.get('volume',1),0,4);t['enabled']=bool(t.get('enabled',True));t['muted']=bool(t.get('muted',False))
  for c in t.get('clips',[]):
   n+=1
   if n>500:raise ValueError('Tối đa 500 clip media.')
   if c.get('id') in ids:raise ValueError('Mã clip trùng.')
   ids.add(c.get('id'));a=rows.get(c.get('assetId'))
   if not a or not a['hasVideo' if t['kind']=='video' else 'hasAudio']:raise ValueError('Clip không có tài nguyên phù hợp.')
   for k,lo,hi,default in [('start',0,14400,0),('end',.03,14400,1),('sourceIn',0,a['duration'],0),('speed',.25,4,1),('volume',0,4,1),('fadeIn',0,30,0),('fadeOut',0,30,0),('scale',.1,5,1),('x',-p['width']*2,p['width']*2,0),('y',-p['height']*2,p['height']*2,0),('opacity',0,1,1),('rotation',-180,180,0),('transitionDuration',.05,2,.35)]:c[k]=finite(c.get(k,default),lo,hi)
   if c['end']-c['start']<.03 or c['end']>p['duration']+.04:raise ValueError('Clip nằm ngoài thời lượng dự án.')
   if c['sourceIn']+(c['end']-c['start'])*c['speed']>a['duration']+.12:raise ValueError(f'Clip {c.get("name","")} vượt quá độ dài source.')
   if c.get('transition','cut') not in TRANSITIONS:raise ValueError('Chuyển cảnh không hợp lệ.')
   c['enabled']=bool(c.get('enabled',True))
 return p
def finite(v,lo,hi):
 v=float(v)
 if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f'Giá trị media phải nằm trong {lo:g}–{hi:g}.')
 return v
def ff(args,log):
 with Path(log).open('w') as f:r=subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error',*map(str,args)],stdout=f,stderr=f)
 if r.returncode:raise RuntimeError(Path(log).read_text()[-1800:])
def transition_video(prev,current,dest,kind,dur,fps,w,h):
 n=max(2,round(min(dur,current['duration'],prev['duration'])*fps));smallw=min(640,w);smallh=round(h*smallw/w/2)*2
 def frames(path,ss):
  raw=subprocess.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(ss),'-i',str(path),'-vf',f'scale={smallw}:{smallh},fps={fps}','-frames:v',str(n),'-pix_fmt','rgb24','-f','rawvideo','-']);arr=np.frombuffer(raw,np.uint8).reshape(-1,smallh,smallw,3)
  if len(arr)<n:arr=np.concatenate([arr,np.repeat(arr[-1:],n-len(arr),axis=0)])
  return arr
 a=frames(prev['path'],max(0,prev['duration']-n/fps));b=frames(current['path'],0)
 enc=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{smallw}x{smallh}','-r',str(fps),'-i','-','-c:v','libx264','-preset','veryfast','-crf','17','-threads','1',str(dest)],stdin=subprocess.PIPE)
 for i in range(n):
  u=i/(n-1);alpha=u*u*(3-2*u)
  if kind in ['fadeblack','fadewhite']:
   color=0 if kind=='fadeblack' else 255;image=a[i]*(1-u*2)+color*u*2 if u<.5 else b[i]*(u*2-1)+color*(2-u*2)
  elif kind in ['wipeleft','wiperight']:
   xx=np.arange(smallw)[None,:,None];m=xx<smallw*alpha if kind=='wipeleft' else xx>smallw*(1-alpha);image=np.where(m,b[i],a[i])
  else:
   image=a[i]*(1-alpha)+b[i]*alpha
   if kind=='zoom':
    zoom=1+.25*math.sin(math.pi*u);mat=cv2.getRotationMatrix2D((smallw/2,smallh/2),0,zoom);image=cv2.warpAffine(image,mat,(smallw,smallh),borderMode=cv2.BORDER_REFLECT_101);sigma=math.sin(math.pi*u)*5
    if sigma>.1:image=cv2.GaussianBlur(image,(0,0),sigma)
  enc.stdin.write(np.clip(image,0,255).astype(np.uint8).tobytes())
 enc.stdin.close()
 if enc.wait():raise RuntimeError('Không tạo được chuyển cảnh.')
 return n/fps
def compose(p,job=None):
 """Bake edited media only, leaving ASS editable in the browser."""
 p=validate_media(p);sig=signature(p);folder=E.project_dir(p['id'])/'renders';folder.mkdir(exist_ok=True);dest=folder/(sig+'.mp4')
 if E.valid_video(dest):return dest
 if sig==p.get('mediaBaseline') and abs(p['duration']-E.project_info(p['id'])['duration'])<.01:return E.media_path(p['id'])
 W,H=p['width'],p['height'];fps=p['fps'];duration=p['duration'];origin=E.project_dir(p['id'])/'video-baseline.json'
 reuse=origin.exists() and json.loads(origin.read_text())==video_state(p)
 if reuse:base=E.media_path(p['id']);transitions=[]
 else:
  cache=folder/'cache';cache.mkdir(exist_ok=True);a={a['id']:a for a in assets(p['id'])};vtracks=[t for t in p['mediaTracks'] if t['kind']=='video' and t.get('enabled',True)];active=[(t,c) for t in vtracks for c in t['clips'] if c.get('enabled',True)]
  # Render intervals independently: gaps are black, overlaps respect track order.
  points=sorted(set([0,duration]+[min(duration,max(0,c[k])) for _,c in active for k in ['start','end']]));intervals=[(x,y) for x,y in zip(points,points[1:]) if y-x>1/fps*.4]
  def interval(task):
   idx,start,end=task;on=[(t,c) for t,c in active if c['start']<=start+.001 and c['end']>=end-.001];key=hashlib.sha1(json.dumps([on,start,end,W,H,fps],sort_keys=True).encode()).hexdigest();out=cache/(key+'.mp4')
   if E.valid_video(out):return dict(path=out,duration=end-start,start=start,clip=on[-1][1] if on else None)
   inputs=['-f','lavfi','-i',f'color=c=black:s={W}x{H}:r={fps}:d={end-start}'];g=[];prev='0:v'
   for i,(_,c) in enumerate(on,1):
    inputs+=['-threads','1','-ss',str(c['sourceIn']+(start-c['start'])*c['speed']),'-t',str((end-start)*c['speed']+.1),'-i',a[c['assetId']]['path']];sw=max(2,round(W*c['scale']/2)*2);sh=max(2,round(H*c['scale']/2)*2)
    g.append(f'[{i}:v]setpts=(PTS-STARTPTS)/{c["speed"]},fps={fps},scale={sw}:{sh}:force_original_aspect_ratio=decrease,setsar=1,format=rgba,rotate={c["rotation"]}*PI/180:fillcolor=none,colorchannelmixer=aa={c["opacity"]}[c{i}]');g.append(f'[{prev}][c{i}]overlay=x=(W-w)/2+{c["x"]}:y=(H-h)/2+{c["y"]}:shortest=1[v{i}]');prev=f'v{i}'
   if not g:g=['[0:v]null[out]']
   else:g.append(f'[{prev}]format=yuv420p[out]')
   ff([*inputs,'-filter_complex_threads','1','-filter_complex',';'.join(g),'-map','[out]','-an','-t',end-start,'-r',fps,'-c:v','libx264','-preset','veryfast','-crf','19','-threads','2','-pix_fmt','yuv420p',out],out.with_suffix('.log'));return dict(path=out,duration=end-start,start=start,clip=on[-1][1] if on else None)
  rendered=[]
  with ThreadPoolExecutor(max_workers=2) as pool:
   for i,r in enumerate(pool.map(interval,[(i,x,y) for i,(x,y) in enumerate(intervals)])):
    rendered.append(r)
    if job:job.update(phase='Dựng lớp video',progress=.65*(i+1)/max(1,len(intervals)))
  cat=folder/(sig+'.txt');cat.write_text(''.join(f"file '{r['path']}'\n" for r in rendered));base=folder/(sig+'-picture.mp4');ff(['-f','concat','-safe','0','-i',cat,'-an','-c','copy',base],base.with_suffix('.log'))
  transitions=[]
  for i,r in enumerate(rendered[1:],1):
   c=r['clip'];kind=c.get('transition','cut') if c else 'cut'
   if c and abs(c['start']-r['start'])<.03 and kind!='cut':
    if kind=='original':
     bridge=E.ROOT/f'work/style-v5/render/bridge-{r["start"]:.2f}.mp4'
     if p['id']=='maori-v5' and bridge.exists():transitions.append((bridge,r['start'],min(probe_media(bridge)['duration'],r['duration'])))
     continue
    b=cache/(hashlib.sha1((str(rendered[i-1]['path'])+str(r['path'])+kind+str(c['transitionDuration'])).encode()).hexdigest()+'-trans.mp4');d=transition_video(rendered[i-1],r,b,kind,c['transitionDuration'],fps,W,H);transitions.append((b,r['start'],d))
 mix=audio_mix(p,folder,sig)
 inputs=['-threads','2','-i',base,'-i',mix];g=[];prev='0:v'
 for i,(path,start,d) in enumerate(transitions,2):
  inputs+=['-i',path];g.append(f'[{i}:v]scale={W}:{H},setpts=PTS-STARTPTS+{start}/TB[t{i}]');g.append(f'[{prev}][t{i}]overlay=eof_action=pass:enable=\'between(t,{start},{start+d-1/fps})\'[v{i}]');prev=f'v{i}'
 if p['id']=='maori-v5' and not reuse and (E.ROOT/'work/style-v5/render/gradient.png').is_file():
  inputs+=['-loop','1','-i',str(E.ROOT/'work/style-v5/render/gradient.png')];i=2+len(transitions);g.append(f'[{prev}][{i}:v]overlay=0:0:shortest=1[graded]');prev='graded'
 g.append(f'[{prev}]format=yuv420p[out]')
 if job:job.update(phase='Trộn âm thanh và chuyển cảnh',progress=.72)
 ff([*inputs,'-filter_complex_threads','1','-filter_complex',';'.join(g),'-map','[out]','-map','1:a','-t',duration,'-c:v','libx264','-preset','veryfast','-crf','19','-threads','4','-c:a','aac','-b:a','192k','-movflags','+faststart',dest],dest.with_suffix('.log'));return dest
def audio_mix(p,folder,sig):
 out=folder/(sig+'.wav');a={a['id']:a for a in assets(p['id'])};inputs=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo'];g=[];labels=[];vo=[];music=[];i=0
 for t in p['mediaTracks']:
  if t['kind']!='audio' or not t.get('enabled',True) or t.get('muted'):continue
  for c in t['clips']:
   if not c.get('enabled',True):continue
   i+=1;d=c['end']-c['start'];inputs+=['-threads','1','-ss',str(c['sourceIn']),'-t',str(d*c['speed']),'-i',a[c['assetId']]['path']];f=f'[{i}:a]aresample=48000,asetpts=PTS-STARTPTS';speed=c['speed']
   while speed>2:f+=',atempo=2';speed/=2
   while speed<.5:f+=',atempo=0.5';speed/=.5
   f+=f',atempo={speed}'
   if c.get('normalizeVoice'):f+=',highpass=f=75,lowpass=f=14500,afftdn=nf=-28,loudnorm=I=-16:TP=-1.5:LRA=8'
   if c.get('normalizeMusic'):f+=',loudnorm=I=-18:TP=-2:LRA=8'
   f+=f',atrim=duration={d},volume={c["volume"]*t.get("volume",1)}'
   if c['fadeIn']:f+=f',afade=t=in:st=0:d={min(d,c["fadeIn"])}'
   if c['fadeOut']:f+=f',afade=t=out:st={max(0,d-c["fadeOut"])}:d={min(d,c["fadeOut"])}'
   f+=f',adelay={round(c["start"]*1000)}:all=1[a{i}]';g.append(f);lab=f'[a{i}]'
   if c.get('normalizeVoice'):vo.append(lab)
   elif c.get('duck'):music.append(lab)
   else:labels.append(lab)
 if vo:
  g.append(''.join(vo)+f'amix=inputs={len(vo)}:normalize=0,apad,atrim=duration={p["duration"]},asplit=2[vout][vkey]');labels.append('[vout]')
 if music:
  g.append(''.join(music)+f'amix=inputs={len(music)}:normalize=0[mbed]')
  if vo:g.append('[mbed][vkey]sidechaincompress=threshold=0.075:ratio=2.5:attack=12:release=230[ducked]');labels.append('[ducked]')
  else:labels.append('[mbed]')
 elif vo:g.append('[vkey]anullsink')
 labels.insert(0,'[0:a]');g.append(''.join(labels)+f'amix=inputs={len(labels)}:normalize=0,alimiter=limit=0.94:level=0,asetpts=PTS-STARTPTS,apad,atrim=duration={p["duration"]}[out]');ff([*inputs,'-filter_complex_threads','1','-filter_complex',';'.join(g),'-map','[out]','-t',p['duration'],'-ac','2','-ar','48000',out],out.with_suffix('.log'));return out
def trash_project(pid):
 folder=E.project_dir(pid);E.project_info(pid);root=E.DATA/'trash';root.mkdir(exist_ok=True);token=pid+'-'+str(time.time_ns());folder.rename(root/token);return dict(token=token,name=pid)
def list_trash():
 root=E.DATA/'trash';rows=[]
 for p in root.glob('*/info.json'):
  d=json.loads(p.read_text());rows.append(dict(token=p.parent.name,name=d['name'],id=d['id']))
 return rows
def restore_project(token):
 if not __import__('re').fullmatch(r'[\w-]{1,100}',token):raise ValueError('Mã khôi phục không hợp lệ.')
 folder=E.DATA/'trash'/token;info=json.loads((folder/'info.json').read_text());dest=E.project_dir(info['id'])
 if dest.exists():raise ValueError('Dự án này đang tồn tại.')
 folder.rename(dest);return info
