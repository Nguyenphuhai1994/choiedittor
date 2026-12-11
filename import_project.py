"""Import any future code edit as a separate Choi Edittor project.
Example: python import_project.py --video clean.mp4 --layers layers.json --name "Video mới"
layers.json: {"layers":[{"text":"Xin chào","start":0,"end":3,"x":540,"y":960,"size":180,"fontId":"headline","color":"#FFFFFF"}]}
"""
import argparse,json
from pathlib import Path
import engine as E
def main():
 p=argparse.ArgumentParser(description='Nạp video và lớp chữ vào Choi Edittor');p.add_argument('--video',required=True);p.add_argument('--layers');p.add_argument('--name');a=p.parse_args();E.migrate_library();project=E.create_project(a.video,a.name)
 if a.layers:
  data=json.loads(Path(a.layers).read_text());project=E.import_text(project['id'],data if isinstance(data,dict) else {'layers':data})
 print(json.dumps({'id':project['id'],'name':project['name'],'layers':len(project['layers']),'url':'http://127.0.0.1:8765/?project='+project['id']},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
