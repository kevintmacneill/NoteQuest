import re,sys,glob,os,collections
F=sys.argv[1]; spec=open(sys.argv[2]).read()
canon=re.findall(r'^- \*\*(U\d\d-S\d\d) ',spec,re.M)
print("canonical skill IDs:",len(canon),"unique",len(set(canon)))
integ=open(F+'/melody-harbor-integrated-lessons-v0.2.md').read()
cross=re.findall(r'^\d+\. .*? — (.*)$',integ,re.M)[:16]
ids=[i for line in cross for i in re.findall(r'U\d\d-S\d\d',line)]
c=collections.Counter(ids);print("integrated crosswalk mappings:",len(ids),"unique",len(c),"dups",[k for k,v in c.items() if v>1],"missing",sorted(set(canon)-set(c)),"extra",sorted(set(c)-set(canon)))
banks=sorted(glob.glob(F+'/melody-harbor-lessons-*-bank-v0.1.md'))
tot_g=tot_e=0;allids=[];allex=[]
for b in banks:
  t=open(b).read();name=os.path.basename(b)
  if '01-02' in name:
    groups=re.findall(r'^### (U\d\d-S\d\d) — (.+)$',t,re.M)
    ex=re.findall(r'^- (U\d\d-S\d\d)/([\w-]+)/(\d): (.*)$',t,re.M)
    sk=sorted(set(g[0] for g in groups))
  else:
    sk=re.findall(r'^### (U\d\d-S\d\d) — ',t,re.M)
    groups=re.findall(r'^#### (\d+)\. ',t,re.M)
    ex=re.findall(r'^- (U\d\d-S\d\d)/(g\d\d)/(\d): (.*)$',t,re.M)
  gk=collections.Counter((e[0],e[1]) for e in ex)
  bad=[k for k,v in gk.items() if v!=4]
  # distinct strings per group
  bygroup=collections.defaultdict(list)
  for e in ex: bygroup[(e[0],e[1])].append(e[3])
  nondistinct=[k for k,v in bygroup.items() if len(set(v))!=4]
  print(f"{name}: skills={len(set(sk))} groups={len(gk)} examples={len(ex)} groups!=4={bad} nondistinct={nondistinct}")
  tot_g+=len(gk);tot_e+=len(ex);allids+=list(set(sk));allex+=ex
c=collections.Counter(allids);print("TOTAL groups",tot_g,"examples",tot_e,"skills",len(c),"dup",[k for k,v in c.items() if v>1],"missing",sorted(set(canon)-set(c)))
# normalized-content duplicates across bank (strip boilerplate)
def norm(s):
  s=re.sub(r'→.*','',s); s=re.sub(r'(Show or model|Listen to|Show|perform|echo|read/play|in the specified representation|; play it|\(author model only\); reproduce it after model ends)','',s)
  s=re.sub(r'[;,.]',' ',s); return ' '.join(s.split())
mel=collections.defaultdict(list)
for e in allex:
  m=re.search(r'(\d/4): ([A-G0-9:| ]+?)(;| →)',e[3])
  if m: mel[(m.group(1),' '.join(m.group(2).split()))].append(f"{e[0]}/{e[1]}/{e[2]}")
d=[(k,v) for k,v in mel.items() if len(v)>1]
print("measured melodies reused across specs:",len(d))
for k,v in d: print("  ",k,v)
print("per-skill group counts:")
pc=collections.Counter(e[0] for e in allex)
print({k:v//4 for k,v in sorted(pc.items())})
