import numpy as np,warnings,os; warnings.filterwarnings("ignore"); os.environ["PYTHONWARNINGS"]="ignore"
from sklearn.ensemble import ExtraTreesRegressor as ET
from scipy.optimize import minimize
def et(Xa,Ta,w,Xe,n=300,mf=.4,leaf=2,seed=1): return ET(n,min_samples_leaf=leaf,max_features=mf,n_jobs=6,random_state=seed).fit(Xa,Ta,w).predict(Xe)
class GP:
    """many outputs, one kernel: space (exponential) + likeness (each description with its own reach) + a straight-line part + the gauge's own noise; settings by the greatest likelihood on (at most) sub gauges"""
    def __init__(s,sub=700,seed=0,it=60): s.sub,s.seed,s.it=sub,seed,it
    def fit(s,Z,xy,Y,w):
        s.mu,s.sd=Z.mean(0),Z.std(0)+1e-6; Z=np.clip((Z-s.mu)/s.sd,-4,4); r=np.random.default_rng(s.seed); s.ym=np.average(Y,axis=0,weights=w); R=Y-s.ym; u,S,Vt=np.linalg.svd(R,full_matrices=False); q=min(6,Y.shape[1]); s.V=Vt[:q]; A=R@s.V.T; s.as_=A.std(0); A=A/s.as_
        i=r.permutation(len(Z))[:s.sub]; lam=(s.as_**2)/(s.as_**2).sum(); p=Z.shape[1]; Zi,xi,Ai,wi=Z[i],xy[i],A[i],w[i]; n=len(i); D=np.hypot(xi[:,None,0]-xi[None,:,0],xi[:,None,1]-xi[None,:,1]); D2=(Zi[:,None]-Zi[None])**2; L=Zi@Zi.T/p
        def f(t):
            a,b,c,no,ls=np.exp(np.clip(t[:4],-9,4)).tolist()+[np.exp(np.clip(t[4],2,7))]; g=np.exp(np.clip(t[5:],-8,3)); E=np.exp(-D/ls); G=np.exp(-.5*np.tensordot(D2,g,1)); K=a*E+b*G+c*L+np.diag(no/wi)+1e-6*np.eye(n); C=np.linalg.cholesky(K); Ki=np.linalg.inv(C); Ki=Ki.T@Ki; al=Ki@Ai; M=sum(lam[k]*np.outer(al[:,k],al[:,k]) for k in range(q))-Ki      # the outputs' likelihoods, weighed by their share
            nll=.5*sum(lam[k]*Ai[:,k]@al[:,k] for k in range(q))+np.log(np.diag(C)).sum(); gr=np.zeros_like(t); gr[0]=-.5*(M*a*E).sum(); gr[1]=-.5*(M*b*G).sum(); gr[2]=-.5*(M*c*L).sum(); gr[3]=-.5*(np.diag(M)*no/wi).sum(); gr[4]=-.5*(M*a*E*D/ls).sum(); H=M*b*G; gr[5:]=.25*g*np.tensordot(H,D2,([0,1],[0,1])); pr=.5*((t[5:]+4)**2/4).sum()+.5*((t[:4]-np.array([-1.5,-1,-1,-1.5]))**2/4).sum(); gr[5:]+=(t[5:]+4)/4; gr[:4]+=(t[:4]-np.array([-1.5,-1,-1,-1.5]))/4
            return nll+pr,gr
        t0=np.r_[-1.5,-1,-1,-1.5,np.log(60),np.full(p,-3.)]; o=minimize(f,t0,jac=True,method="L-BFGS-B",options=dict(maxiter=s.it)); s.t=o.x; s.Z,s.xy,s.w=Z,xy,w; s.K=s.k(Z,xy,Z,xy)+np.diag(np.exp(s.t[3])/w)+1e-6*np.eye(len(Z)); s.al=np.linalg.solve(s.K,A); return s
    def k(s,Z,x,Zb,xb):
        t=s.t; g=np.exp(np.clip(t[5:],-8,3)); D=np.hypot(x[:,None,0]-xb[None,:,0],x[:,None,1]-xb[None,:,1]); q=np.sqrt(g); A,B=Z*q,Zb*q; d2=(A**2).sum(1)[:,None]+(B**2).sum(1)[None]-2*A@B.T; return np.exp(t[0])*np.exp(-D/np.exp(np.clip(t[4],2,7)))+np.exp(t[1])*np.exp(-.5*np.clip(d2,0,None))+np.exp(t[2])*(Z@Zb.T)/Z.shape[1]
    def predict(s,Z,xy,var=False):
        Z=np.clip((Z-s.mu)/s.sd,-4,4); k=s.k(Z,xy,s.Z,s.xy); P=(k@s.al*s.as_)@s.V+s.ym
        if var: return P,np.exp(s.t[0])+np.exp(s.t[1])+np.exp(s.t[2])*(Z**2).mean(1)-np.einsum("ij,ji->i",k,np.linalg.solve(s.K,k.T))
        return P
def xy(lat,lon): return np.c_[lon*np.cos(np.radians(lat)),lat]*69.17
def krige(xa,la,Ra,w,xe,le,sill=.05,mi=30,sz=1.5,wide=.02,mw=150,nug=.06):
    c=lambda x,l,x2,l2:(lambda d:sill*np.exp(-d/mi-abs(l[:,None]-l2[None])/sz)+wide*np.exp(-d/mw))(np.hypot(x[:,None,0]-x2[None,:,0],x[:,None,1]-x2[None,:,1])); return c(xe,le,xa,la)@np.linalg.solve(c(xa,la,xa,la)+np.diag(nug/w),Ra)
