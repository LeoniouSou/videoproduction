"use strict";
// Audio stays in memory and is sent once, on Stop. The operator submits the edited text separately.
let recording = false;
function dictation(target) {
  const strip=tag("div","","voice"), recorderButton=btn("",begin,"speak"),
        status=tag("span","","voice-status"), cancel=btn("取消",discard,"bare"),
        retry=btn("重新识别",upload,"bare"), file=tag("input"),
        pickFile=btn("导入录音",()=>file.click(),"bare");
  file.type="file";
  file.accept=".webm,.wav,.ogg,.mp3,.aac,.flac";
  file.hidden=cancel.hidden=retry.hidden=true;
  let rec, parts=[], timer, clip, start, busyVoice=false, meter, request=0;
  function label(text, iconName="mic"){
    recorderButton.replaceChildren(icon(iconName),document.createTextNode(text));
  }
  label(state.voice?"语音输入":"语音未配置");
  recorderButton.disabled=pickFile.disabled=!state.voice;
  status.textContent=state.voice?"录音交千问识别，校对后再发送":"需配置 DASHSCOPE_API_KEY";
  strip.append(recorderButton,pickFile,cancel,retry,status,file);
  function guard(value) {
    recording=value;
    document.querySelectorAll("button, input[type=checkbox], a[data-action]").forEach(b=>{
      if(strip.contains(b))return;
      if(value&&!b.disabled) {b.dataset.voiceLock="1";b.disabled=true;}
      else if(!value&&b.dataset.voiceLock){b.disabled=false;delete b.dataset.voiceLock;}
    });
  }
  function release() {
    clearInterval(timer);
    if(rec)rec.stream.getTracks().forEach(t=>t.stop());
    rec=null;
    if(meter)meter.remove();
    strip.classList.remove("live");
    cancel.hidden=true;
    pickFile.hidden=false;
    recorderButton.disabled=false;
    label("语音输入");
    guard(false);
  }
  function discard(){
    request++;
    if(rec){
      rec.onstop=rec.ondataavailable=rec.onerror=null;
      if(rec.state==="recording")rec.stop();
    }
    release();
    parts=[];
    clip=null;
    status.textContent="已取消，本段未发送。";
  }
  async function upload(){
    if(!clip||busyVoice)return;
    retry.hidden=true;
    if(!clip.size||clip.size>7000000){status.textContent="请提供 7 MB 以内的有效录音。";clip=null;return;}
    busyVoice=true;
    guard(true);
    recorderButton.disabled=pickFile.disabled=true;
    status.textContent="千问正在识别…";
    try {
      const response=await fetch("/transcribe",{method:"POST",
        headers:{"X-Desk":token,"Content-Type":clip.type.split(";")[0]},body:clip});
      const result=await response.json();
      if(!response.ok||!result.text)throw new Error(result.error||"未能识别，请重试。");
      const value=target.value+(target.value?"\n":"")+result.text;
      if(value.length>target.maxLength) {
        const extra=tag("textarea");
        extra.readOnly=true;
        extra.setAttribute("aria-label","超出长度的识别结果");
        extra.value=result.text;
        strip.after(extra);
        status.textContent="超过可输入长度，识别结果另列在下面，请精简。";
      }else{
        target.value=value;
        target.dispatchEvent(new Event("input"));
        target.focus();
        target.setSelectionRange(value.length,value.length);
        status.textContent="已识别 · 请核对校名、金额和专业后发送";
      }
      clip=null;
    }catch(e){
      status.textContent=e.name==="Error"?e.message:"识别中断，可重试或继续打字。";
      retry.hidden=false;
    }finally{
      busyVoice=false;
      guard(false);
      pickFile.disabled=recorderButton.disabled=false;
    }
  }
  async function begin(){
    if(rec?.state==="recording"){recorderButton.disabled=true;rec.stop();return;}
    if(recording||busyVoice)return;
    if(!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder){
      status.textContent="当前浏览器不支持麦克风，请用 Chrome 或 Edge 打开，或导入录音。";return;
    }
    retry.hidden=true;
    const mime=["audio/webm;codecs=opus","audio/ogg;codecs=opus","audio/webm"].find(t=>MediaRecorder.isTypeSupported(t));
    if(!mime){status.textContent="请使用 Chrome 或 Edge 录音，或导入音频。";return;}
    guard(true);
    status.textContent="请允许浏览器访问麦克风…";
    pickFile.hidden=true;
    cancel.hidden=false;
    recorderButton.disabled=true;
    let stream;
    const current=++request;
    try{
      stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
      if(current!==request||!strip.isConnected){stream.getTracks().forEach(t=>t.stop());return;}
      rec=new MediaRecorder(stream,{mimeType:mime,audioBitsPerSecond:64000});
      parts=[];
      rec.ondataavailable=e=>{if(e.data.size)parts.push(e.data);};
      rec.onerror=()=>{discard();status.textContent="麦克风中断，请重新录音。";};
      rec.onstop=()=>{
        if(current!==request)return;
        release();
        clip=new Blob(parts,{type:mime.split(";")[0]});
        upload();
        parts=[];
      };
      rec.start();
      start=Date.now();
      strip.classList.add("live");
      label("结束并识别","stop");
      recorderButton.disabled=false;
      meter=tag("span","","meter");
      for(let i=0;i<7;i++)meter.append(tag("i"));
      recorderButton.after(meter);
      const tick=()=>{
        const sec=Math.floor((Date.now()-start)/1000);
        status.textContent="录音中　"+String(Math.floor(sec/60)).padStart(2,"0")+":"+String(sec%60).padStart(2,"0")+" / 04:30";
        if(sec>=270&&rec.state==="recording")rec.stop();
      };
      tick();timer=setInterval(tick,500);
    }catch(e){
      if(stream)stream.getTracks().forEach(t=>t.stop());
      if(current!==request)return;
      release();
      status.textContent=e.name==="NotAllowedError"?"请在浏览器的站点设置中允许麦克风，或导入录音。":"没有可用麦克风。请改用 Chrome、Edge 或导入录音。";
    }
  }
  file.onchange=()=>{
    const f=file.files[0];
    if(!f)return;
    file.value="";
    const type=({webm:"webm",wav:"wav",ogg:"ogg",mp3:"mpeg",flac:"flac",aac:"aac"})[f.name.split(".").pop().toLowerCase()];
    if(!type){status.textContent="支持 WebM、WAV、OGG、MP3、FLAC、AAC。";return;}
    clip=new Blob([f],{type:"audio/"+type});
    upload();
  };
  status.setAttribute("role","status");
  return strip;
}
