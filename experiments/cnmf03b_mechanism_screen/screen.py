import json, time, hashlib, os
from pathlib import Path
import numpy as np
import torch
from scipy.spatial.distance import cdist
from scipy.stats import rankdata
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import kmeans_plusplus
from bami.data.control_programs import ControlProgramFitConfig, _fit_nmf_restarts
from bami.data.cnmf_background import fit_poisson_rates, split_signed_residuals
from bami.diagnostics.cnmf_bank_scores import signed_rank_surrogate
from bami.diagnostics.exact_kmeans import exact_kmeans
from bami.diagnostics.cnmf_secondary_scores import ridge_prediction
from bami.diagnostics.cnmf_dixit_grade import REFERENCES

P=Path("inputs/cnmf02_scores")
OUT=Path("/tmp/cnmf03b-mechanism-sweep")
OUT.mkdir(exist_ok=True)
cfg=ControlProgramFitConfig(n_programs=30,n_restarts=12,max_iterations=500,program_regularization=0.0,cell_weight_regularization=0.0)
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name):
    with np.load(P/(name+".npz"),allow_pickle=False) as f: return {k:f[k] for k in f.files}
assert digest(P/"train.npz")=="957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3"
assert digest(P/"development.npz")=="9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7"
a,d,b=load("train"),load("development"),load("coefficients_101")
genes=a["gene_ids"]
assert np.array_equal(genes,d["gene_ids"]) and np.array_equal(genes,b["gene_ids"])
assert np.array_equal(a["cell_ids"],b["cell_ids"])
def tensor(x,dtype=None): return torch.as_tensor(x,device="cuda",dtype=dtype)
C,L=tensor(a["counts"]),tensor(a["library_sizes"])
D,DL=tensor(d["counts"]),tensor(d["library_sizes"])
target_train=(C*(10000/L).float()[:,None]).log1p()
target_dev=(D*(10000/DL).float()[:,None]).log1p()
Z=C*(10000/L).float()[:,None]/tensor(b["training_sd"]).float()
DZ=D*(10000/DL).float()[:,None]/tensor(b["training_sd"]).float()
B=tensor(b["coefficients"])
rates=fit_poisson_rates(C,L)
Q=tensor(b["nuisance"])
dq=load("development_nuisance")
assert np.array_equal(dq["cell_ids"],d["cell_ids"])
DQ=tensor(dq["standardized"])
refs={}
for name,ref in REFERENCES.items():
    path=P/(name+".npz")
    assert digest(path)==ref["sha256"]
    item=load(name)
    lookup={g:i for i,g in enumerate(item["gene_ids"])}
    ix=np.array([i for i,g in enumerate(genes) if g in lookup])
    jx=np.array([lookup[genes[i]] for i in ix])
    refs[name]=(ix,item["mean_z_difference"][:,jx],item["welch_t"][:,jx])
def rank_norm(x):
    r=rankdata(x,axis=1).astype(np.float64)
    r-=r.mean(axis=1,keepdims=True)
    n=np.linalg.norm(r,axis=1,keepdims=True)
    return np.divide(r,n,out=np.zeros_like(r),where=n>0)
refs={name:(ix,rank_norm(m),rank_norm(t)) for name,(ix,m,t) in refs.items()}
def bio(h):
    out={}
    for name,(ix,m,t) in refs.items():
        xr=rank_norm(h[:,ix])
        for sig,rr in [("mean_z_difference",m),("welch_t",t)]:
            sim=np.maximum(xr@rr.T,0)
            i,j=linear_sum_assignment(sim,maximize=True)
            out[name+"_"+sig]=float(sim[i,j].sum()/len(rr))
    return out
def consensus(programs):
    p=programs.reshape(360,-1)
    ds=cdist(p,p,metric="euclidean")
    np.fill_diagonal(ds,np.inf)
    density=np.partition(ds,2,axis=1)[:,:3].mean(axis=1)
    ids=np.flatnonzero(density<0.7214)
    xx=np.ascontiguousarray(p[ids]); x=tensor(xx)
    rng=np.random.RandomState(9)
    best=None
    for _ in range(10):
        init,_=kmeans_plusplus(xx,n_clusters=30,random_state=rng)
        res=exact_kmeans(x,tensor(init),max_iterations=300)
        labels=res.labels.cpu().numpy()
        centers=res.centers.cpu().numpy()
        inertia=float(np.square(xx.astype(np.float64)-centers[labels].astype(np.float64)).sum())
        if best is None or inertia<best[0]: best=(inertia,labels,centers)
    _,lab,h=best
    labels=np.full(360,-1,dtype=np.int32);labels[ids]=lab
    cover=(labels.reshape(12,30,1)==np.arange(30)).any(axis=1).sum(axis=0)
    kept=np.flatnonzero(cover>=9)
    return h,kept,cover,labels
