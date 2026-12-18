export async function words({$,page,tell,safe,call,link,encode}){
  const pdf=page.mode==='pdf',article=page.mode==='article',saved=page.record;
  $('heading').textContent=saved?'回到原文':pdf?'从 PDF 摘一段':article?'留下文章里的话':'写下这一刻';
  $('editor').innerHTML=`
    <section id="external"><label>公众号原文链接<input type="url" id="url" placeholder="https://mp.weixin.qq.com/s/…"></label></section>
    <label>标题（选填）<input id="title" maxlength="180"></label>
    <section id="pdf">
      <div class="row"><label class="pick" id="pick">选择 PDF<input type="file" accept="application/pdf" id="upload"></label>
      <button id="prev">上一页</button><label>第 <input aria-label="页码" type="number" id="page" min="1" value="1" style="width:68px"> 页</label>
      <small id="total"></small><button id="next">下一页</button></div>
      <img id="preview" hidden alt="PDF 原页">
    </section>
    <label><span id="label"></span><textarea rows="6" id="body" maxlength="100000"></textarea></label>
    <div class="row"><button id="mark">留下选中的字</button><small id="where"></small></div>
    <section id="typed"><label>扫描页或提取不准时，可以手动摘录<textarea id="manual" rows="2"></textarea></label>
    <button id="copy">加入手录摘句</button></section>
    <section id="marks"></section>
    <label id="which" hidden>把点评留在哪里<select id="focus"></select></label>`;
  $('pdf').hidden=$('typed').hidden=!pdf;$('external').hidden=!article;
  $('label').textContent=pdf?'本页原文，选中文字后可摘录':article?'粘贴文章原文或摘录':'我的话';
  $('mark').onmousedown=e=>e.preventDefault();
  $('body').readOnly=!!saved||pdf;
  let data,number,count,loading=false,marks=[];
  function render(){
    $('marks').replaceChildren();$('focus').replaceChildren();
    marks.forEach((m,i)=>{
      const snippet=document.createElement('blockquote'),del=document.createElement('button');
      const where=m.page?'第 '+m.page+' 页 · ':'';
      snippet.textContent=where+(m.manual?'手录 · ':'')+m.excerpt;
      del.textContent='移除';del.onclick=()=>{marks.splice(i,1);render()};
      snippet.append(' ',del);$('marks').append(snippet);
      $('focus').add(new Option(where+m.excerpt.slice(0,35),i));
    });
    $('focus').selectedIndex=marks.length-1;
    $('which').hidden=marks.length<2;
    if(!pdf&&!saved)$('body').readOnly=!!marks.length;
  }
  async function show(n){
    if(loading)return;
    if(!Number.isInteger(n)||n<1||(count!=null&&n>count)){$('page').value=number||1;throw Error('请输入有效页码。')}
    if(!saved&&!data)throw Error('请先选一个 PDF。');
    loading=true;
    tell('正在读取原页…');
    try{
      const r=await call('page',{page:n,data});
      $('preview').src='data:image/png;base64,'+r.png;
      $('preview').hidden=false;
      $('body').value=r.text;
      number=r.page;count=r.pages;
      $('page').value=number;$('page').max=count;
      $('total').textContent='共 '+count+' 页';
      $('prev').disabled=n<=1;$('next').disabled=n>=count;
      $('mark').disabled=!r.text.trim();
      $('manual').value='';
      tell(r.text.trim()?'请对照原页检查摘录。':'这一页没有提取到文字，可以看着原页手录。');
    }catch(e){$('page').value=number||1;throw e}
    finally{loading=false}
  }
  $('page').onchange=safe(()=>show(+$('page').value));
  $('next').onclick=safe(()=>show(number+1));
  $('prev').onclick=safe(()=>show(number-1));
  $('upload').onchange=safe(async()=>{
    const f=$('upload').files[0];if(!f||loading)return;
    if(f.size>16777216)throw Error('请选择 16 MiB 以内的 PDF。');
    data=encode(await f.arrayBuffer());$('title').value=f.name;
    marks=[];number=count=null;$('preview').hidden=true;$('body').value='';render();
    await show(1);
  });
  $('mark').onclick=safe(()=>{
    if(loading||pdf&&!number)throw Error('请先打开原页。');
    const el=$('body'),text=el.value;
    const a=el.selectionStart,b=el.selectionEnd;
    if(!text.slice(a,b).trim())throw Error('先选中想留下的文字。');
    marks.push({page:number,start:Array.from(text.slice(0,a)).length,
      end:Array.from(text.slice(0,b)).length,excerpt:text.slice(a,b)});
    render();tell('已选 '+marks.length+' 处，可以继续划选。');
  });
  $('copy').onclick=safe(()=>{
    if(!number||loading||!$('manual').value.trim())throw Error('请先打开原页，写下想摘录的话。');
    marks.push({page:number,manual:true,excerpt:$('manual').value});
    $('manual').value='';render();tell('已标为手动摘录。');
  });
  function highlight(row){
    if(!row.excerpt||row.manual)return;
    const text=Array.from($('body').value);
    if(text.slice(row.start,row.end).join('')!==row.excerpt){
      tell('当前提取文字已变化，请对照原文查看保存的摘录。',true);return;
    }
    $('body').focus({preventScroll:true});
    $('body').setSelectionRange(text.slice(0,row.start).join('').length,text.slice(0,row.end).join('').length);
  }
  if(saved){
    $('title').value=page.original.title||'';$('title').readOnly=true;
    $('pick').hidden=true;$('save').textContent='保存补充';
    if(article){
      $('url').value=page.original.url;$('url').readOnly=true;
      link(page.original.url,'打开公众号原文',$('external'));
    }
    if(pdf)await show(saved.page||1);
    else $('body').value=page.original.text;
    if(saved.excerpt){
      const item=document.createElement('blockquote');
      item.textContent=(saved.page?'第 '+saved.page+' 页 · ':'')+(saved.manual?'手录':'摘录')+'　'+saved.excerpt;
      $('history').prepend(item);highlight(saved);
    }
  }else tell(pdf?'逐页挑选，完整 PDF 会保存在本机。':'可以直接保存全文，也可以划选几句。');
  return {payload(){
    if(loading)throw Error('请等页面加载完成。');
    if(pdf&&$('manual').value.trim())throw Error('请先加入手录摘句或清空手录内容。');
    if(saved&&!marks.length&&!$('note').value.trim()&&$('review').hidden)throw Error('请先选择新的摘录或补充点评。');
    if(pdf&&!saved&&!marks.length)throw Error('请至少摘录一段。');
    const p={marks,note_index:Math.max(0,$('focus').selectedIndex)};
    if(!saved){
      p.title=$('title').value.trim();
      if(pdf)p.data=data;
      else p.text=$('body').value;
      if(article)p.url=$('url').value.trim();
    }
    return p;
  }};
}
