"""Bounded offline measurements. No API keys, transcripts, frame exports or remote inference."""
import hashlib
import math
from pathlib import Path
import subprocess
import zipfile
import numpy as np

MODEL_SHA = '4d8b4a53282dc83ef04e3e7dbc4fbc98082e34e44ed798e16c3a0cdd4c584faf'
FPS = 8
SECONDS = 60
MAX = 24_000_000


def decode(path, audio):
    # Only conventional media containers and local files. No playlists or URLs.
    opts = (['-map','0:a:0?', '-vn','-ac','1','-ar','16000','-f','s16le']
            if audio else ['-map','0:v:0','-an','-vf',f'fps={FPS},scale=40:40:flags=area',
                           '-pix_fmt','rgb24','-f','rawvideo'])
    cmd = ['ffmpeg','-v','error','-nostdin','-max_alloc','134217728','-protocol_whitelist','file',
           '-format_whitelist','mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,ogg','-threads','2',
           '-i',str(path.resolve()),'-sn','-dn','-threads','1','-t',str(SECONDS)] + opts + ['pipe:1']
    result = subprocess.run(cmd, timeout=40, env={'PATH':'/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin'},
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if result.returncode:
        if audio:
            return b''
        raise ValueError('Cannot decode video')
    return result.stdout


def classify(signal, model):
    from ai_edge_litert.interpreter import Interpreter
    blob = model.read_bytes()
    if hashlib.sha256(blob).hexdigest() != MODEL_SHA:
        raise ValueError('Unexpected classifier')
    with zipfile.ZipFile(model) as archive:
        labels = archive.read('yamnet_label_list.txt').decode().splitlines()
    net = Interpreter(model_content=blob, num_threads=1)
    net.allocate_tensors()
    source = net.get_input_details()[0]['index']
    target = net.get_output_details()[0]['index']
    categories = {'voice':['Speech','Narration, monologue','Conversation','Speech synthesizer'],
                  'music':['Music','Background music','Musical instrument'],
                  'laugh':['Laughter','Giggle'], 'applause':['Applause','Clapping'],
                  'tap':['Tap','Knock','Clicking','Typing','Tick'],
                  'impact':['Bang','Thump, thud','Smash, crash','Boom'],
                  'tone':['Beep, bleep','Ding','Bell'], 'ambient':['Wind','Rain','Traffic noise, roadway noise']}
    indices = {k:[labels.index(n) for n in names if n in labels] for k,names in categories.items()}
    events = []
    for i in range(0,len(signal)-3999,8000):
        frame = signal[i:i+15600]
        net.set_tensor(source, np.pad(frame,(0,15600-len(frame))))
        net.invoke()
        scores = net.get_tensor(target)[0]
        for name,slots in indices.items():
            prob = max((float(scores[k]) for k in slots), default=0.)
            if prob < .35:
                continue
            start, end = i/16000, round((i+len(frame))/16000,2)
            previous = next((e for e in reversed(events) if e[2]==name),None)
            if previous and start <= previous[1]:
                previous[1] = end
                previous[3] = max(previous[3],round(prob,2))
            else:
                events.append([start,end,name,round(prob,2)])
    return events[:16]


def picture(rgb):
    changes = np.mean(np.abs(np.diff(rgb.astype(np.int16), axis=0)), axis=(1,2,3))
    cuts = []
    for k, delta in enumerate(changes):
        around = np.r_[changes[max(0,k-5):k], changes[k+1:k+6]]
        baseline = float(np.median(around)) if len(around) else 0
        t = (k+1)/FPS
        if delta > max(26,baseline*2.25) and (not cuts or t-cuts[-1] >= .375):
            cuts.append(t)
    return dict(seconds=len(rgb)/FPS, cuts=cuts[:18], cutCount=len(cuts),
                openingChange=round(float(np.mean(changes[:2*FPS])),1))


def audio_events(signal, cuts):
    frames = signal[:(len(signal)//640)*640].reshape(-1,640)
    db = 10*np.log10(1e-10+(frames**2).mean(axis=1))
    loud = float(np.percentile(db,80))
    result = dict(seconds=round(len(signal)/16000,2), peakDbFS=round(20*math.log10(
        max(1e-5,float(np.abs(signal).max()))),1), quiet=[], accents=[], nearCuts=[])
    if result['peakDbFS'] < -60:
        return dict(result, status='very_quiet')
    low = db < max(-58,min(-35,loud-16))
    edges = np.flatnonzero(np.diff(np.r_[False,low,False].astype(np.int8))).reshape(-1,2)
    result['quiet'] = [[round(a*.04,2),round(b*.04,2)] for a,b in edges.tolist() if b-a >= 6][:10]
    hits = []
    for i in range(4,len(db)):
        if db[i] - np.median(db[i-4:i]) >= 10 and db[i] >= loud-3 and (not hits or i-hits[-1]>=7):
            hits.append(i)
    times = [round(i*.04,2) for i in hits]
    result['accents'] = times[:15]
    result['nearCuts'] = [[c,min(times,key=lambda t:abs(t-c))] for c in cuts
                          if any(abs(c-t)<=.16 for t in times)][:8]
    return dict(result,status='measured')


def measure(path, model):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX:
        raise ValueError('Unsupported input')
    frames = np.frombuffer(decode(path,False),np.uint8).reshape(-1,40,40,3)
    if not FPS <= len(frames) <= SECONDS*FPS:
        raise ValueError('Invalid video')
    result = picture(frames)
    audio = np.frombuffer(decode(path,True),'<i2').astype(np.float32)/32768.
    if len(audio)<4000:
        result['audio'] = {'status':'missing_or_undecodable'}
        return result
    data = audio_events(audio,result['cuts'])
    if data['status']=='measured':
        try:
            data['classes'] = classify(audio,model)
        except Exception:
            data['classifier'] = 'unavailable'
    result['audio'] = data
    return result
