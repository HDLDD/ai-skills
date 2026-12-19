"""Collect requested resources from a single URL or local medium per job. Python 3.11+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit, parse_qs

HERE=Path(__file__).resolve().parent
KINDS=('meta','video','audio','subs','frames','transcribe')
MEDIA={'.mp4','.webm','.mov','.mkv','.avi','.flv','.m4a','.mp3','.aac','.wav','.ogg','.opus','.flac','.ts','.m4v','.mka','.3gp'}

def run(args,timeout=None):
    result=subprocess.run(list(map(str,args)),encoding='utf-8',errors='replace',stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,timeout=timeout,env={**os.environ,'PYTHONUTF8':'1'})
    if result.returncode:
        msg=(result.stderr or result.stdout).strip().splitlines()
        raise RuntimeError(re.sub(r'https?://\S+','<URL>',msg[-1][:400]) if msg else 'command failed')
    return result.stdout

def save(path,value):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(path)

def timestamp(s):
    v=s.split(':')
    if len(v)>3 or not re.fullmatch(r'(?:\d+:){0,2}\d+(?:\.\d+)?',s) or any(float(n)>=60 for n in v[1:]):
        raise argparse.ArgumentTypeError('expected seconds, MM:SS or HH:MM:SS')
    return round(sum(float(n)*60**k for k,n in enumerate(reversed(v))),3)

def probe(file):
    data=json.loads(run(['ffprobe','-v','error','-of','json','-show_entries',
        'format=duration,size:stream=index,codec_type,codec_name,width,height,channels,sample_rate:stream_disposition=attached_pic:stream_tags=language',file],90))
    return {'duration':float(data.get('format',{}).get('duration') or 0),'bytes':file.stat().st_size,
            'streams':[s for s in data['streams'] if not s.get('disposition',{}).get('attached_pic')]}

def checked(file,kind,decode=False):
    desc=probe(file)
    if not any(s['codec_type']==kind for s in desc['streams']):
        raise ValueError(f'no {kind} stream in {file.name}')
    if decode:
        run(['ffmpeg','-nostdin','-v','error','-xerror','-i',file,'-map','0:'+kind[0]+':0','-f','null','-'])
    return desc

def ff(file,*options):
    run(['ffmpeg','-nostdin','-v','error','-y','-i',file,*options])

def collect(source,args):
    url=urlsplit(source)
    remote=url.scheme.lower() in ('http','https')
    if remote:
        if not url.hostname or url.username or url.password:raise ValueError('use a public URL')
        identity=source
        label=url.hostname
    else:
        file=Path(source).expanduser().resolve(strict=True)
        if not file.is_file():raise ValueError('expected a file')
        identity=f'{file} {file.stat().st_size} {file.stat().st_mtime_ns}'
        label=file.stem
    digest=hashlib.sha256(identity.encode()).hexdigest()[:16]
    work=args.out.resolve()/(re.sub(r'[^\w.-]+','_',label)[:45]+'-'+digest)
    work.mkdir(parents=True,exist_ok=True)
    print('Workspace:',work,flush=True)
    # Omit remote query strings, signed stream URLs and credentials from manifests.
    origin=url._replace(query='',fragment='').geturl() if remote else str(file)
    if remote and url.hostname in ('youtube.com','www.youtube.com','m.youtube.com') and url.path=='/watch':
        vid=parse_qs(url.query).get('v',[''])[0]
        if re.fullmatch(r'[\w-]+',vid):origin+='?v='+vid
    if remote and url.hostname.endswith('bilibili.com'):
        part=parse_qs(url.query).get('p',[''])[0]
        if part.isdigit():origin+='?p='+part
    state={'source':origin,'requested':args.get,'results':{}}
    manifest=work/'manifest.json'
    if manifest.exists():
        previous=json.loads(manifest.read_text(encoding='utf-8'))
        state['results'].update(previous.get('results',{}))
    current={}
    def note(key,status,**data):
        current[key]=status
        state['results'][key]=dict(status=status,**data)
        save(manifest,state)
        print(key,status,data.get('message',''),flush=True)
    def yt(*options):
        return run([sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--playlist-end','1',
                    '--no-progress','--no-warnings','--no-cache-dir','--socket-timeout','20','--retries','2','--no-overwrites',
                    *options,'--',source])
    def metadata():
        if remote:
            raw=json.loads(yt('-J','--skip-download'))
            if 'entries' in raw: raise ValueError('use one episode URL, not a collection')
            meta={k:raw.get(k) for k in ('title','id','uploader','duration','extractor','chapters','language')}
            for key in ('subtitles','automatic_captions'):meta[key]=sorted((raw.get(key) or {}).keys())
        else:
            meta=probe(file)
            meta['title']=file.name
        meta['source']=origin
        save(work/'meta.json',meta)
        return 'ok',dict(path='meta.json',duration=meta['duration'])
    def download(kind):
        stem=f'video-{args.height}' if kind=='video' else ('audio-small' if args.speech_audio else 'audio')
        def files():
            return [p for p in work.glob(stem+'.*') if p.stem==stem and p.suffix.lower() in MEDIA]
        existing=files()
        if not existing:
            fmt=(f'bv[height<={args.height}]+ba/b[height<={args.height}]/bv[height<={args.height}]/b[height<=?{args.height}]'
                 if kind=='video' else ('wa/w' if args.speech_audio else 'ba/b'))
            yt('-f',fmt,'--merge-output-format','mkv','-o',work/(stem+'.%(ext)s'))
        output=files()
        if not output:raise ValueError('no completed media file')
        return output[0]
    def video():
        path=download('video') if remote else file
        descr=checked(path,'video',args.verify)
        return 'ok',dict(path=str(path),decode_checked=args.verify,**descr)
    def audio():
        path=file if not remote else next((p for p in work.glob(f'video-{args.height}.*')
               if p.stem==f'video-{args.height}' and p.suffix.lower() in MEDIA and
               any(s['codec_type']=='audio' for s in probe(p)['streams'])),None)
        if path is None:path=download('audio')
        desc=checked(path,'audio')
        if any(s['codec_type']=='video' for s in desc['streams']):
            target=work/(path.stem+'-extracted.mka')
            if not target.exists():
                pending=work/'extracted.partial.mka'
                ff(path,'-map','0:a:0','-c:a','copy',pending)
                pending.replace(target)
            path=target
        return 'ok',dict(path=str(path),decode_checked=args.verify,**checked(path,'audio',args.verify))
    def subs():
        folder=work/('subtitles-'+hashlib.sha256(args.sub_langs.encode()).hexdigest()[:8]);folder.mkdir(exist_ok=True)
        if remote:
            yt('--skip-download','--write-subs','--write-auto-subs','--sub-langs',args.sub_langs,
               '--sub-format','vtt/srt/ass/best','-o',folder/'source.%(ext)s')
        else:
            for stream in probe(file)['streams']:
                if stream['codec_type']!='subtitle':continue
                index=stream['index']
                ff(file,'-map',f'0:{index}','-c:s','srt',folder/f'track-{index}.srt')
        files=[str(p.relative_to(work)) for p in folder.iterdir() if p.is_file() and p.suffix!='.part' and p.stat().st_size]
        return ('ok' if files else 'empty'),dict(files=files)
    def frames():
        info=state['results']['video']
        path=Path(info['path'])
        folder=work/f'frames-{args.height}'
        folder.mkdir(exist_ok=True)
        if args.at:
            files=[]
            for t in args.at:
                if info['duration'] and t>=info['duration']:raise ValueError(f'{t} seconds past end')
                img=folder/f't{t:010.3f}.png'
                run(['ffmpeg','-nostdin','-v','error','-y','-ss',t,'-i',path,'-map','0:V:0','-frames:v','1',img])
                if not img.is_file() or not img.stat().st_size:raise ValueError(f'no frame at {t}')
                files.append(str(img.relative_to(work)))
            return 'ok',dict(files=files,times=args.at)
        run([sys.executable,HERE/'smart_shots.py','--video',path,'--out',folder,'--fps',args.fps])
        picks=json.loads((folder/'shots.json').read_text(encoding='utf8'))['picks']
        return ('ok' if picks else 'empty'),dict(path=folder.name,count=len(picks))
    def transcribe():
        folder=work/f'asr-{args.language}-{args.chunk_seconds}s'
        command=[sys.executable,HERE/'transcribe_sensevoice.py','--input',state['results']['audio']['path'],
                 '--out-dir',folder,'--language',args.language,'--chunk-seconds',args.chunk_seconds]
        if args.model_dir:command+=['--model-dir',args.model_dir]
        run(command)
        rows=json.loads((folder/'transcript.json').read_text(encoding='utf8'))
        return ('ok' if rows else 'empty'),dict(path=folder.name,segments=len(rows))
    def heartbeat(key,done):
        start=time.monotonic()
        while not done.wait(15):
            partial=sum(f.stat().st_size for f in work.glob('*.part') if f.is_file())
            print(f'{key} running {int(time.monotonic()-start)}s, partial files {partial/1048576:.2f} MiB',flush=True)
    kinds=set(args.get)
    if 'transcribe' in kinds:kinds.add('audio')
    if 'frames' in kinds:kinds.add('video')
    for key,action in zip(KINDS,[metadata,video,audio,subs,frames,transcribe]):
        if key not in kinds:continue
        dependency={'frames':'video','transcribe':'audio'}.get(key)
        if dependency and state['results'][dependency]['status']!='ok':
            note(key,'blocked',message='missing '+dependency)
            continue
        done=threading.Event()
        threading.Thread(target=heartbeat,args=(key,done),daemon=True).start()
        try:
            print(key,'starting',flush=True)
            status,details=action()
            note(key,status,**details)
        except Exception as exc:note(key,'error',message=str(exc)[:450])
        finally:done.set()
    return all(status in ('ok','empty') for status in current.values())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('sources',nargs='+')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--get',nargs='+',choices=KINDS,default=['meta'])
    ap.add_argument('--at',nargs='+',type=timestamp)
    ap.add_argument('--height',type=int,default=720)
    ap.add_argument('--fps',type=float,default=2)
    ap.add_argument('--language',choices=['auto','zh','en','ja','ko','yue'],default='auto')
    ap.add_argument('--sub-langs',default='zh.*,en.*')
    ap.add_argument('--model-dir',type=Path)
    ap.add_argument('--chunk-seconds',type=int,default=15)
    ap.add_argument('--speech-audio',action='store_true',help='prefer a small audio stream for speech')
    ap.add_argument('--verify',action='store_true')
    args=ap.parse_args()
    if args.at and 'frames' not in args.get:ap.error('--at requires --get frames')
    if not (0<args.fps<=30 and args.height>0 and args.chunk_seconds>0):ap.error('invalid sampling or duration')
    success=True
    for source in args.sources:
        try:success=collect(source,args) and success
        except Exception as exc:
            print('Input error:',str(exc)[:300],file=sys.stderr)
            success=False
    sys.exit(0 if success else 1)
if __name__=='__main__':
    main()
