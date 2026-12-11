"""Local-only editor service. Run with the workspace's code-video-env Python."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse,parse_qs,unquote
import json,os,threading,subprocess,time,mimetypes,re,uuid,sys,argparse,webbrowser
import engine as E
import media_engine as M
APP=E.APP;JOBS={};LOCK=threading.Lock();PORT=8765
def run_export(job,p,start,duration):
 try:
  info=E.project_info(p['id']);job.update(phase='Chuẩn bị media',progress=0);media=M.compose(p,job);folder=APP/'exports';folder.mkdir(exist_ok=True);stem=p['id']+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+job['id'][:4]
  ass=folder/(stem+'.ass');ass.write_text(E.compile_ass(p));out=folder/(stem+'.mp4');progress=folder/(stem+'.progress');log=folder/(stem+'.log')
  # Offset subtitle time in the filter before trimming for a range preview.
  vf=f"setpts=PTS+{start}/TB,ass=filename='{ass}':fontsdir='{E.FONTS}',setpts=PTS-STARTPTS"
  args=['ffmpeg','-y','-hide_banner','-loglevel','warning','-threads','2','-ss',str(start),'-i',str(media),'-t',str(duration),'-vf',vf,'-af',f'apad=whole_dur={duration}','-c:v','libx264','-preset','veryfast','-crf','18','-threads','4','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart','-progress',str(progress),str(out)]

  if not M.probe_media(media)['hasAudio']:
   k=args.index('-af');del args[k:k+2]
  job.update(status='rendering',phase='Dựng chữ và xuất MP4',progress=.8)
  with log.open('w') as f:
   proc=subprocess.Popen(args,stdout=f,stderr=f)
   while proc.poll() is None:
    if progress.exists():
     m=re.findall(r'out_time_us=(\d+)',progress.read_text())
     if m:job['progress']=.8+min(.19,.19*int(m[-1])/1e6/duration)
    time.sleep(.4)
  if proc.returncode:raise RuntimeError(log.read_text()[-1800:])
  (folder/(stem+'.project.json')).write_text(json.dumps(p,ensure_ascii=False,indent=2));job.update(status='done',progress=1,url='/exports/'+out.name,filename=out.name)
 except Exception as exc:job.update(status='error',error=str(exc))
 finally:LOCK.release()

def run_preview(job,p):
 try:
  media=M.compose(p,job);sig=M.signature(p);url=f'/projects/{p["id"]}/render/{media.name}' if media.parent.name=='renders' else E.project_info(p['id'])['mediaUrl']
  latest=E.project(p['id'])
  if M.signature(latest)==sig:
   latest.update(previewSignature=sig,previewUrl=url);E.save_project(latest)
  job.update(status='done',progress=1,url=url,mediaSignature=sig)
 except Exception as exc:job.update(status='error',error=str(exc))
 finally:LOCK.release()

class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):
  self.send_header('Cross-Origin-Opener-Policy','same-origin');self.send_header('Cross-Origin-Embedder-Policy','require-corp');self.send_header('Cross-Origin-Resource-Policy','same-origin');self.send_header('X-Content-Type-Options','nosniff');super().end_headers()
 def response(self,data,status=200,content='application/json; charset=utf-8'):
  raw=json.dumps(data,ensure_ascii=False).encode() if content.startswith('application/json') else data.encode() if isinstance(data,str) else data
  self.send_response(status);self.send_header('Content-Type',content);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def body(self):
  n=int(self.headers.get('Content-Length','0'))
  if n>2_000_000:raise ValueError('Dự án quá lớn.')
  return json.loads(self.rfile.read(n))
 def file(self,path,download=False):
  if not path.is_file():return self.response({'error':'Không tìm thấy tệp.'},404)
  size=path.stat().st_size;start=0;end=size-1;partial=False
  if self.headers.get('Range'):
   m=re.fullmatch(r'bytes=(\d*)-(\d*)',self.headers['Range'])
   if not m:return self.response({'error':'Range không hợp lệ'},416)
   a,b=m.groups()
   if a:start=int(a);end=min(int(b),end) if b else end
   elif b:start=max(0,size-int(b))
   if start>end or start>=size:
    self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.end_headers();return
   partial=True
  mime=mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
  self.send_response(206 if partial else 200);self.send_header('Content-Type',mime);self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(end-start+1));self.send_header('Cache-Control','no-cache' if path.suffix in ['.html','.json'] else 'private, max-age=3600')
  if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
  if download:self.send_header('Content-Disposition',f'attachment; filename="{path.name}"')
  self.end_headers()
  if self.command=='HEAD':return
  try:
   with path.open('rb') as f:
    f.seek(start);left=end-start+1
    while left:
     chunk=f.read(min(left,256*1024))
     if not chunk:break
     self.wfile.write(chunk);left-=len(chunk)
  except (BrokenPipeError,ConnectionResetError):pass
 def do_HEAD(self):self.do_GET()
 def do_GET(self):
  u=urlparse(self.path);path=unquote(u.path);query=parse_qs(u.query)
  try:
   if path=='/api/trash':return self.response(M.list_trash())
   if path=='/api/projects':return self.response(E.list_projects())
   if path=='/api/project':
    rows=E.list_projects();pid=query.get('id',[rows[0]['id'] if rows else ''])[0]
    if not rows:return self.response({'emptyLibrary':True})
    p=M.init_timeline(pid);p['mediaDirty']=M.signature(p)!=p.get('previewSignature');return self.response(p)
   if path=='/api/original':return self.response(E.original_project(query.get('id',['maori-v5'])[0]))
   if path=='/api/fonts':return self.response(E.fonts())
   if path=='/api/library':
    q=query.get('q',[''])[0].casefold();rows=[dict(id=f['id'],name=f['name']) for f in E.catalog() if q in f['name'].casefold()];return self.response(dict(total=len(rows),fonts=rows[:120]))
   if path=='/api/status':return self.response({'ready':bool(E.fonts()) and (APP/'dist/index.html').is_file(),'name':'Choi Edittor'})
   if path.startswith('/api/jobs/'):return self.response(JOBS.get(path.rsplit('/',1)[-1],{'status':'missing'}))
   if path.startswith('/projects/') and '/asset/' in path:
    pid=path.split('/')[2];aid=path.rsplit('/',1)[-1];asset=next((a for a in M.assets(pid) if a['id']==aid),None)
    return self.file(Path(asset['path'])) if asset else self.response({'error':'Thiếu tài nguyên.'},404)
   if path.startswith('/projects/') and '/render/' in path:
    pid=path.split('/')[2];name=path.rsplit('/',1)[-1]
    if not re.fullmatch(r'[a-f0-9]{24}\.mp4',name):return self.response({'error':'Sai đường dẫn.'},403)
    return self.file(E.project_dir(pid)/'renders'/name)
   if path.startswith('/projects/') and path.endswith('/media'):return self.file(E.media_path(path.split('/')[2]))
   if path.startswith('/api/assets'):return self.response(M.assets(query.get('id',['maori-v5'])[0]))
   if path.startswith('/fonts/'):
    f=next((r for r in E.fonts() if r['id']==path.split('/')[-1]),None)
    return self.file(E.FONTS/f['file']) if f else self.response({'error':'Font không tồn tại'},404)
   if path.startswith('/media/') or path.startswith('/exports/'):
    root=APP/path.split('/')[1];file=(root/Path(path).name).resolve()
    if file.parent!=root.resolve():return self.response({'error':'Sai đường dẫn'},403)
    return self.file(file,download=path.startswith('/exports/') and query.get('download')==['1'])
   file=APP/'dist'/path.lstrip('/') if path!='/' else APP/'dist/index.html'
   file=file.resolve()
   if not file.is_relative_to((APP/'dist').resolve()):return self.response({'error':'Sai đường dẫn'},403)
   return self.file(file)
  except Exception as exc:return self.response({'error':str(exc)},500)
 def do_POST(self):
  origin=self.headers.get('Origin')
  if origin and origin not in [f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}']:return self.response({'error':'Origin không hợp lệ'},403)
  path=urlparse(self.path).path
  try:
   if path=='/api/assets/upload':
    pid=parse_qs(urlparse(self.path).query).get('id',[''])[0];E.project_info(pid);n=int(self.headers.get('Content-Length','0'));name=Path(unquote(self.headers.get('X-Filename','media.mp4'))).name
    if not 0<n<=8_000_000_000 or Path(name).suffix.lower() not in ['.mp4','.mov','.m4v','.webm','.mp3','.wav','.m4a','.aac','.ogg','.flac']:raise ValueError('Chọn tệp video hoặc âm thanh tối đa 8 GB.')
    folder=E.project_dir(pid)/'assets';folder.mkdir(exist_ok=True);temp=folder/(uuid.uuid4().hex+Path(name).suffix.lower())
    with temp.open('wb') as f:
     left=n
     while left:
      c=self.rfile.read(min(left,1024*1024))
      if not c:raise ValueError('Tải chưa hoàn tất.')
      f.write(c);left-=len(c)
    return self.response(M.register(pid,temp,name=name),201)
   if path=='/api/projects/video':
    n=int(self.headers.get('Content-Length','0'));name=Path(unquote(self.headers.get('X-Filename','video.mp4'))).name
    if not 0<n<=8_000_000_000 or Path(name).suffix.lower() not in ['.mp4','.mov','.m4v','.webm']:raise ValueError('Chọn video MP4/MOV/WebM tối đa 8 GB.')
    temp=E.DATA/('video-upload-'+uuid.uuid4().hex+Path(name).suffix.lower())
    try:
     with temp.open('wb') as f:
      left=n
      while left:
       chunk=self.rfile.read(min(left,1024*1024))
       if not chunk:raise ValueError('Tải video chưa hoàn tất.')
       f.write(chunk);left-=len(chunk)
     return self.response(E.create_project(temp,name=Path(name).stem,copy=False),201)
    finally:temp.unlink(missing_ok=True)
   if path=='/api/font/upload':
    name=Path(unquote(self.headers.get('X-Filename','font.ttf'))).name;suffix=Path(name).suffix.lower();n=int(self.headers.get('Content-Length','0'))
    if suffix not in ['.ttf','.otf'] or not 0<n<=20_000_000:raise ValueError('Chọn tệp font TTF/OTF, tối đa 20 MB.')
    temp=E.DATA/('upload-'+uuid.uuid4().hex+suffix);temp.write_bytes(self.rfile.read(n))
    try:m=E.add_font(temp,label=Path(name).stem)
    finally:temp.unlink(missing_ok=True)
    return self.response(m)
   data=self.body()
   if path=='/api/projects/trash':
    if LOCK.locked():return self.response({'error':'Chờ tác vụ xuất/preview hoàn tất trước khi xóa dự án.'},409)
    return self.response(M.trash_project(data['id']))
   if path=='/api/projects/restore':return self.response(M.restore_project(data['token']))
   if path=='/api/preview':
    p=E.validate(data['project'])
    if not LOCK.acquire(blocking=False):return self.response({'error':'Đang dựng video khác. Hãy đợi hoàn tất.'},409)
    E.save_project(p);job=dict(id=uuid.uuid4().hex,status='rendering',phase='Dựng xem trước',progress=0);JOBS[job['id']]=job;threading.Thread(target=run_preview,args=(job,p),daemon=True).start();return self.response(job,202)
   if path=='/api/project':return self.response(E.save_project(data))
   if path=='/api/projects/import-text':return self.response(E.import_text(data['id'],data['project']))
   if path=='/api/ass':return self.response(E.compile_ass(data),content='text/plain; charset=utf-8')
   if path=='/api/font/load':
    fid=data.get('id');existing=next((f for f in E.fonts() if f['id']==fid),None)
    if existing:return self.response(existing)
    f=next((f for f in E.catalog() if f['id']==fid),None)
    if not f:raise ValueError('Không tìm thấy font trong thư viện.')
    return self.response(E.add_font(f['path'],fid,label=f['name']))
   if path=='/api/export':
    p=E.validate(data['project']);start=float(data.get('start',0));duration=float(data.get('duration',p['duration']))
    if not 0<=start<p['duration'] or not .1<=duration<=p['duration']-start+.01:raise ValueError('Khoảng xuất không hợp lệ.')
    if not LOCK.acquire(blocking=False):return self.response({'error':'Đang xuất một video khác. Hãy đợi hoàn tất.'},409)
    E.save_project(p);job=dict(id=uuid.uuid4().hex,status='queued',progress=0,started=time.time());JOBS[job['id']]=job;threading.Thread(target=run_export,args=(job,p,start,duration),daemon=True).start();return self.response(job,202)
   return self.response({'error':'Không có API này.'},404)
  except (ValueError,KeyError,TypeError) as exc:return self.response({'error':str(exc)},400)
  except Exception as exc:return self.response({'error':str(exc)},500)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);parser.add_argument('--open',action='store_true');a=parser.parse_args();PORT=a.port
 E.migrate_library();[M.init_timeline(p['id']) for p in E.list_projects()];server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
 print(f'Choi Edittor: http://127.0.0.1:{PORT}',flush=True)
 if a.open:webbrowser.open(f'http://127.0.0.1:{PORT}')
 try:server.serve_forever()
 except KeyboardInterrupt:server.server_close()
