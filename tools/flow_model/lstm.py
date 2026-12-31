"""a small LSTM in plain numpy (no new software): many series at once, trained by Adam; the loss counts from day `warm` on. fit(x: series x days x inputs, y: series x days with nan where unknown, w: series) -> weights; run(weights, x) -> series x days"""
import numpy as np
def init(ni,nh,seed=0):
    r=np.random.default_rng(seed); q=lambda a,b:np.linalg.qr(r.normal(size=(max(a,b),max(a,b))))[0][:a,:b]; W=np.concatenate([np.concatenate([r.normal(size=(ni,nh))/np.sqrt(ni),q(nh,nh)],0) for _ in range(4)],1).astype("f4"); b=np.zeros(4*nh,"f4"); b[nh:2*nh]=3.; return [W,b,(r.normal(size=(nh,1))*.01).astype("f4"),np.zeros(1,"f4")]
sig=lambda v:1/(1+np.exp(-v))
def forward(P,x,keep=False):
    W,b,V,c=P; n,T,ni=x.shape; nh=len(b)//4; h=np.zeros((n,nh),"f4"); s=np.zeros((n,nh),"f4"); H=np.zeros((T,n,nh),"f4"); C=[]
    for t in range(T):
        u=np.concatenate([x[:,t],h],1); a=u@W+b; i,f,o=sig(a[:,:nh]),sig(a[:,nh:2*nh]),sig(a[:,2*nh:3*nh]); g=np.tanh(a[:,3*nh:]); s0=s; s=f*s0+i*g; th=np.tanh(s); h=o*th; H[t]=h
        if keep: C.append((u,i,f,o,g,s0,th))
    return H,C
def run(P,x): H,_=forward(P,x.astype("f4")); return (H@P[2]+P[3])[...,0].T
def step(P,x,y,w,warm,drop,rg):
    H,C=forward(P,x,True); T,n,nh=H.shape; M=(rg.random((1,n,nh))>drop).astype("f4")/(1-drop) if drop else 1.; HD=H*M; p=(HD@P[2]+P[3])[...,0]; Y=y.T; k=np.isfinite(Y); k[:warm]=False; e=np.where(k,p-np.nan_to_num(Y),0); d=.35; g=np.clip(e,-d,d)*w[None]; N=max(k.sum(),1); g=(g/N).astype("f4"); loss=float((np.where(abs(e)<d,.5*e*e,d*(abs(e)-.5*d))*w[None]).sum()/N)      # Huber: a storm's miss doesn't rule
    W,b,V,c=P; gW,gb=np.zeros_like(W),np.zeros_like(b); gV=np.einsum("tnh,tn->h",HD,g)[:,None].astype("f4"); gc=np.array([g.sum()],"f4"); dh=np.zeros((n,nh),"f4"); ds=np.zeros((n,nh),"f4"); ni=x.shape[2]; mv=(V[:,0]*M[0] if drop else V[:,0])
    for t in range(T-1,-1,-1):
        u,i,f,o,gg,s0,th=C[t]; dh=dh+g[t][:,None]*mv; do=dh*th*o*(1-o); ds=ds+dh*o*(1-th*th); a=np.concatenate([ds*gg*i*(1-i),ds*s0*f*(1-f),do,ds*i*(1-gg*gg)],1).astype("f4"); gW+=u.T@a; gb+=a.sum(0); dh=a@W[ni:].T; ds=ds*f
    return loss,[gW,gb,gV,gc]
def fit(x,y,w,nh=48,epochs=30,batch=96,warm=90,length=365,lr=.004,drop=.3,seed=0,log=None):
    x=x.astype("f4"); w=w.astype("f4"); rg=np.random.default_rng(seed); P=init(x.shape[2],nh,seed); m=[np.zeros_like(p) for p in P]; v=[np.zeros_like(p) for p in P]; k=0; n,T,_=x.shape; per=max(1,T//(length-warm)); tot=epochs*int(np.ceil(n*per/batch)); it=0
    for ep in range(epochs):
        S=np.repeat(np.arange(n),per); rg.shuffle(S); L=[]
        for a in range(0,len(S),batch):
            j=S[a:a+batch]; t0=rg.integers(0,T-length+1,len(j)); ix=t0[:,None]+np.arange(length)[None]; loss,G=step(P,x[j[:,None],ix],y[j[:,None],ix],w[j],warm,drop,rg); gn=np.sqrt(sum((q*q).sum() for q in G)); f=min(1,1/max(gn,1e-9)); k+=1; it+=1; r=lr*min(1,it/20)*(.5*(1+np.cos(np.pi*it/tot))+.02); L.append(loss)
            for q in range(4): gq=G[q]*f; m[q]=.9*m[q]+.1*gq; v[q]=.999*v[q]+.001*gq*gq; P[q]=(P[q]-r*(m[q]/(1-.9**k))/(np.sqrt(v[q]/(1-.999**k))+1e-8)).astype("f4")
        if log and (ep%log==0 or ep==epochs-1): print(f"   epoch {ep}: {np.mean(L):.4f}",flush=True)
    return P
if __name__=="__main__":      # the slopes against differences, and a toy: a leaky store fed by rain
    rg=np.random.default_rng(1); P=[p.astype("f8") for p in init(3,4,1)]; x=rg.normal(size=(5,12,3)); y=rg.normal(size=(5,12)); w=np.ones(5)
    import builtins; _,G=step(P,x,y,w,2,0,rg)
    for q in range(4):
        i=tuple(rg.integers(0,s) for s in P[q].shape); o=P[q][i]; P[q][i]=o+1e-3; a=step(P,x,y,w,2,0,rg)[0]; P[q][i]=o-1e-3; b=step(P,x,y,w,2,0,rg)[0]; P[q][i]=o; print(q,"slope",round(float(G[q][i]),6),"by differences",round((a-b)/2e-3,6))
    import time; t=time.time(); r=rg.gamma(.3,1,size=(120,900)); s=np.zeros((120,900)); v=np.zeros(120)
    for d in range(900): v=.93*v+r[:,d]; s[:,d]=np.log(v+.1)
    Q=fit(r[:100,:,None],s[:100],np.ones(100),nh=16,epochs=12,batch=32,length=200,warm=60,drop=0); p=run(Q,r[100:,:,None]); print("toy: spread",s[100:,100:].std().round(2),"error",(p-s[100:])[:,100:].std().round(3),round(time.time()-t,1),"s")
