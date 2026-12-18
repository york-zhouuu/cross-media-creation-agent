export async function image({$,page,tell,safe,link,file,objectURL,encode,mic}){
  $('heading').textContent=page.record?'回看这张图':'留下你看到的画面';
  $('editor').innerHTML=`
    <div class="row" id="sources">
      <label class="pick">选照片或截图<input id="upload" type="file" accept="image/png,image/jpeg,image/webp"></label>
      <button id="camera">只拍照</button><button id="talk">拍照说一句</button>
    </div>
    <video playsinline autoplay muted id="live" hidden></video>
    <div id="snap" hidden class="row"><button class="primary" id="shutter">按快门</button><button id="leave">关闭相机</button></div>
    <div id="photo" hidden><img alt="原图" id="picture"><div id="boxes"></div></div>
    <div id="parts" hidden><div class="row"><button id="undo">撤销框选</button><button id="whole">保留整张</button></div>
      <label>把点评留在哪里<select id="scope"></select></label>
      <small>拖动框出想留的地方。可以选多处，原图会完整保留。</small></div>
    <details id="meta"><summary>补充出处和拍摄信息（选填）</summary>
      <label>标题<input id="title"></label><label>视频或文章链接<input type="url" id="url"></label>
      <div class="pair"><label>地点<input id="location"></label><label>视频秒数<input type="number" step=".001" min="0" id="videoTime"></label></div>
      <label>拍摄时间<input type="datetime-local" id="captured"></label>
    </details>`;
  let stream,epoch=0,source,blob,captured,start,shutter=null,drag,lastVoice=null;
  const regions=[],previous=page.items?.filter(i=>i.region)||[];
  function stopCamera(){
    epoch++;
    stream?.getTracks().forEach(t=>t.stop());stream=null;
    $('live').srcObject=null;$('live').hidden=$('snap').hidden=true;
    $('camera').disabled=$('talk').disabled=false;
  }
  function draw(draft){
    $('boxes').replaceChildren();
    const entries=[...previous.map(p=>p.region),...regions,...(draft?[draft]:[])];
    entries.forEach((r,i)=>{
      const box=document.createElement('div'),tag=document.createElement('b');
      tag.textContent=i+1;box.append(tag);
      box.className='box'+((i<previous.length?previous[i].id===page.target?.id:i-previous.length===+$('scope').value)?' selected':'');
      Object.assign(box.style,{left:r.x*100+'%',top:r.y*100+'%',width:r.w*100+'%',height:r.h*100+'%'});
      $('boxes').append(box);
    });
  }
  function refresh(){
    const choices=$('scope');choices.replaceChildren();
    if(!regions.length)choices.add(new Option(page.record?.region?'原先选中的区域':'整张图',0));
    else regions.forEach((_,i)=>choices.add(new Option('区域 '+(previous.length+i+1),i)));
    choices.selectedIndex=choices.options.length-1;
    $('undo').disabled=$('whole').disabled=!regions.length;
    $('whole').textContent=page.record?'清除新框选':'保留整张';
    draw();
  }
  $('scope').onchange=()=>draw();
  $('undo').onclick=()=>{regions.pop();refresh()};
  $('whole').onclick=()=>{regions.length=0;refresh()};
  const point=e=>{
    const r=$('photo').getBoundingClientRect();
    const norm=n=>Math.min(1,Math.max(0,n));
    return [norm((e.clientX-r.left)/r.width),norm((e.clientY-r.top)/r.height)];
  };
  const rect=e=>{
    const [x,y]=point(e),[a,b]=drag;
    return {x:Math.min(x,a),y:Math.min(y,b),w:Math.abs(x-a),h:Math.abs(y-b)};
  };
  $('photo').onpointerdown=e=>{drag=point(e);$('photo').setPointerCapture(e.pointerId)};
  $('photo').onpointermove=e=>{if(drag)draw(rect(e))};
  $('photo').onpointercancel=()=>{drag=null;draw()};
  $('photo').onpointerup=e=>{
    if(!drag)return;
    const r=rect(e);drag=null;
    if(r.w>.003&&r.h>.003)regions.push(r);
    refresh();
  };
  async function display(data){
    if(!data||data.size>16777216||!['image/png','image/jpeg','image/webp'].includes(data.type))throw Error('请选择 16 MiB 以内的 PNG、JPEG 或 WebP 图片。');
    const img=$('picture');
    blob=null;img.src=objectURL(data);
    try{await img.decode()}catch{throw Error('无法读取图片，请重选。')}
    blob=data;regions.length=0;refresh();
    $('photo').hidden=$('parts').hidden=false;
  }
  $('upload').onchange=safe(async()=>{
    const f=$('upload').files[0];if(!f)return;
    stopCamera();mic.reset();shutter=null;captured=null;
    $('upload').value='';
    await display(f);source='screenshot';
    tell('可以直接收下整张，也可以在图上框选。');
  });
  async function camera(talk){
    stopCamera();mic.reset();
    const current=epoch;
    $('talk').disabled=$('camera').disabled=true;
    try{
      const s=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false});
      if(current!==epoch){s.getTracks().forEach(t=>t.stop());return}
      stream=s;$('live').hidden=false;$('live').srcObject=s;
      await $('live').play();
      if(epoch!==current)return;
      $('snap').hidden=false;
      if(talk)$('rec').click();else tell('按快门拍下当前画面。');
    }catch{
      if(epoch===current){stopCamera();tell('相机不可用，可以选择已有照片。',true)}
    }
  }
  $('camera').onclick=()=>camera(false);
  $('talk').onclick=()=>camera(true);
  $('leave').onclick=()=>{stopCamera();mic.reset()};
  $('shutter').onclick=safe(async()=>{
    const video=$('live'),c=document.createElement('canvas');
    c.width=video.videoWidth;c.height=video.videoHeight;
    if(!c.width||!stream)throw Error('请等待相机就绪。');
    c.getContext('2d').drawImage(video,0,0);
    captured=new Date().toISOString();
    shutter=start==null?null:Math.round(performance.now()-start);
    stopCamera();
    await display(await new Promise(resolve=>c.toBlob(resolve,'image/jpeg',.94)));
    source='camera';
    tell(start!=null?'已拍下，继续说完再停止录音。':'照片已拍好，可以直接收下。');
  });
  if(page.record){
    $('sources').hidden=true;$('meta').hidden=true;
    const original=page.original;
    await display(await file(original));
    const context=document.createElement('p');
    context.textContent=[original.title,original.location,original.captured_at,
      original.video_ms==null?'':original.video_ms/1000+' 秒'].filter(Boolean).join(' · ');
    $('history').prepend(context);
    if(original.url)link(original.url,'打开出处',$('history'));
    $('save').textContent='保存补充';
  }
  return {
    destroy:stopCamera,
    onTake(take){if(!take){shutter=null;start=null}lastVoice=take},
    onStart(t,append){start=t;if(!append)shutter=null},
    recording(v){if(!v)start=null},
    async payload(){
      if(!blob||stream)throw Error('请先选择照片或按快门。');
      const p={regions,note_index:+$('scope').value};
      if(page.record){
        if(!regions.length&&!lastVoice&&!$('note').value.trim())throw Error('请先添加区域或点评。');
        return p;
      }
      const seconds=$('videoTime').value;
      return {...p,source,title:$('title').value,location:$('location').value,
        captured_at:$('captured').value||captured,url:$('url').value.trim(),
        video_ms:seconds===''?null:Math.round(1000*Number(seconds)),shutter_ms:shutter,
        data:encode(await blob.arrayBuffer()),mime:blob.type};
    }
  };
}
