"""Render exactly the approved free-layout proof, with the existing Daylight music and signoff."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_STORED
import shutil

from . import desk_proof, library, production
from .base import FPS, RATIOS, check, fresh, read, write
from .review import still


def encode(job,folder,ratio,audio,movie):
    # Motion is limited to entry/exit. Hold the actual approved still for reading and QA.
    command=["-filter_complex_threads","2"]
    filters=[]
    pages=job["pages"]
    for i,page in enumerate(pages[:-1]):
        frames=page["end"]-page["start"]
        command.extend(["-framerate",FPS,"-i",still(folder,ratio,i+1)])
        motion=""
        if i:
            # Ease the page up over six frames, well before the text reading hold.
            motion=(",pad=iw:ih+32:0:32:color=0xeff5ff,"
                    "crop=iw:ih-32:0:'32*(1-pow(1-min(n/6,1),3))',"
                    "fade=t=in:s=0:n=5:color=0xeff5ff")
        color="0x2160fb" if i==len(pages)-2 else "0xeff5ff"
        filters.append(f"[{i}:v]scale=in_range=pc:out_range=tv:out_color_matrix=bt709,"
                       f"format=yuv420p,setsar=1,loop=loop={frames-1}:size=1:start=0,"
                       f"setpts=N/({FPS}*TB){motion},fade=t=out:s={frames-6}:n=6:color={color}[p{i}]")
    n=len(pages)-1
    command.extend(["-i",library.brand()[ratio+"_clip"],"-i",audio])
    filters.append(f"[{n}:v]format=yuv420p,setsar=1,setpts=N/({FPS}*TB)[p{n}]")
    filters.append("".join(f"[p{i}]" for i in range(n+1))+f"concat=n={n+1}:v=1:a=0[v]")
    production.run([*command,"-filter_complex",";".join(filters),"-map","[v]","-map",f"{n+1}:a",
                    "-c:v","libx264","-preset","fast","-crf","14","-threads","4","-r",FPS,
                    "-pix_fmt","yuv420p","-colorspace","bt709","-color_primaries","bt709",
                    "-color_trc","bt709","-c:a","aac","-b:a","224k","-ar",production.RATE,
                    "-movflags","+faststart",movie])


def render(folder,proof_id,chosen):
    job=desk_proof.checked(folder,proof_id)
    check(chosen==job["cover"],"选中的封面已经变化，请重新预览。")
    approval=folder/"approval.json"
    record=dict(id=proof_id,cover=chosen,allowSign=job["showName"])
    if not approval.exists():
        write(approval,record)
    check(read(approval)==record,"确认记录与当前分镜不符。")
    output=folder.parent/("delivery-"+folder.name)
    with fresh(output) as tmp, TemporaryDirectory(dir=tmp) as scratch:
        audio=Path(scratch)/"master.wav"
        production.music(job["total_frames"],audio)
        public,internal=tmp/"public",tmp/"internal"
        public.mkdir()
        internal.mkdir()
        def export(r):
            movie=public/f"video-{r}.mp4"
            encode(job,folder,r,audio,movie)
            shutil.copyfile(still(folder,r,1),public/f"cover-{r}.png")
            for i in range(1,len(job["posters"])+1):
                shutil.copyfile(still(folder,r,i,True),public/f"poster-{r}-{i:02}.png")
            return production.inspect(job,folder,r,movie,internal)
        with ThreadPoolExecutor(max_workers=2) as pool:
            qa=dict(zip(RATIOS,pool.map(export,RATIOS),strict=True))
        for label,text in job["captions"].items():
            write(public/f"caption-{label}.txt",text)
        write(internal/"qa.json",qa)
        write(internal/"job.json",job)
        shutil.copyfile(approval,internal/"approval.json")
        with ZipFile(tmp/"MrSu-post.zip","x",compression=ZIP_STORED) as z:
            for file in sorted(public.iterdir()):
                z.write(file,file.name)
        check(desk_proof.checked(folder,proof_id)==job and read(approval)==record,"渲染中审稿内容发生变化。")
    return output
