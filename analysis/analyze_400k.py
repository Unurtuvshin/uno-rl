import sys,glob,json,math,collections,statistics as st
D=collections.defaultdict(dict); bad=0; m=[0,0]; secs=[]
for f in glob.glob(sys.argv[1]+"/*.json"):
    try: r=json.load(open(f))
    except Exception: bad+=1; continue
    D[r["ruleset"],r["algo"],r["state"]][r["seed"]]=r; secs.append(r["secs"])
    if "matches_200k" in r: m[0]+=r["matches_200k"]; m[1]+=1
print("bad",bad,"matches",m,"mean secs",st.mean(secs) if secs else None)
W=lambda r,i:100*r["checks"][i]["eval"]["rule"]["win"]
def pd(a,b):
    d=[y-x for x,y in zip(a,b)]; s=st.stdev(d)/math.sqrt(len(d)) if len(d)>1 else 0
    return "%+.1f (t=%.1f)"%(st.mean(d),st.mean(d)/s if s else 0)
for rs in sorted({k[0] for k in D}):
    for al in ["monte_carlo","bucket_brigade","sarsa","profit_sharing"]:
        print("##",rs,al)
        for s in ("old","opp"):
            R=list(D[rs,al,s].values())
            if not R: continue
            N=len(R); ck=" ".join("%.1f"%st.mean(W(r,i) for r in R) for i in range(8))
            c=lambda a,b:st.mean(100*x["win"] for r in R for x in r["curve"][a:b])
            fr=lambda i,k:sum(r["checks"][i]["free"][k] for r in R)
            L=lambda i,k:100*fr(i,"d_"+k)/max(1,fr(i,"n_"+k))
            g=[r["checks"][7]["free"]["gap_mean"] for r in R if r["checks"][7]["free"]["gap_mean"] is not None]
            nd=[100*r["checks"][7]["win_nodraw"] for r in R]; w4=[W(r,7) for r in R]
            print(f" {s} n={N} test50..400k: {ck} sd400 {st.stdev(w4) if N>1 else 0:.1f} | 400-200 {pd([W(r,3) for r in R],w4)} | train curve 190-200k {c(38,40):.1f} 200-250 {c(40,50):.1f} 300-350 {c(60,70):.1f} 350-400 {c(70,80):.1f}")
            print(f"    draw% num {L(3,'num'):.1f}->{L(7,'num'):.1f} special-only {L(3,'special'):.1f}->{L(7,'special'):.1f} (n {fr(7,'n_num')}/{fr(7,'n_special')}) gap {st.mean(g) if g else 0:.3f} | ban draws {pd(w4,nd)} -> {st.mean(nd):.1f} | states {st.mean(r['checks'][7]['n_states'] for r in R):.0f}/{R[0]['n_states_max']}")
        a,b=D[rs,al,"old"],D[rs,al,"opp"]; c=sorted(set(a)&set(b))
        if c: print("  OPP-OLD paired n=%d 200k %s 400k %s"%(len(c),pd([W(a[i],3) for i in c],[W(b[i],3) for i in c]),pd([W(a[i],7) for i in c],[W(b[i],7) for i in c])))
