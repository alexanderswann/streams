"""hidden rivers by what the creeks are: clay plain, limestone, spring creeks, small ones; before (old) and after (m3); late-summer low and July-October. Also how often the real flow is over 3 times the estimate (a wet creek shown near dry)"""
import os,sys; sys.path.insert(0,"code"); sys.argv=["x"]; from h1 import *
K=np.load("out/m3.npz")["K"]; old=load(["old"])["old"]; f=lambda c:X[:,nm.index(c)]; mi=z["km2"]/2.59; ln=list(z["lnames"]); carb=np.fmax(f("carbresid"),100*np.nan_to_num(L[:,ln.index("carb_ws")])) if "carb_ws" in ln else f("carbresid"); mp=z["map"]; b=op&np.isfinite(low)&np.isfinite(K).all(1)&np.isfinite(old).all(1)
print("L carb_ws range",np.nanpercentile(L[:,ln.index("carb_ws")],[50,90,99]))
ex=lambda s,P:(P[:,12:20].min(1)-low)[s]
def line(t,s):
    if s.sum()<3: print(f"{t:44s} {s.sum()} places"); return
    o,k=ex(s,old),ex(s,K); w=lambda e:100*np.mean(abs(np.exp(e)-1)<=.5); print(f"{t:44s} {s.sum():4d} places {len(np.unique(r[s])):4d} rivers | est/real x{np.exp(np.median(o)):.2f} -> x{np.exp(np.median(k)):.2f} | off x{np.exp(np.median(abs(o))):.2f} -> x{np.exp(np.median(abs(k))):.2f} | mean miss {np.minimum(abs(o),1.5).mean():.3f} -> {np.minimum(abs(k),1.5).mean():.3f} | within 50 {w(o):.0f} -> {w(k):.0f} | real over 3x est {100*np.mean(o<-np.log(3)):.0f} -> {100*np.mean(k<-np.log(3)):.0f} | est over 3x real {100*np.mean(o>np.log(3)):.0f} -> {100*np.mean(k>np.log(3)):.0f}")
print("columns",[c for c in ln][:30])
line("Vermont, clay 35 % or more",b&(mp=="central_vt")&(f("clay")>=35))
for i in np.flatnonzero((mp=="central_vt")&(f("clay")>=30)&op&np.isfinite(low)): print("   ",z["site"][i],z["name"][i],round(mi[i],1),"clay",round(float(f("clay")[i])),"real",round(float(np.exp(low[i])*z["km2"][i]),2),"before",round(float(np.exp(old[i,12:20].min())*z["km2"][i]),2),"now",round(float(np.exp(K[i,12:20].min())*z["km2"][i]),2))
for m in ("central_vt","lexington_va","jackson","central_pa","se_pa","ne_ct","n_georgia","smokies","w_nc","or_cascades"):
    s=b&(mp==m); print(m); line("  all",s); line("  under 25 sq mi",s&(mi<25)); line("  under 15 sq mi",s&(mi<15)); line("  under 5 sq mi",s&(mi<5)); line("  limestone (20 % or more)",s&(carb>=20))
    line("  limestone under 25 sq mi",s&(carb>=20)&(mi<25))
