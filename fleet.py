"""MacFleet 0.1. Read-only loopback monitor for trusted macOS SSH aliases."""
import concurrent.futures
import http.server
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

INDEX = Path(__file__).with_name('index.html')
SAMPLE = r'''
import json, os, re, subprocess
def read(*args):
    return subprocess.run(args,capture_output=True,text=True,timeout=5).stdout
top=read('/usr/bin/top','-l','2','-s','1','-n','0')
idle=re.findall(r'([0-9.]+)% idle',top)
mem=re.findall(r'PhysMem: ([0-9.]+)([MG]) used',top)
gpu=re.findall(r'"Device Utilization %"=([0-9]+)',read('/usr/sbin/ioreg','-r','-c','AGXAccelerator','-d','1'))
procs=[os.path.basename(x.strip()).lower() for x in read('/bin/ps','-axo','comm=').splitlines()]
ports=dict(re.findall(r'^(en[0-9]+):[^\n]*\n(?:(?:\t| ).*\n)*?\s*status: (active|inactive)',read('/sbin/ifconfig','-a'),re.M))
ram=int(read('/usr/sbin/sysctl','-n','hw.memsize'))/2**30
print(json.dumps(dict(cpu=round(100-float(idle[-1])) if idle else None,
 gpu=int(gpu[-1]) if gpu else None,
 ram=round(100*float(mem[-1][0])/(1024 if mem[-1][1]=='M' else 1)/ram) if mem else None,
 tasks=[procs.count(k) for k in ('codex','claude','blender','ffmpeg')] if procs else [None]*4,
 ports=ports)))
'''
def valid(row):
    if not isinstance(row,dict) or not {'cpu','ram','gpu','ports','tasks'} <= row.keys():
        return False
    for name in ('cpu','gpu','ram'):
        n=row[name]
        if n is not None and (type(n) is not int or not 0<=n<=100):
            return False
    tasks=row['tasks']
    if not isinstance(tasks,list) or len(tasks)!=4 or not all(
            n is None or (type(n) is int and 0<=n<=1000000) for n in tasks):
        return False
    ports=row['ports']
    return isinstance(ports,dict) and len(ports)<=256 and all(
        isinstance(k,str) and re.fullmatch('en[0-9]+',k) and v in ('active','inactive')
        for k,v in ports.items())

def sample(alias):
    cmd=['/usr/bin/python3','-']
    if alias!='local':
        custom=os.environ.get('MACFLEET_SSH_CONFIG')
        cmd=['/usr/bin/ssh']+(['-F',custom] if custom else [])+['-T','-oBatchMode=yes','-oStrictHostKeyChecking=yes',
             '-oUpdateHostKeys=no','-oForwardAgent=no','-oClearAllForwardings=yes',
             '-oConnectTimeout=4',alias]+cmd
    try:
        out=subprocess.run(cmd,input=SAMPLE,text=True,capture_output=True,check=True,timeout=13)
        row=json.loads(out.stdout)
        if not valid(row):
            return None
        row['ts']=int(time.time())
        return row
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError,subprocess.SubprocessError):
        return None

def build(rows,last,links):
    nodes=[]
    for i,r in enumerate(rows):
        if r:last[i]=r['ts']
        nodes.append(dict(last=last[i],online=bool(r),**{k:r[k] for k in ('cpu','gpu','ram','tasks')} if r else {}))
    edges=[]
    for i,a,j,b in links:
        states=[(rows[m-1] or {}).get('ports',{}).get(port) for m,port in [(i,a),(j,b)]]
        edges.append([i,j,'unknown' if None in states else 'up' if states==['active']*2 else 'down'])
    return dict(nodes=nodes,edges=edges,at=int(time.time()))

def config(path):
    data=json.loads(Path(path).read_text())
    hosts=data['hosts']
    if (not isinstance(hosts,list) or not 1<=len(hosts)<=4 or
        not all(isinstance(h,str) and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,252}',h) for h in hosts)
        or len(set(hosts))!=len(hosts)):
        raise ValueError('Supply one to four distinct trusted SSH aliases')
    links=data.get('links',[])
    used=set()
    for i,a,j,b in links:
        if type(i) is not int or type(j) is not int or not 1<=i<j<=len(hosts) or (i,j) in used or not all(isinstance(x,str) and re.fullmatch('en[0-9]+',x) for x in (a,b)):
            raise ValueError('Invalid link')
        used.add((i,j))
    return hosts,links

class View(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':
            return self.send_error(403)
        if self.path=='/':
            data=INDEX.read_bytes()
            kind='text/html; charset=utf-8'
        elif self.path=='/status':
            data=self.server.status
            kind='application/json'
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

def serve(hosts,links,port=8765):
    with http.server.ThreadingHTTPServer(('127.0.0.1',port),View) as server:
        server.status=b'{}'
        def collect():
            last=[None]*len(hosts)
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                while True:
                    rows=list(pool.map(sample,hosts))
                    server.status=json.dumps(build(rows,last,links)).encode()
                    time.sleep(5)
        threading.Thread(target=collect,daemon=True).start()
        print(f'http://127.0.0.1:{port}/',flush=True)
        server.serve_forever()

if __name__=='__main__':
    serve(*(config(sys.argv[1]) if len(sys.argv)>1 else (['local'],[])))
