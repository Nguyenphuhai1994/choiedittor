"""Isolated smoke test: empty library, import, layered export, trash/restore.
Run: .venv/bin/python tests/smoke.py
"""
from pathlib import Path
import copy,json,os,shutil,socket,subprocess,sys,tempfile,time,urllib.request

APP=Path(__file__).resolve().parents[1]

def main():
 with tempfile.TemporaryDirectory(prefix='choi-smoke-') as temp:
  root=Path(temp)
  for name in ['engine.py','media_engine.py','server.py']:shutil.copy2(APP/name,root/name)
  shutil.copytree(APP/'templates',root/'templates');(root/'dist').mkdir();(root/'dist/index.html').write_text('Smoke test')
  source=root/'fixture.mp4'
  subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x284:rate=24:duration=3','-f','lavfi','-i','sine=frequency=440:duration=3','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(source)],check=True)
  with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
  env=os.environ.copy()
  for name in ['CHOI_WORKSPACE','CHOI_LEGACY_SOURCE','CHOI_RESOURCE_LIBRARY','CHOI_FONT_LIBRARY']:env.pop(name,None)
  proc=subprocess.Popen([sys.executable,str(root/'server.py'),'--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
  def api(path,data=None,binary=None,headers=None):
   body=binary if binary is not None else json.dumps(data).encode() if data is not None else None
   req=urllib.request.Request(f'http://127.0.0.1:{port}'+path,data=body,headers=headers or {'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=15) as res:return json.load(res)
  try:
   for _ in range(60):
    if proc.poll() is not None:raise RuntimeError(proc.stdout.read().decode())
    try:
     if api('/api/status')['ready']:break
    except OSError:time.sleep(.1)
   else:raise AssertionError('Server not ready')
   assert api('/api/projects')==[]
   assert api('/api/project')['emptyLibrary']
   assert len(api('/api/fonts'))==3
   project=api('/api/projects/video',binary=source.read_bytes(),headers={'X-Filename':'fixture.mp4'})
   pid=project['id'];project=api('/api/project?id='+pid)
   assert len(project['mediaTracks'])==4
   project=api('/api/projects/import-text',dict(id=pid,project={'layers':[{'text':'Choi kiểm tra','start':0,'end':3,'size':28,'x':80,'y':180}]}))
   layer=project['layers'][0];layer['keyframes']=[dict(time=0,x=60,y=160,size=24,rotation=0,opacity=1,ease='linear'),dict(time=2.9,x=100,y=200,size=32,rotation=5,opacity=.7,ease='ease')]
   first=project['mediaTracks'][0]['clips'][0];second=copy.deepcopy(first);first['end']=1.5;second.update(id='second',start=1.5,sourceIn=1.5,transition='dissolve',transitionDuration=.25);project['mediaTracks'][0]['clips'].append(second)
   project['mediaTracks'][1]['clips'][0]['volume']=.3
   job=api('/api/export',dict(project=project,start=0,duration=3))
   for _ in range(240):
    job=api('/api/jobs/'+job['id'])
    if job['status'] in ['done','error']:break
    time.sleep(.25)
   assert job['status']=='done',job
   media=root/job['url'].lstrip('/')
   probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(media)]))
   assert abs(float(probe['format']['duration'])-3)<.15
   assert {s['codec_type'] for s in probe['streams']}=={'video','audio'}
   deleted=api('/api/projects/trash',{'id':pid});assert api('/api/projects')==[]
   api('/api/projects/restore',{'token':deleted['token']});assert api('/api/project?id='+pid)['layers'][0]['keyframes']==layer['keyframes']
   print('PASS: fresh install, default fonts, import, keyframes, transition/audio export, trash/restore')
  finally:
   proc.terminate()
   try:proc.wait(timeout=5)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()

if __name__=='__main__':main()