def score_bank(name,programs,train=None,dev=None,weight=1.0):
    h,kept,cover,labels=consensus(programs)
    if len(kept)==0: raise ValueError("No covered programs")
    H=h[kept]
    if H.shape[1]==4000:
        pos,neg=np.split(H.astype(np.float64),2,axis=1)
        neg/=weight
        projected=pos-neg
        if weight==1.0: projected=signed_rank_surrogate(H)
        scores=bio(projected)
        projections={k:bio(v) for k,v in {"positive":pos,"negative":-neg,"signed":projected,"magnitude":pos+neg}.items()}
    else:
        scores=bio(H); projections={}
    out=dict(arm=name,covered=len(kept),coverage=float(cover[kept].mean()/12),bio=scores,projection_ablation=projections,scope="exploratory floating64 scoring, not VIPER certified")
    if train is not None:
        pred=ridge_prediction(train,dev,target_train,H)
        observed=target_dev.cpu().numpy()
        out["dev_rmse"]=float(np.sqrt(np.mean((pred.astype(np.float64)-observed.astype(np.float64))**2)))
    np.savez(OUT/(name+"_consensus.npz"),centers=h,kept=kept,coverage=cover,labels=labels,genes=genes)
    print(json.dumps(out),flush=True)
    with (OUT/"results.jsonl").open("a") as f:
        f.write(json.dumps(out)+"\n");f.flush();os.fsync(f.fileno())
def pearson(c,l,theta=None,cap=None):
    mu=l[:,None]*rates[None,:]
    var=mu if theta is None else mu+mu.square()/theta
    r=((c.double()-mu)/var.sqrt()).float()
    return r if cap is None else r.clamp(-cap,cap)
def residuals(model,theta=None,cap=None):
    if model=="linear":return Z-B[0],DZ-B[0]
    if model=="full":return Z-B[0]-Q@B[1:],DZ-B[0]-DQ@B[1:]
    return pearson(C,L,theta,cap),pearson(D,DL,theta,cap)
def project(r,kind,weight):
    if kind=="clip":return r.clamp_min(0)
    if weight==1:return split_signed_residuals(r)
    return torch.cat((r.clamp_min(0),(-r).clamp_min(0)*weight),dim=1)

grid=[("poisson_signed","pearson",None,None,"signed",1.0),
      ("nb100_signed","pearson",100.0,None,"signed",1.0),
      ("nb100_clip","pearson",100.0,None,"clip",1.0),
      ("full_ols_signed","full",None,None,"signed",1.0),
      ("nb10_signed","pearson",10.0,None,"signed",1.0),
      ("nb10_clip","pearson",10.0,None,"clip",1.0),
      ("linear_signed_half_negative","linear",None,None,"signed",0.5),
      ("linear_signed_double_negative","linear",None,None,"signed",2.0),
      ("poisson_signed_cap10","pearson",None,10.0,"signed",1.0),
      ("nb100_signed_cap10","pearson",100.0,10.0,"signed",1.0),
      ("poisson_signed_half_negative","pearson",None,None,"signed",0.5),
      ("poisson_signed_double_negative","pearson",None,None,"signed",2.0)]
print("GRID",json.dumps(grid),flush=True)
(OUT/"grid.json").write_text(json.dumps(grid,indent=2))
for name,sha in [("baseline_signed_channels","4d999d7bd2718df55bf3fbb0975e640920f664280033fde68aac93a98c31302b"),("baseline_poisson_clip","1c7cfd266a6bc3b5c65ef6d262cf5d8962898a5e4ae611b3c2c1e344dfe0ed08")]:
    arm=name.removeprefix("baseline_")
    path=P/("nuisance_101_"+arm+".npz")
    assert digest(path)==sha
    try:score_bank(name,load("nuisance_101_"+arm)["programs"])
    except Exception as e: print("BASELINE_ERROR",name,repr(e),flush=True)
for name,model,theta,cap,kind,weight in grid:
    t0=time.monotonic()
    try:
        r,rd=residuals(model,theta,cap)
        x,y=project(r,kind,weight),project(rd,kind,weight)
        del r,rd
        torch.manual_seed(9)
        h,w,rmse,it=_fit_nmf_restarts(x,cfg)
        raw=h.cpu().numpy()
        norm=np.linalg.norm(raw,axis=2,keepdims=True)
        programs=np.ascontiguousarray(raw/norm,dtype=np.float32)
        np.savez(OUT/(name+"_candidates.npz"),programs=programs,unnormalized_programs=raw,genes=genes,fit_rmse=rmse.cpu().numpy(),iterations=it)
        del h,w,raw
        print("FIT",name,it,"seconds",round(time.monotonic()-t0,2),flush=True)
        score_bank(name,programs,x,y,weight)
        del x,y,programs
    except Exception as e:
        import traceback
        print("ERROR",name,str(e),flush=True);traceback.print_exc()
    finally:
        torch.cuda.empty_cache()
print("SWEEP COMPLETE",flush=True)
