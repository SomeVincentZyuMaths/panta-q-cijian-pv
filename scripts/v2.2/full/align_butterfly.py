"""Optional editor tool. Produce word clocks, not a new transcription or an official YRC.

Requires torch, torchaudio (MMS_FA) and pypinyin. The render uses the checked-in numbers,
not the model. No audio, lyrics, embeddings or models are written into the repository.
"""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
import numpy as np
import torch
from torchaudio.pipelines import MMS_FA
from pypinyin import lazy_pinyin

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];HOP=320;SR=16000


def emissions(wave,model):
    # Windows all start on the same 20 ms grid. Discard the context on either end.
    out=[];N=(wave.numel()-400)//HOP+1
    for a in range(0,N,550):
        b=min(N,a+550);l=max(0,a-70);r=min(N,b+70)
        with torch.inference_mode():e=model(wave[None,l*HOP:(r-1)*HOP+400])[0][0]
        out.append(e[a-l:b-l].cpu().numpy());
    return np.concatenate(out)


def path(e,ids,windows=()):
    # Condition on the actual printed lyric. A blank may be skipped only between different letters.
    seq=np.zeros(2*len(ids)+1,int);seq[1::2]=ids;S=len(seq);v=np.full(S,-1e12);v[0]=0
    links=np.zeros((len(e),S),np.int8);hop=(seq[2:]!=0)&(seq[2:]!=seq[:-2])
    for t,score in enumerate(e):
        opts=np.array([v,np.r_[-1e12,v[:-1]],np.r_[[-1e12]*2,np.where(hop,v[:-2],-1e12)]])
        links[t]=opts.argmax(0);v=opts.max(0)+score[seq]
        for state,low,high in windows:
            if t<low or t>high:v[state]=-1e12
    s=S-2+v[-2:].argmax();out=np.zeros(len(e),int)
    if v[s]<-1e10:raise ValueError('no CTC path')
    for t in range(len(e)-1,-1,-1):out[t]=s;s-=int(links[t,s])
    return out


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);q=p.parse_args();torch.set_num_threads(4)
    track=json.loads((ROOT/'music/album.json').read_text('utf8'))['tracks'][1];pins=json.loads((ROOT/'scripts/sources.lock.json').read_text('utf8'))['tracks'][str(track['id'])]
    song=ROOT/'music'/(track['stem']+'.mp3');lrc=ROOT/'lyric'/(track['stem']+'.lrc')
    if any(hashlib.sha256(f.read_bytes()).hexdigest()!=pins[k] for f,k in [(song,'audio'),(lrc,'lrc')]):raise ValueError('Recording or LRC has changed')
    rows=[(int(mm)*60000+round(float(ss)*1000),s.strip()) for mm,ss,s in re.findall(r'^\[(\d+):([\d.]+)\](.+)$',lrc.read_text('utf8'),re.M)]
    pcm=subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(song),'-map','0:a:0','-ac','2','-ar',str(SR),'-f','f32le','pipe:1']);st=torch.from_numpy(np.frombuffer(pcm,'<f4').copy().reshape(-1,2).T)
    mid=st.mean(0);side=(st[0]-st[1])*.5;win=torch.hann_window(1024)
    m,s=(torch.stft(x,1024,256,window=win,return_complex=True) for x in (mid,side));weight=(m.abs()/(m.abs()+s.abs()*1.35+1e-6)).clamp(.08,1)**1.7
    centre=torch.istft(m*weight,1024,256,window=win,length=len(mid));model=MMS_FA.get_model(with_star=False).eval();alphabet={s:i for i,s in enumerate(MMS_FA.get_labels(star=None))}
    e=emissions(mid,model)*.40+emissions(centre,model)*.60
    manual={r['lrcMs']:r for r in json.loads((ROOT/'scripts/v2.1/guide.json').read_text('utf8'))['lines']};guide=[]
    for i,(on,text) in enumerate(rows):
        if on in manual:guide.append(manual[on]);continue
        nxt=rows[i+1][0] if i+1<len(rows) else round(len(mid)/16)
        stop=min(nxt-35,on+max(3500,1200*len(text))) if nxt-on>8500 and len(text)<10 else nxt-35
        lo=max(0,round((on-170)/20));hi=min(len(e),round(stop/20));phones=lazy_pinyin(text)
        if len(phones)!=len(text):raise ValueError(f'Unmapped glyph at {on}')
        ids=[];bound=[]
        for ph in phones:
            first=len(ids);ids.extend(alphabet[ch] for ch in ph.lower().replace('ü','v') if ch in alphabet);bound.append((1+2*first,2*len(ids)-1))
            if first==len(ids):raise ValueError(f'Missing syllable at {on}')
        trace=path(e[lo:hi],ids);starts=[];tails=[]
        if on in (166020,188070,210300,232600):
            # Four takes of the same 20-syllable folk refrain. In the melisma a single
            # unconstrained CTC pass sometimes squeezes four syllables into 100 ms.
            # Register on this take's first acoustic frame; these loose windows follow
            # the repeated phrase attacks in the four spectrograms, NOT uniform spacing.
            # Within each window the sung consonants/vowels still choose their own frame.
            beat=[.47,.93,1.84,2.75,3.23,3.65,4.59,5.48,5.98,6.42,7.39,7.83,8.28,8.75,9.16]
            gates=[(b-.29,b+.29) for b in beat]+[(9.48,10.97),(10.68,13.20),(13.08,13.72),(13.57,14.25)]
            origin=np.flatnonzero(trace==1)[0];assert len(bound)==len(gates)+1
            trace=path(e[lo:hi],ids,[(a,origin+round(l*50),origin+round(r*50)) for (a,_),(l,r) in zip(bound[1:],gates)])
        for a,b in bound:
            frames=np.flatnonzero((trace>=a)&(trace<=b));starts.append(int(20*(lo+frames[0])+9));tails.append(int(20*(lo+frames[-1])+29))
        # CTC peaks mark vowels/consonants more tightly than a sung syllable. Leave actual
        # breaths at line boundaries; never stretch a vocal across the instrumental break.
        off=min(nxt-35,tails[-1]+min(420,max(110,round((tails[-1]-starts[-1])*.50))))
        guide.append({'lrcMs':on,'onsetsMs':starts,'offMs':max(starts[-1]+20,off)})
    for x,y in zip(guide,guide[1:]):
        if x['offMs']<=y['onsetsMs'][0]:continue
        if x['lrcMs'] in manual: y['onsetsMs'][0]=max(y['onsetsMs'][0],x['offMs']);continue
        if x['onsetsMs'][-1]+25>y['onsetsMs'][0]:
            if y['lrcMs'] in manual:x['onsetsMs'][-1]=y['onsetsMs'][0]-35
            else:
                # Two separately constrained CTC searches can assign the join to the same
                # acoustic frame. Split that boundary instead of inventing a zero-length glyph.
                pivot=(x['onsetsMs'][-1]+y['onsetsMs'][0])//2
                x['onsetsMs'][-1]=min(x['onsetsMs'][-1],pivot-20);y['onsetsMs'][0]=max(y['onsetsMs'][0],pivot+20)
        x['offMs']=min(x['offMs'],y['onsetsMs'][0])
    for r in guide:
        edges=[*r['onsetsMs'],r['offMs']];assert all(a<b for a,b in zip(edges,edges[1:])),r
    obj={'trackId':track['id'],'audioSha256':pins['audio'],'lrcSha256':pins['lrc'],
         'method':'MMS_FA mix/centre pinyin CTC per LRC line, with cross-take acoustic windows for the four melismatic refrains. Preserves the three v2.1 preview annotations. Editorial estimates, not official word times.','lines':guide}
    q.out.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'),indent=1)+'\n','utf8');print(f'{len(guide)} lines / {sum(len(r["onsetsMs"]) for r in guide)} glyph timings -> {q.out}',flush=True)


if __name__=='__main__':main()
