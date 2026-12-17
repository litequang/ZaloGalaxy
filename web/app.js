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
    ['go','run','limit','group','closeScan'].forEach(id=>$(id).disabled=value);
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
    let done = 0;
    while (!stopping && done<count) {
      $('detail').textContent = 'Đang đối chiếu và lấy màn hình '+(done+1)+'/'+count+'…';
      await api('step',{run:id});
      done++;
      await load();
    }
    $('detail').textContent = (stopping?'Đã tạm dừng. ':'Đã xong lượt. ')+'Đã thêm '+done+' màn hình. Kiểm tra ngày, giờ và nội dung trước khi xác nhận.';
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
  $('quality').textContent = !im?'JPG, PNG, WebP · Tối đa 45 MB mỗi ảnh':im.kind==='file'?'Tệp đã nhập từ máy':'Bản xem trước từ màn hình, không dùng làm file in.';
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
