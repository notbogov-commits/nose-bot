import numpy as np, soundfile as sf, sys
AMT=float(sys.argv[1]); OUT=sys.argv[2]
from scipy.signal import firwin2, minimum_phase
def ltas(x, sr, n=8192):
    hop=n//2
    fr=np.lib.stride_tricks.sliding_window_view(x,n)[::hop]*np.hanning(n)
    S=np.abs(np.fft.rfft(fr))**2; e=S.sum(1)
    act=e>np.percentile(e,40); q=e<=np.percentile(e,6)
    return np.fft.rfftfreq(n,1/sr), S[act].mean(0), S[q].mean(0)
ref,sr=sf.read('ref48.wav'); raw,_=sf.read('raw48.wav')
f,R,_=ltas(ref,sr); _,X,N=ltas(raw[:sr*400],sr)
def smooth(S, frac=1/3):
    out=np.empty_like(S)
    for i,fi in enumerate(f):
        lo,hi=fi*2**(-frac/2),fi*2**(frac/2)
        m=(f>=lo)&(f<=hi); out[i]=S[m].mean() if m.any() else S[i]
    return out
Rs,Xs,Ns=smooth(R),smooth(X),smooth(N)
g=10*np.log10(Rs/Xs)
k=(f>800)&(f<1200); g-=g[k].mean()
# don't boost where raw is near its noise floor
snr=10*np.log10(Xs/Ns)
g=np.minimum(g, np.where(snr<20, 0, 99))
g=np.clip(g,-12,10)*AMT
g[f<70]=np.minimum(g[f<70],-12)
g[f<55]=-24
g[f>16000]=np.minimum(g[f>16000],0)
for fr_ in [60,100,150,200,300,500,800,1200,2000,3000,4500,6000,8000,10000,12000,15000]:
    i=np.argmin(abs(f-fr_)); print(f"{fr_}:{g[i]:+.1f}(snr{snr[i]:.0f})",end="  ")
print()
ntap=8191
h=firwin2(ntap, f/(sr/2), 10**(g/10), fs=2)
h=minimum_phase(h, method='homomorphic', n_fft=2**16)
h/=1  # keep
sf.write(OUT, h.astype(np.float32), sr, subtype='FLOAT')
print(len(h))
