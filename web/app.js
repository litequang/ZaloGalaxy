'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};
const fmt = day => day ? day.split('-').reverse().join('/') : 'Chưa rõ ngày';
const thumb = name => {
  const im = el('img');
  im.loading = 'lazy';
  im.alt = 'Ảnh lệnh in';
  im.src = 'thumb/' + name;
  return im;
};
let toastTimer;
function show(text) {
  $('toast').textContent = text;
  $('toast').hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').hidden = true, 4200);
}
async function api(endpoint, data) {
  const res = await fetch(endpoint, data ? {
    method:'POST', headers:{'X-Galaxy':'1'},
    body: data instanceof Blob ? data : JSON.stringify(data)
  } : {});
  if (res.status === 403) throw Error('Phiên đã đóng. Mở lại bằng Start.cmd.');
  const out = await res.json();
  if (!res.ok) throw Error(out.error);
  return out;
}
window.addEventListener('unhandledrejection', e => {
  const msg = e.reason.message || 'Không kết nối được ứng dụng.';
  if ($('viewer').open) $('feedback').textContent = msg;
  else show(msg);
});

let skip = 0, review = false, selected = '', rows = [], runs = [], serial = 0;
let running = false, stopping = false;
async function load(reset = false) {
  if (reset) skip = 0;
  const seq = ++serial;
  const params = new URLSearchParams({
    q:$('q').value.trim(), start:$('from').value, end:$('to').value,
    draft:review?'1':'', run:selected, skip
  });
  const data = await api('list?' + params);
  if (seq !== serial) return;
  if (skip && !data.items.length) return load(true);
  rows = data.items;
  runs = data.runs;
  $('all').classList.toggle('active', !review && !selected);
  $('draft').classList.toggle('active', review);
  $('sessions').classList.toggle('active', !!selected);
  $('heading').textContent = review ? 'Cần kiểm tra' : selected ? 'Phiên quét #'+selected : 'Lịch sử lệnh in';
  $('total').textContent = data.total+' mục';
  $('sub').textContent = data.drafts ? '· '+data.drafts+' bản nháp trong kho' : '';
  $('badge').textContent = data.drafts;
  if (data.stats) $('stats').textContent = 'Toàn kho: '+data.stats.files+' ảnh từ tệp · '+
    data.stats.previews+' ảnh xem trước · '+data.stats.missing_day+' mục thiếu ngày · '+
    data.stats.missing_time+' mục thiếu giờ'+
    (data.stats.pending_files?' · '+data.stats.pending_files+' tệp đã lấy đang chờ hoàn tất mốc':'');
  $('empty').hidden = !!rows.length;
  $('emptyTitle').textContent = data.all ? 'Không có mục phù hợp' : 'Thêm lệnh in đầu tiên';
  $('message').textContent = data.all ? 'Thử thay đổi ngày hoặc từ khóa.' :
    'Nhập một nhóm ảnh từ máy hoặc mở phiên quét thử trên điện thoại Android.';
  $('first').textContent = data.all ? 'Xem toàn bộ' : 'Chọn ảnh từ máy';
  $('first').onclick = () => data.all ? resetView() : edit();
  $('grid').replaceChildren();
  let day = null, group;
  rows.forEach((item, i) => {
    if (day !== item.day) {
      day = item.day;
      group = el('div','group');
      $('grid').append(el('strong','date',fmt(day)),group);
    }
    const btn = el('button','card'), photos = el('div','photos'), meta = el('div','row meta');
    item.images.slice(0,2).forEach(img => photos.append(thumb(img.name)));
    if (item.images.length>1) photos.append(el('span','',item.images.length+' ảnh'));
    meta.append(el('strong','',item.at || '—:—'), el('span','',item.sender));
    if (item.images.some(im => im.kind!=='file')) meta.append(el('span','','· Màn hình'));
    if (item.draft) meta.append(el('b','','Cần kiểm tra'));
    btn.append(photos,meta,el('div','note',item.note || 'Chưa có nội dung'));
    btn.onclick = () => edit(i);
    group.append(btn);
  });
  $('back').disabled = !skip;
  $('more').disabled = skip+48>=data.total;
  $('page').textContent = (1+skip/48)+' / '+Math.ceil(data.total/48);
  $('page').parentElement.hidden = data.total<=48;
  const choice = $('run').value;
  $('run').replaceChildren(new Option('Phiên mới',''));
  runs.forEach(r => $('run').add(new Option('#'+r.id+' · '+r.title+' · '+r.total+' màn hình',r.id)));
  $('run').value = choice || (choice==='' && $('panel').hidden && runs.length ? runs[0].id : '');
  refreshRun();
}
function resetView(draft=false, run='') {
  $('q').value = $('from').value = $('to').value = '';
  review = draft; selected = run;
  return load(true);
}
$('reset').onclick = $('all').onclick = () => resetView();
$('draft').onclick = () => resetView(true);
$('from').onchange = () => { $('to').value = $('from').value; load(true); };
$('to').onchange = () => {
  if ($('to').value && $('to').value < $('from').value) $('from').value = $('to').value;
  load(true);
};
let timer;
$('q').oninput = () => {clearTimeout(timer); timer = setTimeout(() => load(true),180);};
function shift(n) {
  const base = $('from').value || rows.find(r=>r.day)?.day;
  const d = base ? new Date(base+'T12:00:00') : new Date();
  d.setDate(d.getDate()+n);
  $('from').value = $('to').value = [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
  load(true);
}
$('prev').onclick = () => shift(-1);
$('next').onclick = () => shift(1);
$('cols').onchange = () => document.documentElement.style.setProperty('--cols',$('cols').value);
$('back').onclick = () => {skip-=48; load(); window.scrollTo(0,0);};
$('more').onclick = () => {skip+=48; load(); window.scrollTo(0,0);};

function refreshRun() {
  const run = runs.find(r=>String(r.id)===$('run').value);
  $('titleBox').hidden = !!run;
  $('only').disabled = !run;
  $('go').textContent = running ? 'Đang quét…' : run?.last ? 'Quét tiếp' : 'Bắt đầu';
  $('anchor').hidden = !run?.photo;
  if (run?.photo) {
    $('checkpoint').src = 'thumb/'+run.photo;
    $('anchor').href = 'media/'+run.photo;
  }
  $('progress').textContent = run?.last ? 'Đã lưu '+run.total+' màn hình · Mốc #'+run.last : 'Chưa có mốc';
}
$('scan').onclick = $('sessions').onclick = () => {
  $('panel').hidden = false;
  $('panel').scrollIntoView({block:'nearest'});
  refreshRun();
};
$('closeScan').onclick = () => $('panel').hidden = true;
$('run').onchange = () => { $('detail').textContent = ''; refreshRun(); };
$('only').onclick = () => resetView(false,$('run').value);
$('device').onclick = async () => {
  $('device').disabled = true;
  $('deviceStatus').textContent = 'Đang kiểm tra…';
  try {
    const run = runs.find(r=>String(r.id)===$('run').value);
    const result = await api('device',{title:run?.title || $('group').value});
    $('deviceStatus').textContent = result.verified ?
      'Đúng tiêu đề và ô chat · '+result.images+' vùng ảnh / '+result.groups+' nhóm ảnh đang thấy' :
      'USB đã kết nối. Nhập tên nhóm để kiểm tra đúng hội thoại.';
  } catch(e) { $('deviceStatus').textContent = e.message; }
  finally { $('device').disabled = running; }
};
let albumChoices = [];
const scanControls = ['go','run','limit','group','closeScan','device','albumInspect','albumSource','albumCount','albumGo',
  'photoInspect','photoSource','photoCount','photoGo','photoAll','photoBulk','photoBulkLimit'];
function albumTitle() {
  return runs.find(r=>String(r.id)===$('run').value)?.title || $('group').value.trim();
}
let photoChoices = [];
$('photoInspect').onclick = async () => {
  $('photoInspect').disabled = true;
  $('photoStatus').textContent = 'Đang đọc điểm bắt đầu và lượt ảnh lấy dở…';
  try {
    const data = await api('photo_sources',{title:albumTitle()});
    photoChoices = data.pending.map(item=>({...item,pending:true}));
    photoChoices.push(...data.sources.map(source=>({source,key:crypto.randomUUID()})));
    $('photoSource').replaceChildren();
    photoChoices.forEach((item,i)=>$('photoSource').add(new Option(
      (item.pending?'Tiếp tục lượt dở · ':'')+(item.source.text || 'Phiên quét hội thoại').replace(/\s+/g,' ').slice(0,100),String(i))));
    $('photoGo').disabled = !photoChoices.length;
    $('photoAll').disabled = !photoChoices.length;
    if (photoChoices[0]?.mode==='walk') $('photoGo').disabled = true;
    if (photoChoices[0]?.count) $('photoCount').value = String(photoChoices[0].count);
    $('photoStatus').textContent = data.pending.length?'Chọn lượt dở để lấy tiếp cùng mã, tránh lưu lại tệp.':
      photoChoices.length?'Chọn điểm bắt đầu. Mỗi ảnh sẽ được lưu riêng cùng chú thích và nhãn thời gian.':'Chưa thấy tin ảnh trong đúng hội thoại.';
  } catch(e) { $('photoStatus').textContent = e.message; }
  finally { $('photoInspect').disabled = false; }
};
$('photoSource').onchange = () => {
  const item = photoChoices[Number($('photoSource').value)];
  $('photoGo').disabled = item?.mode==='walk';
  if (item?.count) $('photoCount').value = String(item.count);
};
let photoPolling = false;
let photoLastCount = -1;
async function photoProgress() {
  if (photoPolling) return;
  photoPolling = true;
  try {
    const status = await api('photo_status',{});
    if (!status.key) return;
    $('photoPause').disabled = !status.running || status.stopping;
    if (status.running) {
      running = true;
      scanControls.forEach(id=>$(id).disabled=true);
      $('pause').disabled = true;
    } else if (photoWasRunning) {
      running = false;
      scanControls.forEach(id=>$(id).disabled=false);
      refreshRun();
      await load();
    }
    if (status.mode==='conversation') bulkKey=status.key;
    if (status.running && status.count!==photoLastCount) await load();
    photoLastCount = status.count;
    photoWasRunning = status.running;
    $('photoStatus').textContent = (status.running?(status.stopping?'Đang chờ ảnh hiện tại xong. ':'Đang lấy ảnh liên tục. '):
      status.error?'Đã dừng do lỗi. ':status.boundary?'Đã tới đầu danh sách đang nạp. ':'Đã tạm dừng. ')+
      'Đã ghi mốc '+status.count+' ảnh'+(status.mode==='conversation'?' / '+status.frames+' màn hình':'')+' · mới '+status.new+' tin · dùng lại '+status.reused+
      (status.pending_files?' · '+status.pending_files+' tệp đã lưu, đang hoàn tất mốc':'')+
      ' · chưa rõ ngày đầy đủ '+status.missing_day+'. '+(status.error || '')+
      (status.boundary?' Chưa xác nhận đã hết lịch sử nhóm.':'');
  } catch(e) { $('photoStatus').textContent = e.message; }
  finally { photoPolling = false; }
}
let photoWasRunning = false;
$('photoAll').onclick = async () => {
  if (running) return;
  const item = photoChoices[Number($('photoSource').value)];
  if (!item) return;
  item.walkKey ||= item.mode==='walk'?item.key:crypto.randomUUID();
  try {
    await api('photo_start',{title:albumTitle(),source:item.source,key:item.walkKey});
    await photoProgress();
  } catch(e) { $('photoStatus').textContent = e.message; }
};
let bulkKey;
$('photoBulk').onclick = async () => {
  if (running) return;
  $('photoBulk').disabled = true;
  try {
    const title=albumTitle();
    const sessions=await api('photo_sessions',{title});
    const selected=photoChoices[Number($('photoSource').value)];
    const pending=sessions.pending.filter(item=>item.scan_mode==='conversation');
    const chosen=pending.find(item=>item.key===(selected?.scan_mode==='conversation'?selected.key:bulkKey));
    if (pending.length>1 && !chosen) throw new Error('Có nhiều phiên hội thoại dở. Bấm Đọc điểm bắt đầu và chọn phiên cần nối.');
    bulkKey=chosen?.key || pending[0]?.key || bulkKey || crypto.randomUUID();
    const limit=$('photoBulkLimit').value;
    await api('photo_start',{title,source:{kind:'conversation'},key:bulkKey,mode:'conversation',max_steps:limit==='all'?null:Number(limit)});
    await photoProgress();
  } catch(e) { $('photoStatus').textContent = e.message; }
  finally { $('photoBulk').disabled=running; }
};
$('photoPause').onclick = async () => {
  try { await api('photo_pause',{}); await photoProgress(); }
  catch(e) { $('photoStatus').textContent = e.message; }
};
setInterval(photoProgress,2500);
photoProgress();
$('photoGo').onclick = async () => {
  if (running) return;
  const item = photoChoices[Number($('photoSource').value)];
  if (!item) return;
  const count = Number($('photoCount').value);
  if (![1,3,10].includes(count)) return;
  if (item.count && item.count!==count) {
    $('photoStatus').textContent = 'Giữ giới hạn của lượt đang dở để thử lại cùng mã.'; return;
  }
  item.count = count;
  running = true;
  scanControls.forEach(id=>$(id).disabled=true);
  $('pause').disabled = true;
  $('photoStatus').textContent = 'Đang lấy tối đa '+count+' ảnh. Giữ điện thoại yên; lượt thử lưu xong trước khi dừng.';
  try {
    const result = await api('photos',{title:albumTitle(),source:item.source,count,key:item.key});
    $('photoStatus').textContent = (result.reused?'Đã có: ':'Đã lưu ')+result.count+' ảnh riêng biệt, kèm chú thích và thời gian đọc được. '+
      (result.loaded_boundary?'Đã tới đầu danh sách ảnh đang nạp; chưa xác nhận hết lịch sử. ':'')+
      'Tin chữ rời sẽ được ghép sau. Ngày còn thiếu được giữ ở dạng cần kiểm tra.';
    await resetView();
  } catch(e) {
    $('photoStatus').textContent = 'Đã dừng. '+e.message+' Bấm lại cùng lượt để phục hồi, không tạo mã mới.';
  } finally {
    running = false;
    scanControls.forEach(id=>$(id).disabled=false);
    refreshRun();
  }
};
$('albumInspect').onclick = async () => {
  $('albumInspect').disabled = true;
  $('albumStatus').textContent = 'Đang đọc tin trong đúng nhóm…';
  try {
    const data = await api('album_sources',{title:albumTitle()});
    albumChoices = data.pending.map(item=>({...item,pending:true}));
    albumChoices.push(...data.sources.map(source=>({source,key:crypto.randomUUID()})));
    $('albumSource').replaceChildren();
    albumChoices.forEach((item,index)=>$('albumSource').add(new Option(
      (item.pending?'Tiếp tục mẫu lấy dở · ':'')+item.source.text.replace(/\s+/g,' ').slice(0,100),String(index))));
    $('albumGo').disabled = !albumChoices.length;
    if (albumChoices[0]?.count) $('albumCount').value = albumChoices[0].count;
    $('albumStatus').textContent = data.pending.length?'Chọn mẫu đang lấy dở để tiếp tục cùng lượt.':
      albumChoices.length?'Chọn đúng tin và xác nhận số ảnh trước khi lấy.':'Chưa thấy tin ảnh đọc được.';
  } catch(e) { $('albumStatus').textContent = e.message; }
  finally { $('albumInspect').disabled = false; }
};
$('albumSource').onchange = () => {
  const item = albumChoices[Number($('albumSource').value)];
  if (item?.count) $('albumCount').value = item.count;
};
$('albumGo').onclick = async () => {
  if (running) return;
  const item = albumChoices[Number($('albumSource').value)];
  if (!item) return;
  const count = Number($('albumCount').value);
  if (!Number.isInteger(count) || count<2 || count>10) {
    $('albumStatus').textContent = 'Xác nhận số ảnh từ 2 đến 10 cho lượt thử nhỏ.'; return;
  }
  running = true;
  scanControls.forEach(id=>$(id).disabled=true);
  $('pause').disabled = true;
  $('albumStatus').textContent = 'Đang đối chiếu và lưu '+count+' ảnh. Giữ nguyên điện thoại; lượt thử hoàn tất cả tin trước khi dừng.';
  try {
    const result = await api('album',{title:albumTitle(),source:item.source,count,key:item.key});
    $('albumStatus').textContent = (result.reused?'Đã có trong kho: ':'Đã lưu ')+result.count+' ảnh trong lệnh #'+result.id+
      '. Kiểm tra tin liên quan và ngày giờ trước khi xác nhận.';
    await resetView();
  } catch(e) {
    $('albumStatus').textContent = 'Đã dừng. '+e.message+' Giữ mẫu và số ảnh để bấm lại cùng lượt.';
  } finally {
    running = false;
    scanControls.forEach(id=>$(id).disabled=false);
    refreshRun();
  }
};
$('pause').onclick = () => {
  stopping = true;
  $('detail').textContent = 'Đang chờ lưu xong màn hình hiện tại…';
};
$('go').onclick = async () => {
  if (running) return;
  running = true;
  stopping = false;
  const count = Number($('limit').value);
  const lock = value => {
    scanControls.forEach(id=>$(id).disabled=value);
    $('pause').disabled=!value;
  };
  lock(true);
  try {
    let id = $('run').value;
    if (!id) {
      const created = await api('run',{title:$('group').value});
      id = String(created.id);
      $('run').add(new Option('#'+id,id));
      $('run').value = id;
    }
    await resetView(false,id);
    let done = 0, added = 0, reused = 0;
    while (!stopping && done<count) {
      $('detail').textContent = 'Đang đối chiếu và lấy màn hình '+(done+1)+'/'+count+'…';
      const result = await api('step',{run:id});
      added += result.count;
      reused += result.reused || 0;
      done++;
      await load();
    }
    $('detail').textContent = (stopping?'Đã tạm dừng. ':'Đã xong lượt. ')+'Đã thêm '+done+' màn hình, '+
      added+' bản nháp mới; '+reused+' lần thấy lại ảnh được đối chiếu với mốc trước. Kiểm tra ngày, giờ và nội dung trước khi xác nhận.';
  } catch(e) {
    $('detail').textContent = 'Đã dừng. '+e.message+' Mốc đã lưu vẫn được giữ. Khi nối lại, chọn đúng phiên và bấm Quét tiếp.';
    await load();
  } finally {
    running = false;
    lock(false);
    refreshRun();
  }
};

let current, pos, index, zoom, dirty, uploading = false;
const fields = ['day','at','sender','note'];
function edit(i=-1) {
  current = i<0 ? {day:$('from').value,images:[]} : structuredClone(rows[i]);
  pos = i; index = 0; dirty = false;
  fields.forEach(k=>$(k).value=current[k] || '');
  $('verify').checked = !!current.draft;
  $('editTitle').textContent = i<0?'Nhập một lệnh':'Lệnh #'+current.id;
  $('source').hidden = !current.frame;
  $('context').hidden = true;
  $('feedback').textContent = '';
  $('files').value = '';
  $('evidence').replaceChildren();
  const evidence = current.evidence || [];
  $('evidence').hidden = !evidence.length;
  if (evidence.length) $('evidence').append(el('strong','','Tin nhắn liên quan · cần đối chiếu'));
  const labels = {before:'Trước ảnh',after:'Sau ảnh',caption:'Cùng ô ảnh',nearby:'Gần ảnh'};
  evidence.forEach(source => {
    $('evidence').append(el('p','',(source.frame?'Mốc #'+source.frame:'Tin mẫu đã đối chiếu')+
      (source.uncertain?' · Cần kiểm tra nội dung liên quan':'')));
    (source.candidates || []).forEach(candidate => {
      const block = el('div');
      block.append(el('small','',labels[candidate.relation]),el('p','',candidate.text));
      const use = el('button','','Thêm vào nội dung');
      use.onclick = () => {
        $('note').value = [$('note').value,candidate.text].filter(Boolean).join('\n');
        dirty = true;
      };
      block.append(use);
      $('evidence').append(block);
    });
  });
  paint();
  if (!$('viewer').open) $('viewer').showModal();
  document.querySelector('aside').scrollTop=0;
}
function paint() {
  $('strip').replaceChildren();
  current.images.forEach((im,i)=>{
    const b = el('button',index===i?'chosen':'');
    b.append(thumb(im.name));
    b.onclick = () => {index=i;paint();};
    $('strip').append(b);
  });
  const im = current.images[index];
  $('prompt').hidden = !!im;
  $('large').hidden = $('download').hidden = !im;
  ['remove','copyImage','zoomIn','fit','zoomOut'].forEach(id=>$(id).disabled=!im);
  if (im) {
    $('large').src = $('download').href = 'media/'+im.name;
    $('download').download = im.name;
  }
  $('quality').textContent = !im?'JPG, PNG, WebP · Tối đa 45 MB mỗi ảnh':im.source==='zalo-save'?
    'Tệp lưu từ Zalo · '+im.width+' × '+im.height+' px · '+im.bytes.toLocaleString()+' byte'+
    (im.quality==='hd-requested'?' · Đã yêu cầu HD':''):
    im.kind==='file'?'Tệp đã nhập từ máy':'Bản xem trước từ màn hình, không dùng làm file in.';
  $('messageTime').textContent = im?.message?
    'Nhãn thời gian từ Zalo: '+(im.message.subtitle || 'Chưa đọc được')+
    (im.message.day?' · Ngày '+(im.message.date_source?.includes('backtracked')?'quy đổi ':'')+im.message.day:' · Chưa rõ ngày đầy đủ')+
    (im.message.note?' · Có chú thích kèm ảnh':' · Chờ ghép tin chữ rời'):'';
  $('idx').textContent = (im?index+1:0)+' / '+current.images.length;
  $('left').disabled = index===0 && pos<=0;
  $('right').disabled = index>=current.images.length-1 && (pos<0 || pos>=rows.length-1);
  scale(1);
}
function scale(n) {
  zoom = Math.min(6,Math.max(1,n));
  const im = $('large');
  im.style.maxWidth = im.style.maxHeight = zoom*100+'%';
  im.style.width = zoom>1?zoom*100+'%':'auto';
  im.style.height = zoom>1?zoom*100+'%':'auto';
  im.style.placeSelf = zoom>1?'start':'center';
}
$('canvas').onwheel = e => {
  if (!current.images.length) return;
  e.preventDefault();
  scale(zoom*(e.deltaY<0?1.2:1/1.2));
};
$('zoomIn').onclick = () => scale(zoom*1.4);
$('zoomOut').onclick = () => scale(zoom/1.4);
$('fit').onclick = () => scale(1);
function leave() {
  return !uploading && (!dirty || confirm('Bỏ các thay đổi chưa lưu?'));
}
function move(n) {
  if (current.images[index+n]) { index+=n; paint(); }
  else if (pos>=0 && rows[pos+n] && leave()) edit(pos+n);
}
$('left').onclick = () => move(-1);
$('right').onclick = () => move(1);
$('viewer').onkeydown = e => {
  if (['INPUT','TEXTAREA'].includes(e.target.tagName)) return;
  if (e.key==='ArrowLeft' || e.key==='ArrowRight') {
    e.preventDefault(); move(e.key==='ArrowLeft'?-1:1);
  }
};
$('viewer').oninput = () => dirty=true;
$('viewer').oncancel = e => { if (!leave()) e.preventDefault(); };
$('close').onclick = () => {if (leave()) $('viewer').close();};
$('add').onclick = () => edit();
$('pick').onclick = () => $('files').click();
$('files').onchange = async () => {
  uploading = $('save').disabled = $('pick').disabled = true;
  try {
    for (const f of $('files').files) {
      $('feedback').textContent = 'Đang nhập '+f.name;
      current.images.push(await api('upload',f));
      index = current.images.length-1;
      dirty = true;
      paint();
    }
    $('feedback').textContent = '';
  } finally {
    uploading = $('save').disabled = $('pick').disabled = false;
    $('files').value = '';
  }
};
$('remove').onclick = () => {
  current.images.splice(index,1);
  index = Math.max(0,index-1);
  dirty = true;
  paint();
};
$('save').onclick = async () => {
  if (!$('day').value && !$('verify').checked) {
    $('feedback').textContent = 'Chọn ngày gửi hoặc đánh dấu Cần kiểm tra lại.'; return;
  }
  fields.forEach(k=>current[k]=$(k).value);
  current.draft = $('verify').checked;
  $('save').disabled = true;
  try {
    const saved = await api('save',current);
    $('viewer').close();
    show('Đã lưu lệnh #'+saved.id);
    if (!current.id) await resetView();
    else await load();
  } finally { $('save').disabled = false; }
};
$('source').onclick = async () => {
  if (!$('context').hidden) { $('context').hidden = true; return; }
  const frame = current.frame;
  const near = await api('context?frame='+frame);
  if (current.frame!==frame) return;
  $('context').replaceChildren();
  for (const r of near) {
    const link = el('a');
    link.href='media/'+r.photo; link.target='_blank'; link.rel='noreferrer';
    const img = el('img'); img.src=link.href; link.append(img);
    $('context').append(el('strong','',r.id===frame?'Màn hình nguồn':r.id>frame?'Đoạn cũ hơn':'Đoạn mới hơn'),link,el('p','',r.texts.join('\n')));
  }
  $('context').hidden = false;
  $('context').scrollIntoView({block:'start'});
};
$('copy').onclick = async () => {
  await navigator.clipboard.writeText($('note').value);
  $('feedback').textContent = 'Đã chép nội dung.';
};
$('copyImage').onclick = async () => {
  const im = $('large');
  await im.decode();
  const canvas = el('canvas');
  canvas.width = im.naturalWidth; canvas.height = im.naturalHeight;
  canvas.getContext('2d').drawImage(im,0,0);
  const blob = await new Promise(resolve=>canvas.toBlob(resolve));
  await navigator.clipboard.write([new ClipboardItem({'image/png':blob})]);
  $('feedback').textContent = 'Đã chép ảnh.';
};
load();
