'use strict';
let libraryPage=1, searchVersion=0, searchTimer, importItems=[], importBusy=false;
function fillCategories(select,selected){const before=selected??select.value;select.replaceChildren();if(select.id==='category-filter')select.add(new Option('全部分類',''));(state?.categories||['未分類','ISP知識','機房知識','維運流程']).forEach(c=>select.add(new Option(c,c)));select.value=before;if(select.selectedIndex<0)select.value=select.id==='category-filter'?'':'未分類';}
async function renderKnowledge(){const version=++searchVersion;fillCategories($('#category-filter'));const query=new URLSearchParams({q:$('#knowledge-search').value,category:$('#category-filter').value,page:String(libraryPage)});const data=await api('knowledge?'+query);if(version!==searchVersion)return;$('#knowledge-count').textContent=`全部知識 ${data.total} 篇 · 目前符合 ${data.matched} 篇`;$('#page-info').textContent=`第 ${data.page} / ${data.pages} 頁`;$('#previous-page').disabled=libraryPage<=1;$('#next-page').disabled=libraryPage>=data.pages;const list=$('#knowledge-list');list.replaceChildren();if(!data.items.length)list.append(el('p','沒有符合條件的知識。'));data.items.forEach(d=>{const c=el('article',undefined,'card knowledge-row');c.append(el('span',d.category,'pill'),el('h3',`${d.title} · v${d.version}`),el('p',d.summary),el('p',`${d.updated_by} · ${new Date(d.updated_at).toLocaleString('zh-TW')}`,'meta'));const full=el('details');full.append(el('summary','展開全文與歷史'));full.addEventListener('toggle',()=>{if(!full.open||full.loaded)return;guarded(async()=>{const doc=await api('knowledge/'+d.id);full.loaded=true;full.append(selectable(doc.content,[doc],null),imageStrip(doc.images));(doc.files||[]).forEach(file=>{const link=el('a','下載原始檔：'+file.filename);link.href='files/'+file.token;full.append(link);});doc.revisions.filter(r=>!r.initial).forEach(r=>full.append(revisionItem(r)));});});c.append(full,btn('修改知識',()=>guarded(()=>openEditor(d.id))));list.append(c);});}
$('#knowledge-search').oninput=()=>{clearTimeout(searchTimer);searchVersion++;libraryPage=1;searchTimer=setTimeout(()=>guarded(renderKnowledge),300);};
$('#category-filter').onchange=()=>{libraryPage=1;guarded(renderKnowledge);};
$('#previous-page').onclick=()=>{libraryPage--;guarded(renderKnowledge);};$('#next-page').onclick=()=>{libraryPage++;guarded(renderKnowledge);};
$('#manage-category').onclick=()=>guarded(async()=>{const name=prompt('輸入新的分類名稱（最多 80 字）');if(!name?.trim())return;await api('categories',{name:name.trim()});await refresh();notice('分類已新增。');});
$('#open-import').onclick=()=>{fillCategories($('#import-category'),'未分類');$('#import-dialog').showModal();};$('#close-import').onclick=()=>$('#import-dialog').close();
function readFile(file){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);r.onerror=reject;r.readAsDataURL(file);});}
async function stageFile(item){item.status='解析中';renderImports();try{if(item.file.size>8*1024*1024)throw Error('檔案超過 8 MB');const result=await api('import/preview',{filename:item.file.name,data:await readFile(item.file)});Object.assign(item,result);item.status='待確認';item.category=$('#import-category').value;}catch(e){item.status='失敗';item.error=e.message;}renderImports();}
async function stageFiles(files){if(importBusy)return;const incoming=[...files];if(importItems.length+incoming.length>20){notice('每批最多 20 個檔案，請先移除已完成項目。');return;}importBusy=true;try{for(const file of incoming){const item={file,status:'等待解析'};importItems.push(item);await stageFile(item);}}finally{importBusy=false;renderImports();}}
function renderImports(){const list=$('#import-list');list.replaceChildren();$('#confirm-imports').disabled=importBusy;$('#import-progress').textContent=`共 ${importItems.length} 檔 · 已匯入 ${importItems.filter(i=>i.status==='已匯入').length} · 失敗 ${importItems.filter(i=>i.status==='失敗').length}`;importItems.forEach(item=>{const card=el('section',undefined,'panel');card.append(el('h3',item.file.name),el('p',item.status+(item.error?'：'+item.error:'')));if(item.token&&item.status!=='已匯入'){const title=el('input');title.value=item.title;title.maxLength=200;title.setAttribute('aria-label','匯入標題');title.oninput=()=>item.title=title.value;const cat=el('select');fillCategories(cat,item.category);cat.setAttribute('aria-label','匯入分類');cat.onchange=()=>item.category=cat.value;const content=el('textarea');content.rows=6;content.value=item.content;content.maxLength=100000;content.setAttribute('aria-label','解析內容預覽');content.oninput=()=>item.content=content.value;card.append(title,cat,content);}if(item.status==='失敗')card.append(btn('重試',()=>guarded(async()=>{if(importBusy)return;importBusy=true;try{if(item.token)await confirmItem(item);else await stageFile(item);}finally{importBusy=false;renderImports();}})));card.append(btn('移除此項',()=>{if(importBusy)return;importItems=importItems.filter(i=>i!==item);renderImports();}));list.append(card);});}
async function confirmItem(item){try{const result=await api('import/confirm',{token:item.token,title:item.title,content:item.content,category:item.category,tags:item.title});item.status='已匯入';item.error='';item.id=result.id;}catch(e){item.status='失敗';item.error=e.message;}renderImports();}
$('#confirm-imports').onclick=()=>guarded(async()=>{if(importBusy)return;importBusy=true;try{for(const item of importItems.filter(i=>i.status==='待確認'))await confirmItem(item);await refresh();}finally{importBusy=false;renderImports();}});
$('#import-files').onchange=e=>{guarded(()=>stageFiles(e.target.files));e.target.value='';};
const drop=$('#drop-zone');drop.ondragover=e=>{e.preventDefault();drop.classList.add('dragover');};drop.ondragleave=()=>drop.classList.remove('dragover');drop.ondrop=e=>{e.preventDefault();drop.classList.remove('dragover');guarded(()=>stageFiles(e.dataTransfer.files));};
const mode=new URLSearchParams(location.search).get('mode');if(mode==='embed'||mode==='compact'){document.body.classList.add('embedded');if(mode==='embed'){const nav=$('aside nav');nav.classList.add('embedded-tabs');$('main').prepend(nav);}else document.body.classList.add('compact');}if(new URLSearchParams(location.search).get('theme')==='dark')document.body.classList.add('dark');

// Same-origin shell integration: never trust messages from unrelated windows.
if(new URLSearchParams(location.search).get('shell')==='ditto'){
    document.body.classList.add('ditto-surface');
    $('#welcome h2').textContent='你好！我是 Ditto AI，可以幫你查詢知識與作業流程。';
    $('#welcome p').textContent='回答附上參考來源，也能直接回饋與修正知識。';
    let shellRequest=0;
    window.addEventListener('message',e=>{
        if(e.origin!==location.origin||e.source!==window.parent||e.data?.type!=='ditto-demo')return;
        const action=e.data.action;
        if(!['chat','knowledge','import','records','prompt','new-chat'].includes(action))return;
        const request=++shellRequest;
        guarded(async()=>{
            await appReady;
            if(request!==shellRequest)return;
            if($('#import-dialog').open)$('#import-dialog').close();
            if(action==='new-chat'){$('#new-chat').click();await navigate('chat');return;}
            await navigate(action==='import'?'knowledge':action);
            if(request!==shellRequest)return;
            if(action==='import'){fillCategories($('#import-category'),'未分類');$('#import-dialog').showModal();}
        });
    });
    appReady.then(()=>window.parent.postMessage({type:'ditto-agent-ready'},location.origin));
}
