"""Build the Table VI snapshot from both validated sheets, retaining original source IDs."""
import collections, concurrent.futures, hashlib, json, random, shutil, subprocess, zipfile
from pathlib import Path
import openpyxl
D=Path(__file__).resolve().parent
R=D.parent
book=R/'result_0.95/Archive_095/Table_VI_hien_co.xlsx'
w=openpyxl.load_workbook(book,read_only=True,data_only=True)
groups=collections.defaultdict(list)
for sheet in ('Hiện có','Ứng viên replay'):
    for i,r in enumerate(w[sheet].iter_rows(min_row=2,values_only=True),2):
        k,label,h,d=r[:4]
        if h==d:continue
        n=int(k.split('.')[0]);m={200:5,500:10}[n]
        assert h+d==2*m and abs(h-m)==1
        group='more-drone' if d>h else 'more-truck'
        obj,seed,source=(r[7],r[6],r[11]) if sheet=='Hiện có' else (r[4],r[11],r[7])
        t=dict(instance=k,group=group,profile='normal',n=n,trucks=h,drones=d,objective=obj,
               source_sheet=sheet,source_row=i,source_seed=seed,source=source,
               truck=json.loads(r[-2]),drone=json.loads(r[-1]))
        assert len(t['truck'])==h and len(t['drone'])==d
        groups[k].append(t)
assert len(groups)==32 and sum(map(len,groups.values()))==339
def verify(k):
    archive=R/'extra8/inputs'/(k+'.zip')
    base=R/'data_0.95/instance_time_dependent/big_instance/normal'/k
    with zipfile.ZipFile(archive) as z:
        for ext in ['.txt','.theta_ijl.txt','.vmax_ij.txt']:
            assert z.read(k+ext)==Path(str(base)+ext).read_bytes()
    dst=D/'inputs'/archive.name
    shutil.copyfile(archive,dst)
    sha=hashlib.sha256(dst.read_bytes()).hexdigest()
    lines=[]
    for i,t in enumerate(groups[k]):
        a=[i]
        for fleet in (t['truck'],t['drone']):
            a.append(len(fleet))
            for route in fleet:a.extend([len(route),*route])
        lines.append(' '.join(map(str,a)))
    res=subprocess.check_output([str(R/'result_0.95/Table_IV/verify_iv'),str(base),'2.27'],input='\n'.join(lines)+'\n',text=True)
    seen=set()
    for line in res.splitlines():
        if not line.startswith('CHECK '):continue
        _,idx,h,d,valid,feas,blocked,obj,late,en,cap=line.split()
        t=groups[k][int(idx)]
        assert valid==feas=='1' and blocked=='0' and max(map(float,[late,en,cap]))<1e-8
        assert abs(float(obj)-t['objective'])<1e-5
        t.update(objective=float(obj),sha256=sha)
        seen.add(int(idx))
    assert len(seen)==len(lines)
if __name__=='__main__':
    (D/'inputs').mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(verify,groups))
    cases={}
    old=json.loads((D/'cases.json').read_text()) if (D/'cases.json').exists() else {}
    seeds=iter(random.SystemRandom().sample(range(10000,2000000000),320))
    for k in sorted(groups):
        for group in ['more-drone','more-truck']:
            key=group+'-'+k
            t=min((x for x in groups[k] if x['group']==group),key=lambda x:x['objective'])
            t['seeds']=old[key]['seeds'] if key in old else [next(seeds) for _ in range(5)]
            cases[key]=t
    assert len(cases)==64 and len({s for t in cases.values() for s in t['seeds']})==320
    (D/'cases.json').write_text(json.dumps(cases,separators=(',',':')))
    print(collections.Counter((t['trucks'],t['drones'],t['source_sheet']) for t in cases.values()))
