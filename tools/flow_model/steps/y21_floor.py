"""how sure is what I am judged by? Virginia's small creeks by hand: the miss by how many days were measured; and at gauges: the card's quantity as one, two, four, eight visits in July to October would have it (each brought to the usual by the gauges around on that day), against the gauge's own"""
import sys; exec(open("code/y5_lean.py").read().split('if __name__')[0].replace("G=[(D,S,C,n0) for D in (40,80,200) for S in (.7,1.5,5) for C in (.2,.6,5) for n0 in (1,3,8)]","G=[(80,5,5,1)]")); p0=R[(80,5,5,1)]; va=M=="lexington_va"; sq=q.sq.to_numpy(float); g=q.g.to_numpy(bool); nn=q.n.to_numpy(float); m=np.minimum(abs((q.y-q.mine).to_numpy(float)-p0),1.5)
EA=q.lon.to_numpy(float)>-100
for t,s0 in (("Virginia by hand <25",va&~g&(sq<25)),("East by hand <25",EA&~g&(sq<25)),("Virginia limestone by hand",va&~g&(c>=.2))):
    print(t," | ".join(f"{a}-{b-1:.0f} days: {riv(m,s0&(nn>=a)&(nn<b)).mean():.3f} ({int((s0&(nn>=a)&(nn<b)).sum())})" for a,b in ((1,2),(2,4),(4,8),(8,16),(16,1e4)) if (s0&(nn>=a)&(nn<b)).sum()>4))
print("Virginia gauges <25:",round(riv(m,va&g&(sq<25)).mean(),3),int((va&g&(sq<25)).sum()),"| East gauges <25",round(riv(m,EA&g&(sq<25)).mean(),3),int((EA&g&(sq<25)).sum()))
