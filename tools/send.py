# upr.py <file> <payload.b64>: resumable upload in 16 MB pieces, resumes after a dropped connection
import sys,os,json,base64,re,time,urllib.request,urllib.error
f,p=sys.argv[1:3]; N=os.path.getsize(f); url=json.loads(base64.b64decode(open(p).read()))['startUrl']
class NR(urllib.request.HTTPRedirectHandler):
    def redirect_request(s,*a): return None
op=urllib.request.build_opener(NR)
def send(m,u,d,h,t=180):
    try: r=op.open(urllib.request.Request(u,data=d,headers=h,method=m),timeout=t)
    except urllib.error.HTTPError as e: r=e
    return r.status if hasattr(r,'status') else r.code, r.headers
c,h=send('POST',url,None,{'Content-Length':'0','x-goog-resumable':'start','x-upload-content-type':'video/mp4','x-upload-content-length':str(N)})
S=h.get('Location')
if not S: sys.exit(f'no session: HTTP {c}')
def off(c,h):
    if c in(200,201): return N
    if c==308:
        m=re.search(r'0-(\d+)',h.get('Range') or ''); return int(m[1])+1 if m else 0
    raise OSError(f'HTTP {c}')
o=0; bad=0; t0=time.time(); fh=open(f,'rb')
while o<N:
    try:
        fh.seek(o); b=fh.read(16<<20)
        o=off(*send('PUT',S,b,{'Content-Range':f'bytes {o}-{o+len(b)-1}/{N}'})); bad=0
        print(f'{o*100//N}% {time.time()-t0:.0f}s',flush=True)
    except Exception as e:
        bad+=1; print('retry',bad,type(e).__name__,str(e)[:80],flush=True)
        if bad>15: sys.exit(1)
        time.sleep(4)
        try: o=off(*send('PUT',S,b'',{'Content-Range':f'bytes */{N}'},40))
        except Exception: pass
print('DONE')
