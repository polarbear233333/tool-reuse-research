from native_scan import *
error=re.compile(r'ModuleNotFoundError:|ImproperlyConfigured:|Apps aren.t loaded yet|ImportError:|command not found|No matching distribution|Could not find a version')
def detect(ms):
    previous={}
    for t,i,c,out in rounds(ms):
        z=error.search(out)
        if z and '<returncode>0<' not in out:
            previous[t]=i,z.group()
            if t-1 in previous:
                return t,i,previous[t-1],z.group()
if __name__=='__main__':
    for g,ps in groups.items():
        for p in ps:
            ms=read(p/'trajectory.json')['messages']
            h=detect(ms)
            if h:
                assert detect(ms[:h[1]+1])==h and not detect(ms[:h[1]])
                print(g,p.name,h)

