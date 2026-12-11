"""Start one local editor service, then open it in the user's default browser."""
from pathlib import Path
import urllib.request,json,subprocess,sys,time,webbrowser
APP=Path(__file__).resolve().parent;URL='http://127.0.0.1:8765'
def ready():
 try:
  with urllib.request.urlopen(URL+'/api/status',timeout=1) as r:return json.load(r).get('name')=='Choi Edittor'
 except Exception:return False
if not ready():
 (APP/'data').mkdir(exist_ok=True)
 log=(APP/'data/server.log').open('a')
 subprocess.Popen([sys.executable,'-u',str(APP/'server.py')],cwd=APP,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
 for _ in range(60):
  if ready():break
  time.sleep(.25)
if ready():webbrowser.open(URL)
else:print('Chưa mở được Choi Edittor. Xem data/server.log hoặc mở '+URL)
