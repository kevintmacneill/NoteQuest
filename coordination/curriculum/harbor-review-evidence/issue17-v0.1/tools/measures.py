import re,sys,glob
F=sys.argv[1]
n_ex=n_bars=0;bad=[]
for b in sorted(glob.glob(F+'/melody-harbor-lessons-*-bank-v0.1.md')):
  for line in open(b):
    m=re.match(r'^- (U\d\d-S\d\d/[\w-]+/\d): (.*)$',line.strip())
    if not m: continue
    mm=re.search(r'([34])/4: ([^;→]+)',m.group(2))
    if not mm: continue
    meter=int(mm.group(1)); body=mm.group(2).strip().rstrip('.')
    bars=[x.split() for x in body.split('|')]
    n_ex+=1;n_bars+=len(bars)
    sums=[]
    for bar in bars:
      s=0
      for tok in bar:
        d=int(tok.split(':')[1]) if ':' in tok else 1
        s+=d
      sums.append(s)
    attacks=sum(len(x) for x in bars)
    if any(s!=meter for s in sums): bad.append((m.group(1),meter,sums,body))
    # attack-count claims
    ac=re.search(r'(\d) attacks',m.group(2))
    if ac and int(ac.group(1))!=attacks: bad.append((m.group(1),'attack-claim',ac.group(1),attacks))
    if re.search(r'whole',m.group(2)) and 4 not in [int(t.split(':')[1]) for bar in bars for t in bar if ':' in t]: pass
print("measured examples",n_ex,"bars",n_bars)
for x in bad: print("BAD",x)
# integrated lesson tunes
t=open(F+'/melody-harbor-integrated-lessons-v0.2.md').read()
for name in re.findall(r'\*\*([^*]+)\*\* —',t): pass
tunes={
'Harbor Hello':'M L M R | M L L(2)','Harbor Footsteps':'2 3 4 3 | 2 3 2(2)','Sailing Up and Down':'L M R M | L L M(2)',
'Quiet Harbor':'L M R(2) | R M L(2)','Three White Keys':'C4 D4 E4(2) | E4 D4 C4(2)','Two Harbor Bells':'C4 D4 E4(2) | C4 B3 A3(2)',
'Lighthouse Walk':'C4 D4 E4 F4 | G4 F4 E4(2) | D4 E4 F4 D4 | C4(4)','Sailboat Circle(3/4)':'C4 D4 E4 | G4(3)',
'Low Boat High Boat':'C3 D3 E3(2) | C4 D4 E4(2) | G3 F3 E3 D3 | C4(4)','Bass Harbor Boats':'C3 D3 E3(2) | F3 G3 F3 E3 | D3(2) C3(2)',
'Treble Lanterns':'C4 D4 E4 F4 | G4(2) E4(2) | D4 E4 D4 C4 | C4(4)','Harbor Duet for One':'C4 D4 E4(2) | C4 B3 A3(2) | E4 D4 C4(2) | A3 B3 C4(2)'}
for k,v in tunes.items():
  meter=3 if '3/4' in k else 4
  sums=[sum(int(re.search(r'\((\d)\)',t).group(1)) if '(' in t else 1 for t in bar.split()) for bar in v.split('|')]
  print(f"{k:22s} {sums} attacks={len(v.replace('|',' ').split())} {'OK' if all(s==meter for s in sums) else 'BAD'}")
