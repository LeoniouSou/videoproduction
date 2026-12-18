"""Render only the approved storyboard. Keep all outputs local and versioned."""
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_STORED
import re
import shutil
import subprocess as sp
import wave

from .base import FPS, RATIOS, check, fresh, sha, write
from .library import brand, browser, ffmpeg, local
from .layout import open_page, posters, web
from .review import checked, still
from .story import views

RATE = 48000


def music(frames, output):
    """Stay on the approved master for 19.2 s. Resolve whole phrases into its coda."""
    import numpy as np
    def samples(key):
        with wave.open(str(brand()[key]), "rb") as f:
            check((f.getframerate(), f.getnchannels(), f.getsampwidth()) == (RATE, 2, 2),
                  f"请核对 {key} 声道和采样率")
            return np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1,2)
    lead, loop, signature = map(samples, ("score", "loop", "signature"))
    phrase = len(loop)//2
    check(len(signature)==round(3.6*RATE) and len(lead)==len(loop)+len(signature)
          and phrase==round(9.6*RATE), "请使用 Daylight 原版三段配乐")
    n = frames*(RATE//FPS) - len(signature)
    check(n>0, "缺少正文")
    body = np.tile(loop, (1+n//len(loop),1))[:n]
    body[:len(loop)] = lead[:min(len(loop),n)]
    if n % phrase == 0:
        if n % len(loop):
            t = np.linspace(0,1,phrase)[:,None]
            w = .5-.5*np.cos(np.pi*np.clip((t-.145)/.22,0,1))
            body[-phrase:] = np.rint((1-w)*body[-phrase:]+w*lead[phrase:len(loop)])
        signature = lead[len(loop):]
    else:
        length = min(n,round(.24*RATE))
        fade = np.cos(np.linspace(0,np.pi/2,length))[:,None]**2
        body[-length:] = np.rint(body[-length:]*fade)
    with wave.open(str(output), "wb") as f:
        f.setparams((2,2,RATE,0,"NONE","not compressed"))
        f.writeframes(body.astype("<i2").tobytes())
        f.writeframes(signature.astype("<i2").tobytes())


def run(args):
    result = sp.run([ffmpeg(), "-hide_banner", "-nostdin", "-nostats", "-xerror", *map(str,args)],
                    stdout=sp.PIPE, stderr=sp.PIPE)
    log = result.stderr.decode("utf-8","replace")
    check(result.returncode==0, "FFmpeg 失败\n"+log[-1400:])
    return result.stdout, log


def clips_for(job, temp):
    result = {}
    for key, row in job["sources"].items():
        if "clip" not in row:
            continue
        c = row["clip"]
        home = temp / key
        home.mkdir()
        run(["-ss",c["start"],"-i",local(row,True),"-t",c["end"]-c["start"],"-an",
             "-vf",f"fps={FPS}", "-threads","2",home/"%06d.png"])
        urls = [f.as_uri() for f in sorted(home.glob("*.png"))]
        check(urls and abs(len(urls)-(c["end"]-c["start"])*FPS)<2, f"片段越界 {key}")
        result[key] = (urls, round((c["still"]-c["start"])*FPS))
    return result


def frames_for(job, folder, ratio, clips):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pl:
        b = browser(pl)
        try:
            for n, card in enumerate(job["pages"][:-1],1):
                count = card["end"]-card["start"]
                for part, scene in enumerate(views(card), 1):
                    p = open_page(b,job,scene,ratio)
                    p.evaluate(web("motion.js"), dict(kind=card["kind"], frames=count, fps=FPS, last=n==len(job["pages"])-1))
                    approved = still(folder,ratio,n,part=part).read_bytes()
                    moving = {k:clips[k] for k in scene["media"] if k in clips}
                    length = scene["end"] - scene["start"]
                    for offset in range(length):
                        # Keep text and transitions on the page clock, footage on the shot clock.
                        frame = scene["start"] - card["start"] + offset
                        sources = {}
                        for key,(urls,idx) in moving.items():
                            check(len(urls)<=length, f"素材 {key} 比画面停留时间长，请缩短所选区间")
                            at = offset if offset<idx else offset-length+len(urls)
                            if offset<idx or at>idx:
                                sources[key] = urls[at]
                        if card["kind"] == "overview" or (frame==0 and n==1) or (not sources and 26<=frame<count-8):
                            yield approved
                        else:
                            p.evaluate("arg=>window.drawFrame(arg)",dict(frame=frame,sources=sources))
                            yield p.screenshot(type="png", scale="device")
                    p.close()
        finally:
            b.close()


def encode(job, folder, ratio, dest, temp, clips):
    graph = ("[0:v]scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,"
             f"setsar=1,setpts=N/({FPS}*TB)[body];[1:v]format=yuv420p,setsar=1,"
             f"setpts=N/({FPS}*TB)[end];[body][end]concat=n=2:v=1:a=0[v]")
    cmd = [ffmpeg(),"-hide_banner","-loglevel","error","-xerror","-f","image2pipe",
           "-framerate",str(FPS),"-threads","2","-c:v","png","-i","pipe:0",
           "-i",brand()[ratio+"_clip"],"-i",temp/"master.wav","-filter_complex",graph,
           "-map","[v]","-map","2:a","-c:v","libx264","-pix_fmt","yuv420p","-crf","14",
           "-preset","fast","-threads","4","-r",str(FPS),"-colorspace","bt709","-color_primaries",
           "bt709","-color_trc","bt709","-c:a","aac","-b:a","224k","-ar",str(RATE),
           "-movflags","+faststart",dest]
    log = temp/(ratio+".log")
    with log.open("wb") as err, sp.Popen(cmd,stdin=sp.PIPE,stderr=err) as proc:
        try:
            for data in frames_for(job,folder,ratio,clips):
                proc.stdin.write(data)
            proc.stdin.close()
        except BrokenPipeError:
            raise ValueError(log.read_text(errors="replace")[-1200:]) from None
        except BaseException:
            proc.kill()
            raise
        check(proc.wait()==0, log.read_text(errors="replace")[-1200:])


def inspect(job, folder, ratio, movie, internal):
    """Decode the entire stream and compare each change of imagery against its proof."""
    import numpy as np
    from PIL import Image
    _, log = run(["-i",movie,"-map","0:v","-map","0:a","-af","ebur128=peak=true:framelog=verbose",
                  "-f","null","-"])
    size = f"1080x{RATIOS[ratio]*3}"
    check(re.search(r"Video: h264[^\n]*"+size+r"[^\n]*30 fps",log), f"{ratio} 编码或尺寸错误")
    peaks = re.findall(r"Peak:\s+([-\d.]+) dBFS",log)
    counts = re.findall(r"frame=\s*(\d+)",log)
    check(counts and int(counts[-1])==job["total_frames"], f"{ratio} 实际帧数异常 {counts}")
    check(re.search(r"Audio: aac.*48000 Hz, stereo",log), "缺少双声道配乐")
    check(peaks and -60<float(peaks[-1])<0, f"{ratio} 音轨静默或削波 {peaks}")
    audio, _ = run(["-i",movie,"-vn","-ac","2","-ar",str(RATE),"-f","s16le","pipe:1"])
    samples = np.frombuffer(audio,dtype="<i2").reshape(-1,2)
    check(abs(len(samples)-job["total_frames"]*(RATE//FPS))<=1024, f"{ratio} 音画时长不符")
    for end in (samples[:RATE//2], samples[-RATE:]):
        check(np.max(np.abs(end.astype(float)))>20, f"{ratio} 音频首尾有静音")
    checks = [(n, part, scene) for n, page in enumerate(job["pages"], 1)
              for part, scene in enumerate(views(page), 1)]
    points = [p["start"]+round((p["end"]-p["start"])*.62) for _, _, p in checks]
    points[0] = 0
    sel = "select='" + "+".join(f"eq(n,{i})" for i in points)+"'"
    raw,_ = run(["-i",movie,"-vf",sel+",scale=180:-2:flags=area,format=rgb24",
                 "-fps_mode","passthrough","-f","rawvideo","pipe:1"])
    thumbnails = np.frombuffer(raw,np.uint8).reshape(len(points),RATIOS[ratio]//2,180,3)
    errors = []
    for (n, part, _), thumb in zip(checks, thumbnails, strict=True):
        with Image.open(still(folder,ratio,n,part=part)) as img:
            check(img.size==(1080,RATIOS[ratio]*3), f"审稿图尺寸错误 {ratio} P{n}")
            ref = img.convert("RGB").resize((180,RATIOS[ratio]//2),Image.Resampling.BOX)
            errors.append(round(float(np.abs(np.asarray(ref,dtype=float)-thumb).mean()),2))
    check(max(errors)<10, f"{ratio} 成片和确认稿差异较大，请复核 {errors}")
    grid = f",scale=252:-2:flags=area,tile=4x{(len(points)+3)//4}:padding=4:color=white"
    run(["-i",movie,"-vf",sel+grid,"-frames:v","1", internal/(ratio+".png")])
    return {"size":size,"frames":int(counts[-1]),"peak_dBFS":float(peaks[-1]),
            "seconds":job["total_frames"]/FPS,"audio_samples":len(samples),
            "sampled_frames":points,"mean_pixel_error":errors,"sha256":sha(movie)}


def player(job):
    body = ['<!doctype html><html lang="en"><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width,initial-scale=1">',
            '<title>Mr.Su | Study in China</title><style>body{max-width:880px;margin:5vh auto;'
            'padding:0 4vw;color:#152143;background:#eef3ff;font:16px/1.55 system-ui}main{display:flex;'
            'gap:22px}section{flex:1;min-width:0}video{display:block;width:100%;border-radius:18px}'
            'a{color:#1d57e4;display:inline-block;padding:8px 14px 8px 0}pre{white-space:pre-wrap;'
            'font:inherit;padding:20px;background:white;border-radius:16px}'
            '@media(max-width:620px){main{display:block}}</style><h1>Mr.Su | Study in China</h1><main>']
    for r in RATIOS:
        body.append(f'<section><video controls playsinline preload="metadata" poster="cover-{r}.png" '
                    f'src="video-{r}.mp4"></video><a href="video-{r}.mp4" download>{r} video</a>'
                    f'<a href="cover-{r}.png">Cover</a>')
        for i in range(1,len(posters(job))+1):
            body.append(f'<a href="poster-{r}-{i:02}.png">Poster {i}</a>')
        if any(page["kind"] == "overview" for page in job["pages"]):
            body.append(f'<a href="overview-{r}.png" download>Program &amp; fees</a>')
        body.append('</section>')
    body.append('</main>')
    for label, text in job["captions"].items():
        body.append(f'<h2>{label.title()} caption</h2><pre>{escape(text)}</pre>')
    return "".join(body)+"</html>"


def render(folder, output):
    from .performance import template
    job = checked(folder,approved=True)
    with fresh(output) as tmp, TemporaryDirectory(dir=tmp) as scratch:
        temp = Path(scratch).resolve()
        public, internal = tmp/"public",tmp/"internal"
        public.mkdir()
        internal.mkdir()
        music(job["total_frames"],temp/"master.wav")
        clips = clips_for(job,temp)
        def production(r):
            dest = public/f"video-{r}.mp4"
            encode(job,folder,r,dest,temp,clips)
            shutil.copyfile(still(folder,r,1),public/f"cover-{r}.png")
            for n in range(1,len(posters(job))+1):
                shutil.copyfile(still(folder,r,n,True),public/f"poster-{r}-{n:02}.png")
            for n, page in enumerate(job["pages"], 1):
                if page["kind"] == "overview":
                    shutil.copyfile(still(folder,r,n),public/f"overview-{r}.png")
            return inspect(job,folder,r,dest,internal)
        with ThreadPoolExecutor(max_workers=2) as pool:
            qc = dict(zip(RATIOS,pool.map(production,RATIOS),strict=True))
        for key,value in job["captions"].items():
            write(public/f"caption-{key}.txt",value)
        write(public/"index.html",player(job))
        write(internal/"qa.json",qc)
        write(internal/"job.json",job)
        write(internal/"sources.json",job["sources"])
        shutil.copyfile(folder/"approval.json",internal/"approval.json")
        template(internal/"performance.csv",job)
        with ZipFile(tmp/"MrSu-post.zip","x",compression=ZIP_STORED) as z:
            for file in sorted(public.iterdir()):
                z.write(file, file.name)
        check(checked(folder,approved=True)==job,"渲染中审稿内容发生变化")
    return output
