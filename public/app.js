
const S = {user:null, cities:{}, cur:{}, cats:{}, set:{}, tab:'home', sub:{}, kind:'products', arg:null,
  filters:{q:'', country:'India', city:'', category:'', sort:'', min:'', max:''}};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = (v, cur) => new Intl.NumberFormat(cur === 'INR' ? 'en-IN' : 'id-ID', {style:'currency', currency:cur, maximumFractionDigits:0}).format(v);
const when = t => new Date(t * 1000).toLocaleDateString();
const ICON = {products:'\u{1F6CD}️', services:'\u{1F6E0}️', tasks:'\u{1F4CB}'};
const CATICON = {Fashion:'\u{1F457}','Home & Living':'\u{1F3E0}','Food & Drink':'☕',Electronics:'\u{1F4F1}',Beauty:'\u{1F484}',Cleaning:'\u{1F9F9}',Repair:'\u{1F527}',Delivery:'\u{1F69A}',Tutoring:'\u{1F4DA}','Skilled Work':'\u{1F477}',Wellness:'\u{1F486}',Errands:'\u{1F6B6}',Assembly:'\u{1FA91}',Moving:'\u{1F4E6}'};
const stars = r => r ? '<span class="stars">' + '★'.repeat(Math.round(r)) + '☆'.repeat(5 - Math.round(r)) + '</span>' : '';
const one = k => ({products:'product', services:'service', tasks:'task'}[k]);
const sub = (key, def) => S.sub[key] || def;
const cap = s => s[0].toUpperCase() + s.slice(1);
const label = s => cap(String(s).replace('_', ' '));

function toast(m){const t=$('#toast');t.textContent=m;t.style.display='block';clearTimeout(toast.h);toast.h=setTimeout(()=>t.style.display='none',2800)}
async function api(method, path, body){
  if (!window.GOCART_USE_BACKEND) return Local.request(method, path, body);

  const h = {'Content-Type':'application/json'};
  const tok = localStorage.getItem('mp_token'); if (tok) h.Authorization = 'Bearer ' + tok;
  const r = await fetch(path, {method, headers:h, body: body ? JSON.stringify(body) : undefined});
  const j = await r.json();
  if (!r.ok) { if (r.status === 401 && S.user) { S.user = null; localStorage.removeItem('mp_token'); } throw new Error(j.error || 'Request failed'); }
  return j;
}
const act = async (fn, ok) => { try { await fn(); if (ok) toast(ok); await render(); } catch(e){ toast(e.message); } };
const go = (tab, arg) => { S.tab = tab; S.arg = arg ?? null; syncRoute(); return render().then(() => {window.scrollTo({top:0,behavior:'instant'}); $('#app').focus({preventScroll:true});}); };
const needLogin = () => { if (S.user) return false; toast('Please log in first'); go('auth'); return true; };

function modal(title, fields, submitLabel, onSubmit, intro){
  const m = document.createElement('div'); m.className = 'modal'; m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-label',title);
  m.innerHTML = `<form class="box"><h3>${esc(title)}</h3>${intro ? `<p class="mute">${intro}</p>` : ''}` + fields.map(f => {
    const id = 'f_' + f.name;
    let inp;
    if (f.type === 'select') inp = `<select id="${id}">${f.options.map(o => `<option value="${esc(o[0])}" ${o[0]==f.value?'selected':''}>${esc(o[1])}</option>`).join('')}</select>`;
    else if (f.type === 'textarea') inp = `<textarea id="${id}" rows="3">${esc(f.value||'')}</textarea>`;
    else inp = `<input id="${id}" type="${f.type||'text'}" value="${esc(f.value??'')}" ${f.min!=null?`min="${f.min}"`:''}>`;
    return `<label for="${id}">${esc(f.label)}</label>${inp}`;
  }).join('') + `<div class="row" style="margin-top:14px"><button class="p">${esc(submitLabel)}</button><button type="button" id="cx">Cancel</button></div></form>`;
  document.body.appendChild(m); const previousFocus=document.activeElement; const close=()=>{m.remove();previousFocus?.focus()}; m.addEventListener('keydown',e=>{if(e.key==='Escape')close();if(e.key==='Tab'){const f=[...m.querySelectorAll('input,select,textarea,button')];if(e.shiftKey&&document.activeElement===f[0]){e.preventDefault();f.at(-1).focus()}else if(!e.shiftKey&&document.activeElement===f.at(-1)){e.preventDefault();f[0].focus()}}}); requestAnimationFrame(()=>m.querySelector('input,select,textarea,button')?.focus());
  m.querySelector('#cx').onclick = close;
  m.onclick = e => { if (e.target === m) m.remove(); };
  m.querySelector('form').onsubmit = async e => {
    e.preventDefault();
    const v = {}; fields.forEach(f => v[f.name] = m.querySelector('#f_' + f.name).value);
    try { await onSubmit(v); m.remove(); await render(); } catch(err){ toast(err.message); }
  };
  const c = m.querySelector('#f_country'), city = m.querySelector('#f_city');
  if (c && city) { const fill = () => { const cur = city.value; city.innerHTML = S.cities[c.value].map(x => `<option ${x==cur?'selected':''}>${x}</option>`).join(''); }; c.onchange = fill; fill(); }
}
const locFields = (d={}) => [
  {name:'country', label:'Country', type:'select', value:d.country || S.user.country, options:Object.keys(S.cities).map(c => [c, c + ' (' + S.cur[c] + ')'])},
  {name:'city', label:'City', type:'select', value:d.city || S.user.city, options:S.cities[d.country || S.user.country].map(c => [c, c])}];
const subnav = (key, items, def) => `<div class="seg sub" style="margin-bottom:14px">${items.map(i => `<button data-act="sub" data-key="${key}" data-v="${i[0]}" class="${sub(key,def)===i[0]?'on':''}">${i[1]}</button>`).join('')}</div>`;

/* ------------------------------------------------ shared cards */
function itemCard(it, kind){
  const u = S.user, mine = u && it.owner_id === u.id, buyer = !u || u.mode === 'buyer';
  let btn = '';
  if (!mine) {
    if (kind === 'products') btn = `<button class="p sm" data-act="buy" data-id="${it.id}" ${buyer?'':'disabled title="Switch to Buyer/Client mode"'}>${it.stock>0?'Buy now':'Sold out'}</button>`.replace('class="p sm"', it.stock>0?'class="p sm"':'class="sm" disabled');
    if (kind === 'services') btn = `<button class="p sm" data-act="book" data-id="${it.id}" ${buyer?'':'disabled title="Switch to Buyer/Client mode"'}>Request booking</button>`;
    if (kind === 'tasks' && it.status === 'open') btn = `<button class="p sm" data-act="offer" data-id="${it.id}" ${(u && buyer)?'disabled title="Switch to Seller/Helper mode"':''}>Make offer</button>`;
  }
  const own = kind === 'tasks' ? esc(it.owner_name) : `<span class="link" data-act="store" data-id="${it.owner_id}">${esc(it.owner_name)}</span>`;
  return `<div class="card item"><div class="pimg" data-act="open" data-kind="${kind}" data-id="${it.id}">${CATICON[it.category] || ICON[kind]}
      ${it.featured ? '<span class="tag">Featured</span>' : ''}
      ${kind !== 'tasks' || true ? `<button class="heart ${it.fav?'on':''}" data-act="fav" data-kind="${kind}" data-id="${it.id}" title="Save to favorites">${it.fav?'♥':'♡'}</button>` : ''}</div>
    <div class="pbody"><div class="row"><h3 style="flex:1" data-act="open" data-kind="${kind}" data-id="${it.id}">${esc(it.title)}</h3>${kind==='tasks'?`<span class="badge ${it.status}">${it.status}</span>`:''}</div>
      <div class="mute">${esc(it.category || '')}${it.rating ? ` &middot; ${stars(it.rating)} <span>(${it.reviews})</span>` : ''}</div>
      <div class="price">${money(it.price, it.currency)}${kind==='tasks'?' budget':''}</div>
      <div class="mute">${own} &middot; ${esc(it.city)}, ${esc(it.country)}</div>
      <div class="row" style="margin-top:6px">${btn}${mine?'<span class="badge">yours</span>':''}</div></div></div>`;
}
const grid = (items, kind) => items.length ? '<div class="grid">' + items.map(i => itemCard(i, i.kind || kind)).join('') + '</div>' : '<div class="empty">Nothing here yet.</div>';

function timeline(o){
  if (o.status === 'cancelled') return '<span class="badge cancelled">cancelled</span>';
  const seen = new Set(o.events.map(e => e.status));
  return '<div class="tl">' + ['placed','confirmed','shipped','delivered'].map(s => `<div class="st ${seen.has(s)?'done':''}">${cap(s)}</div>`).join('') + '</div>';
}

function reportModal(type='other', id=''){
  modal('Report a problem', [
    {name:'ref_type', label:'About', type:'select', value:type, options:[['product','Product'],['service','Service'],['task','Task'],['booking','Booking'],['order','Order'],['other','Other']]},
    {name:'ref_id', label:'Listing / booking / order ID (optional)', type:'number', value:id},
    {name:'reason', label:'Reason', type:'select', options:['Item not as described','Not delivered / no show','Poor quality','Payment issue','Fraud or abuse','Other'].map(x => [x, x])},
    {name:'details', label:'What happened?', type:'textarea'}], 'Submit report',
    v => api('POST', '/api/disputes', v).then(() => toast('Report submitted. Our team will review it.')));
}
function listingModal(kind, d){
  const f = [{name:'title', label:'Title', value:d && d.title},
    {name:'category', label:'Category', type:'select', value:d && d.category, options:S.cats[kind].map(c => [c, c])},
    {name:'description', label:'Description', type:'textarea', value:d && d.description},
    {name:'price', label:kind==='tasks' ? 'Budget' : 'Price (in the country currency)', type:'number', min:0, value:d && d.price}];
  if (kind === 'products') f.push({name:'stock', label:'Stock', type:'number', min:0, value:d ? d.stock : 1}, {name:'image',label:'Catalogue photography',type:'select',value:d?.image||'shirt',options:[...new Set([d?.image,'saree','bottle','tea','tote','shirt','coffee','basket','spices','headphones','sneakers','chair','serum','watch','camera','lamp','skincare','dress','shoes','ceramic','sunglasses'].filter(Boolean))].map(x=>[x,x.startsWith('catalogue/')?'Current product photography':cap(x)])}, {name:'variants',label:'Sizes / options (comma separated)',value:d?.variants?.join(', ')||'Standard'});
  modal((d ? 'Edit ' : 'New ') + one(kind), [...f, ...locFields(d || {})], d ? 'Save' : 'Publish',
    v => d ? api('PUT', `/api/${kind}/${d.id}`, v) : api('POST', `/api/${kind}`, v));
}

/* ------------------------------------------------ home */
async function viewHome(){
  const k = S.kind, F = S.filters;
  const qs = new URLSearchParams(Object.entries(F).filter(e => e[1])).toString();
  const [ads, rec, list] = await Promise.all([api('GET','/api/ads'), api('GET','/api/recommendations' + (S.user ? '' : '?country=' + (F.country||''))), api('GET', `/api/${k}?${qs}`)]);
  const items = list.items;
  const filtered = Object.values(F).some(Boolean);
  let h = `<div class="hero"><div class="news"><b>NEWS</b> Live in India and Indonesia</div>
    <h1>Buy products. Book services. Get tasks done.</h1>
    <small>One account, two roles</small><div class="big">Buyer or seller, switch anytime</div>
    <button class="dark" data-act="scrolllist">BROWSE LISTINGS</button><div class="art">\u{1F6D2}</div></div>
  <div class="promos">${ads.items.map((a, i) => `<div class="pc c${i%4}" data-act="adgo" data-kind="${a.link_kind}"><div><b>${esc(a.title)}</b><span>${esc(a.text)}</span></div><em>${esc(a.emoji)}</em></div>`).join('')}</div>`;
  if (!filtered && rec.items.length) h += `<h2>${rec.personal ? 'Recommended for you' : 'Popular picks'}</h2>${grid(rec.items.slice(0,4))}`;
  h += `<div class="center" id="list" style="margin-top:26px"><div class="seg">${['products','services','tasks'].map(x => `<button data-act="kind" data-v="${x}" class="${x===k?'on':''}">${cap(x)}</button>`).join('')}</div>
    <div class="chips"><button data-act="cat" data-v="" class="${!F.category?'on':''}">All categories</button>${S.cats[k].map(c => `<button data-act="cat" data-v="${esc(c)}" class="${F.category===c?'on':''}">${CATICON[c]||''} ${esc(c)}</button>`).join('')}</div></div>
  <div class="filters"><input data-inp="q" placeholder="Search ${k}…" value="${esc(F.q)}">
   <select data-chg="country"><option value="">All countries</option>${Object.keys(S.cities).map(c=>`<option ${F.country===c?'selected':''}>${c}</option>`).join('')}</select>
   <select data-chg="city"><option value="">All cities</option>${(F.country?S.cities[F.country]:Object.values(S.cities).flat()).map(c=>`<option ${F.city===c?'selected':''}>${c}</option>`).join('')}</select>
   <select data-chg="sort">${[['','Featured first'],['new','Newest'],['price_asc','Price: low to high'],['price_desc','Price: high to low']].concat(k==='tasks'?[]:[['rating','Top rated']]).map(o=>`<option value="${o[0]}" ${F.sort===o[0]?'selected':''}>${o[1]}</option>`).join('')}</select>
   <input data-inp="min" type="number" min="0" placeholder="Min price" value="${esc(F.min)}"><input data-inp="max" type="number" min="0" placeholder="Max price" value="${esc(F.max)}"></div>
  <div class="mute" style="margin-bottom:10px">Showing ${items.length} ${k}${F.category?' in '+esc(F.category):''}</div>${grid(items, k)}`;
  $('#app').innerHTML = h;
}

/* ------------------------------------------------ item detail */
async function viewItem(){
  const {kind, id} = S.arg;
  const d = await api('GET', `/api/${kind}/${id}`);
  const it = d.item, u = S.user, mine = u && it.owner_id === u.id, buyer = !u || u.mode === 'buyer';
  let action = '';
  if (!mine) {
    if (kind === 'products') action = `<button class="p" data-act="buy" data-id="${id}" ${(buyer && it.stock>0)?'':'disabled'}>${it.stock>0?'Buy now':'Sold out'}</button>`;
    if (kind === 'services') action = `<button class="p" data-act="book" data-id="${id}" ${buyer?'':'disabled'}>Request booking</button>`;
    if (kind === 'tasks' && it.status === 'open') action = `<button class="p" data-act="offer" data-id="${id}" ${(u && buyer)?'disabled':''}>Make offer</button>`;
  }
  let h = `<p><span class="link" data-act="go" data-tab="home">&larr; Back to listings</span></p>
  <div class="two"><div><div class="pimg big">${CATICON[it.category] || ICON[kind]}${it.featured?'<span class="tag">Featured</span>':''}</div></div>
  <div><div class="row"><span class="badge">${esc(one(kind))}</span><span class="badge">${esc(it.category)}</span>${kind==='tasks'?`<span class="badge ${it.status}">${it.status}</span>`:''}</div>
   <h1 style="margin:8px 0;color:var(--head);font-weight:600">${esc(it.title)}</h1>
   <div>${stars(it.rating)} ${it.rating ? `<span class="mute">${it.rating} (${it.reviews} review${it.reviews===1?'':'s'})</span>` : '<span class="mute">No reviews yet</span>'}</div>
   <div class="price" style="font-size:28px;margin:10px 0">${money(it.price, it.currency)}${kind==='tasks'?' budget':''}</div>
   <p>${esc(it.description) || '<span class="mute">No description.</span>'}</p>
   ${kind==='products' ? `<div class="mute">${it.stock>0 ? it.stock + ' in stock' : 'Out of stock'}</div>` : ''}
   <div class="mute" style="margin:6px 0 14px">Sold by ${kind==='tasks' ? esc(it.owner_name) : `<span class="link" data-act="store" data-id="${it.owner_id}">${esc(it.owner_name)}</span>`}
     ${d.seller.membership !== 'free' ? `<span class="badge ${d.seller.membership}">${cap(d.seller.membership)} member</span>` : ''} &middot; ${esc(it.city)}, ${esc(it.country)}</div>
   <div class="row">${action}<button data-act="fav" data-kind="${kind}" data-id="${id}">${it.fav?'♥ Saved':'♡ Save'}</button>
    ${(!mine && kind!=='tasks') ? `<button data-act="ask" data-kind="${kind}" data-id="${id}">Ask a question</button>` : ''}
    ${!mine ? `<button data-act="report" data-kind="${kind}" data-id="${id}">Report</button>` : ''}
    ${mine ? '<span class="badge">your listing</span>' : ''}</div></div></div>`;
  if (kind !== 'tasks') {
    h += `<h2>Reviews</h2>`;
    if (d.can_review) h += `<div class="card"><b>You can review this ${one(kind)}</b><div class="row" style="margin-top:8px"><button class="p sm" data-act="review" data-kind="${kind}" data-id="${id}">Write a review</button></div></div>`;
    h += d.reviews.map(r => `<div class="card">${stars(r.rating)} <b>${esc(r.name)}</b> <span class="mute">${when(r.created)}</span><div>${esc(r.comment)}</div></div>`).join('') || '<div class="empty">No reviews yet. Reviews open after a delivered order or completed booking.</div>';
  }
  $('#app').innerHTML = h;
}

/* ------------------------------------------------ store */
async function viewStore(){
  const d = await api('GET', '/api/stores/' + S.arg), s = d.seller;
  $('#app').innerHTML = `<p><span class="link" data-act="go" data-tab="home">&larr; Back to listings</span></p>
  <div class="card"><div class="row top"><div class="pimg" style="width:90px;height:90px;font-size:40px;cursor:default">\u{1F3EA}</div><div style="flex:1">
    <h1 style="margin:0;color:var(--head);font-weight:600">${esc(s.store_name || s.name)} ${s.membership!=='free'?`<span class="badge ${s.membership}">${cap(s.membership)} member</span>`:''}</h1>
    <div class="mute">${esc(s.name)} &middot; ${esc(s.city)}, ${esc(s.country)} &middot; Member since ${when(s.created)}</div>
    <p>${esc(s.bio) || '<span class="mute">No bio yet.</span>'}</p>
    <div class="row"><span>${stars(d.rating)} ${d.rating ? d.rating + ' (' + d.review_count + ' reviews)' : 'No reviews yet'}</span><span class="badge">${d.sales} completed orders</span></div></div></div></div>
  <h2>Products</h2>${grid(d.products, 'products')}<h2>Services</h2>${grid(d.services, 'services')}`;
}

async function viewFavs(){
  if (!S.user) return go('auth');
  const {items} = await api('GET', '/api/favorites');
  $('#app').innerHTML = `<h2>My favorites</h2>${items.length ? grid(items) : '<div class="empty">No favorites yet. Tap the heart on any listing to save it.</div>'}`;
}

/* ------------------------------------------------ buyer area */
const bookRow = (b, provider) => `<div class="card"><div class="row"><b style="flex:1">${esc(b.service_title)}</b><span class="badge ${b.status}">${b.status}</span></div>
  <div class="mute">${provider ? 'Client: ' + esc(b.client_name) : 'Provider: ' + esc(b.provider_name)} &middot; ${esc(b.date)} &middot; ${money(b.price,b.currency)} &middot; booking #${b.id}</div>
  ${b.note ? `<div>${esc(b.note)}</div>` : ''}
  <div class="row" style="margin-top:6px">${provider ?
    (b.status==='pending' ? `<button class="p sm" data-act="bs" data-id="${b.id}" data-v="accepted">Accept</button><button class="d sm" data-act="bs" data-id="${b.id}" data-v="declined">Decline</button>` : '') +
    (b.status==='accepted' ? `<button class="p sm" data-act="bs" data-id="${b.id}" data-v="completed">Mark completed</button>` : '') :
    (['pending','accepted'].includes(b.status) ? `<button class="d sm" data-act="bs" data-id="${b.id}" data-v="cancelled">Cancel</button>` : '') +
    (b.status==='completed' ? `<button class="p sm" data-act="open" data-kind="services" data-id="${b.service_id}">Review</button>` : '') +
    `<button class="sm" data-act="report" data-kind="booking" data-id="${b.id}">Report problem</button>`}</div></div>`;

let orderCard = (o, seller) => `<div class="card"><div class="row"><b style="flex:1">#${o.id} ${esc(o.product_title)} &times; ${o.qty}</b><span class="badge ${o.status}">${o.status}</span></div>
  <div class="mute">${seller ? 'Buyer: ' + esc(o.buyer_name) : 'Seller: ' + esc(o.store_name || o.seller_name)} &middot; ${when(o.created)} &middot; ${esc(o.address)}</div>
  <div>${money(o.total, o.currency)}${seller ? ` <span class="mute">&middot; fee ${money(o.fee,o.currency)} &middot; you receive ${money(o.total-o.fee,o.currency)}</span>` : ''}${o.tracking ? ` &middot; <span class="mute">Tracking: ${esc(o.tracking)}</span>` : ''}</div>
  ${timeline(o)}
  <div class="row" style="margin-top:6px">${seller ?
    (o.status==='placed' ? `<button class="p sm" data-act="os" data-id="${o.id}" data-v="confirmed">Confirm order</button>` : '') +
    (o.status==='confirmed' ? `<button class="p sm" data-act="ship" data-id="${o.id}">Mark shipped</button>` : '') +
    (o.status==='shipped' ? `<button class="p sm" data-act="os" data-id="${o.id}" data-v="delivered">Mark delivered</button>` : '') +
    (['placed','confirmed'].includes(o.status) ? `<button class="d sm" data-act="os" data-id="${o.id}" data-v="cancelled">Cancel</button>` : '') :
    (o.status==='placed' ? `<button class="d sm" data-act="os" data-id="${o.id}" data-v="cancelled">Cancel order</button>` : '') +
    (o.status==='delivered' ? `<button class="p sm" data-act="open" data-kind="products" data-id="${o.product_id}">Review</button>` : '') +
    `<button class="sm" data-act="report" data-kind="order" data-id="${o.id}">Report problem</button>`}</div></div>`;

async function viewBuyer(){
  const t = sub('buyer', 'orders');
  let h = `<div class="hint">Your purchases, bookings and conversations, in one place.</div>` +
    subnav('buyer', [['orders','Orders'],['bookings','Bookings'],['tasks','My tasks'],['inquiries','Questions'],['reviews','My reviews']], 'orders');
  if (t === 'orders') {
    const {items} = await api('GET', '/api/orders');
    h += items.map(o => orderCard(o, false)).join('') || '<div class="empty">No orders yet. Browse products and tap Buy now.</div>';
  } else if (t === 'bookings') {
    const {items} = await api('GET', '/api/bookings');
    h += items.map(b => bookRow(b, false)).join('') || '<div class="empty">No bookings yet.</div>';
  } else if (t === 'tasks') {
    const tk = await api('GET', '/api/tasks?mine=1');
    h += `<div class="row"><h2 style="flex:1;margin:0">My tasks</h2><button class="p" data-act="newtask">Post a task</button></div><br>`;
    for (const x of tk.items) {
      const o = await api('GET', `/api/tasks/${x.id}/offers`);
      h += `<div class="card"><div class="row"><b style="flex:1">${esc(x.title)}</b><span class="badge ${x.status}">${x.status}</span>${x.moderation==='removed'?'<span class="badge removed">removed by admin</span>':''}</div>
        <div class="mute">${esc(x.category)} &middot; ${money(x.price,x.currency)} budget &middot; ${esc(x.city)}, ${esc(x.country)}</div>
        ${o.items.length ? o.items.map(f => `<div class="note"><b>${esc(f.helper_name)}</b> offered ${money(f.price,f.currency)} <span class="badge ${f.status}">${f.status}</span><br>${esc(f.message)}
          ${f.status==='pending' && x.status==='open' ? `<br><button class="p sm" data-act="accept" data-id="${f.id}">Accept offer</button>` : ''}</div>`).join('') : '<div class="mute">No offers yet.</div>'}
        <div class="row" style="margin-top:6px"><button class="d sm" data-act="del" data-kind="tasks" data-id="${x.id}">Delete</button></div></div>`;
    }
    if (!tk.items.length) h += '<div class="empty">You haven\'t posted a task yet.</div>';
  } else if (t === 'inquiries') {
    const {items} = await api('GET', '/api/inquiries?box=sent');
    h += items.map(i => `<div class="card"><b>${esc(i.title)}</b> <span class="mute">to ${esc(i.to_name)} &middot; ${when(i.created)}</span><div>${esc(i.message)}</div>${i.reply ? `<div class="note"><b>Reply:</b> ${esc(i.reply)}</div>` : '<div class="mute">Waiting for a reply.</div>'}</div>`).join('') || '<div class="empty">No questions yet. Use "Ask a question" on a listing.</div>';
  } else {
    const {items} = await api('GET', '/api/my/reviews');
    h += items.map(r => `<div class="card">${stars(r.rating)} <b>${esc(r.title)}</b> <span class="mute">${when(r.created)}</span><div>${esc(r.comment)}</div></div>`).join('') || '<div class="empty">No reviews yet. After an order is delivered you can review the product.</div>';
  }
  $('#app').innerHTML = h;
}

/* ------------------------------------------------ seller area */
async function viewSeller(){
  const t = sub('seller', 'orders'), u = S.user;
  let h = `<div class="hint">Manage your store, fulfil orders and keep your best ideas moving.</div>` +
    subnav('seller', [['orders','Orders'],['bookings','Bookings'],['offers','My offers'],['listings','Listings'],['inquiries','Questions'],['store','Store profile'],['plan','Plan & fees']], 'orders');
  if (t === 'orders') {
    const {items} = await api('GET', '/api/orders?role=seller');
    h += items.map(o => orderCard(o, true)).join('') || '<div class="empty">No orders yet.</div>';
  } else if (t === 'bookings') {
    const {items} = await api('GET', '/api/bookings?role=provider');
    h += items.map(b => bookRow(b, true)).join('') || '<div class="empty">No booking requests yet.</div>';
  } else if (t === 'offers') {
    const {items} = await api('GET', '/api/my/offers');
    h += items.map(f => `<div class="card"><b>${esc(f.task_title)}</b> <span class="badge ${f.status}">${f.status}</span><div class="mute">Offered ${money(f.price,f.currency)}</div></div>`).join('') || '<div class="empty">Browse tasks on the home page and make an offer.</div>';
  } else if (t === 'listings') {
    const [pr, sv, fees] = await Promise.all([api('GET','/api/products?mine=1'), api('GET','/api/services?mine=1'), api('GET','/api/fees')]);
    S.mine = {products:pr.items, services:sv.items};
    const list = (k, items) => items.map(i => `<div class="card"><div class="row"><b style="flex:1">${esc(i.title)}</b>${i.featured?'<span class="badge plus">Featured</span>':''}<span class="badge ${i.moderation}">${i.moderation === 'removed' ? 'removed by admin' : 'live'}</span></div>
      <div class="mute">${esc(i.category)} &middot; ${money(i.price,i.currency)}${k==='products'?` &middot; stock ${i.stock}`:''} &middot; ${esc(i.city)}, ${esc(i.country)}${i.rating?` &middot; ${i.rating}★ (${i.reviews})`:''}</div><div>${esc(i.description)}</div>
      <div class="row" style="margin-top:6px"><button class="sm" data-act="edit" data-kind="${k}" data-id="${i.id}">Edit</button>
      <button class="sm" data-act="promote" data-kind="${k}" data-id="${i.id}">Promote</button><button class="d sm" data-act="del" data-kind="${k}" data-id="${i.id}">Delete</button></div></div>`).join('') || '<div class="empty">Nothing listed yet.</div>';
    h += `<div class="hint">${fees.used} of ${fees.limit} listings used on your ${cap(fees.plan)} plan.</div>
      <div class="row"><h2 style="flex:1;margin:0">My products</h2><button class="p" data-act="new" data-kind="products">Add product</button></div><br>${list('products', pr.items)}
      <div class="row"><h2 style="flex:1;margin:0">My services</h2><button class="p" data-act="new" data-kind="services">Add service</button></div><br>${list('services', sv.items)}`;
  } else if (t === 'inquiries') {
    const {items} = await api('GET', '/api/inquiries?box=received');
    h += items.map(i => `<div class="card"><b>${esc(i.title)}</b> <span class="mute">from ${esc(i.from_name)} &middot; ${when(i.created)}</span><div>${esc(i.message)}</div>
      ${i.reply ? `<div class="note"><b>You:</b> ${esc(i.reply)}</div>` : `<button class="p sm" data-act="reply" data-id="${i.id}">Reply</button>`}</div>`).join('') || '<div class="empty">No questions yet.</div>';
  } else if (t === 'store') {
    h += `<div class="card"><h3>Store profile</h3><form id="pf">
      <label>Your name</label><input id="p_name" value="${esc(u.name)}"><label>Store name (shown on listings)</label><input id="p_store" value="${esc(u.store_name)}" placeholder="e.g. Asha's Handmade">
      <label>About your store</label><textarea id="p_bio" rows="3">${esc(u.bio)}</textarea>
      <label>Country</label><select id="p_country">${Object.keys(S.cities).map(c=>`<option ${u.country===c?'selected':''}>${c}</option>`).join('')}</select>
      <label>City</label><select id="p_city"></select>
      <div class="row" style="margin-top:14px"><button class="p">Save profile</button><button type="button" data-act="store" data-id="${u.id}">View public store</button></div></form></div>`;
  } else {
    const f = await api('GET', '/api/fees');
    const tot = {}; f.ledger.forEach(l => tot[l.type] = (tot[l.type] || 0) + l.amount);
    h += `<div class="kpis"><div class="kpi"><b>${money(f.gross, f.currency)}</b><span>Gross sales (delivered)</span></div><div class="kpi"><b>${f.delivered}</b><span>Delivered orders</span></div>
      <div class="kpi"><b>${money(tot.commission||0, f.currency)}</b><span>Commission paid</span></div><div class="kpi"><b>${f.commission}%</b><span>Your commission rate</span></div>
      <div class="kpi"><b>${f.used} / ${f.limit}</b><span>Listings used</span></div></div>
    <h2>Membership</h2><div class="plans">${f.plans.map(p => `<div class="plan ${p.id===f.plan?'cur':''}"><b>${cap(p.id)}</b> ${p.id===f.plan?'<span class="badge accepted">current</span>':''}
      <div class="pr">${p.price ? money(p.price, f.currency) + '<span class="mute"> /month</span>' : 'Free'}</div>
      <ul class="clean"><li>${p.commission}% commission per order</li><li>Up to ${p.limit} listings</li>${p.id==='pro'?'<li>Free featured placements</li>':''}${p.id!=='free'?'<li>Member badge on your store</li>':''}</ul>
      ${p.id!==f.plan ? `<button class="p sm" data-act="plan" data-id="${p.id}" data-price="${p.price}" data-cur="${f.currency}">Choose ${cap(p.id)}</button>` : ''}</div>`).join('')}</div>
    <div class="hint" style="margin-top:12px">Featured listings cost ${money(f.featured_price, f.currency)} for ${f.featured_days} days (free on Pro). Use Promote on any listing. Plan changes are saved to this preview workspace; no payment is taken.</div>
    <h2>Fee history</h2><div class="card scroll"><table><tr><th>Date</th><th>Type</th><th>Details</th><th>Amount</th></tr>${f.ledger.map(l => `<tr><td>${when(l.created)}</td><td>${l.type}</td><td>${esc(l.ref)}</td><td>${money(l.amount,l.currency)}</td></tr>`).join('') || '<tr><td colspan=4 class="mute">No fees yet.</td></tr>'}</table></div>`;
  }
  $('#app').innerHTML = h;
  if (t === 'store') {
    const c = $('#p_country'), ci = $('#p_city'); const fill = () => ci.innerHTML = S.cities[c.value].map(x=>`<option ${x===u.city?'selected':''}>${x}</option>`).join('');
    c.onchange = fill; fill();
    $('#pf').onsubmit = e => { e.preventDefault(); act(async () => { const r = await api('PUT', '/api/profile', {name:$('#p_name').value, store_name:$('#p_store').value, bio:$('#p_bio').value, country:c.value, city:ci.value}); S.user = r.user; }, 'Profile saved'); };
  }
}

/* ------------------------------------------------ support */
async function viewSupport(){
  if (!S.user) return go('auth');
  const t = sub('support', 'tickets');
  let h = `<div class="hint">Need help? Send a complaint, suggestion or question. To report a listing, order or user, use the Report button there or the Reports tab.</div>` + subnav('support', [['tickets','Complaints & suggestions'],['reports','My reports']], 'tickets');
  if (t === 'tickets') {
    const {items} = await api('GET', '/api/tickets');
    h += `<div class="row"><h2 style="flex:1;margin:0">My tickets</h2><button class="p" data-act="newticket">Contact support</button></div><br>` +
      (items.map(x => `<div class="card"><div class="row"><b style="flex:1">${esc(x.subject)}</b><span class="badge">${x.type}</span><span class="badge ${x.status}">${label(x.status)}</span></div><div class="mute">${when(x.created)}</div><div>${esc(x.message)}</div>${x.reply ? `<div class="note"><b>Support:</b> ${esc(x.reply)}</div>` : ''}</div>`).join('') || '<div class="empty">No tickets yet.</div>');
  } else {
    const {items} = await api('GET', '/api/disputes');
    h += `<div class="row"><h2 style="flex:1;margin:0">My reports</h2><button class="p" data-act="report" data-kind="other" data-id="">Report a problem</button></div><br>` +
      (items.map(d => `<div class="card"><div class="row"><b style="flex:1">${esc(d.reason)}</b><span class="badge ${d.status}">${label(d.status)}</span></div>
        <div class="mute">${esc(d.ref_type)}${d.ref_id ? ' #' + d.ref_id : ''} &middot; ${when(d.created)}</div><div>${esc(d.details)}</div>
        ${d.notes.map(n => `<div class="note"><b>${esc(n.admin_name)}:</b> ${esc(n.note)}</div>`).join('')}</div>`).join('') || '<div class="empty">No reports.</div>');
  }
  $('#app').innerHTML = h;
}

/* ------------------------------------------------ admin */
const ADMIN_TABS = [['overview','Overview',null],['disputes','Reports & disputes','disputes'],['tickets','Support tickets','tickets'],['users','Users & roles','users'],['listings','Listings','listings'],['orders','Orders','orders'],['fees','Fees & plans','fees'],['ads','Ads','ads']];
async function viewAdmin(){
  const perms = S.user.perms;
  const tabs = ADMIN_TABS.filter(x => !x[2] || perms.includes(x[2]));
  let t = sub('admin', 'overview'); if (!tabs.find(x => x[0] === t)) t = 'overview';
  let h = `<div class="hint">Signed in as <b>${esc(S.user.role)}</b>. Your permissions: ${perms.map(p => `<span class="badge">${p}</span>`).join(' ')}</div>` + subnav('admin', tabs.map(x => [x[0], x[1]]), 'overview');
  if (t === 'overview') {
    const s = await api('GET', '/api/admin/stats');
    const m = o => Object.entries(o).map(([c, v]) => money(v, c)).join(' + ') || '-';
    h += `<div class="kpis"><div class="kpi"><b>${s.users}</b><span>Users</span></div><div class="kpi"><b>${s.listings}</b><span>Listings</span></div><div class="kpi"><b>${s.orders}</b><span>Orders</span></div>
      <div class="kpi"><b>${s.open_disputes}</b><span>Open disputes</span></div><div class="kpi"><b>${s.open_tickets}</b><span>Open tickets</span></div></div>
      <div class="kpis"><div class="kpi"><b style="font-size:17px">${m(s.gmv)}</b><span>Order value (excl. cancelled)</span></div><div class="kpi"><b style="font-size:17px">${m(s.revenue)}</b><span>Platform fees collected</span></div></div>`;
  } else if (t === 'disputes') {
    S.dfilter = S.dfilter || '';
    const {items} = await api('GET', '/api/admin/disputes' + (S.dfilter ? '?status=' + S.dfilter : ''));
    h += `<div class="filters"><select data-chg="dfilter"><option value="">All statuses</option>${['open','in_review','resolved','rejected'].map(s=>`<option value="${s}" ${S.dfilter===s?'selected':''}>${label(s)}</option>`).join('')}</select></div>` +
      (items.map(d => `<div class="card"><div class="row"><b style="flex:1">#${d.id} ${esc(d.reason)}</b><span class="badge ${d.status}">${label(d.status)}</span></div>
        <div class="mute">${esc(d.reporter_name)} (${esc(d.reporter_email)}) &middot; about ${esc(d.ref_type)}${d.ref_id?' #'+d.ref_id:''} &middot; ${when(d.created)}</div><div>${esc(d.details)}</div>
        ${d.notes.map(n => `<div class="note"><b>${esc(n.admin_name)}:</b> ${esc(n.note)}</div>`).join('')}
        <div class="row" style="margin-top:8px"><select data-chg="ds" data-id="${d.id}" style="width:auto">${['open','in_review','resolved','rejected'].map(s=>`<option value="${s}" ${d.status===s?'selected':''}>${label(s)}</option>`).join('')}</select>
        <button class="sm" data-act="dnote" data-id="${d.id}">Add note</button></div></div>`).join('') || '<div class="empty">No disputes in this view.</div>');
  } else if (t === 'tickets') {
    const {items} = await api('GET', '/api/admin/tickets');
    h += items.map(x => `<div class="card"><div class="row"><b style="flex:1">#${x.id} ${esc(x.subject)}</b><span class="badge">${x.type}</span><span class="badge ${x.status}">${label(x.status)}</span></div>
      <div class="mute">${esc(x.user_name)} (${esc(x.user_email)}) &middot; ${when(x.created)}</div><div>${esc(x.message)}</div>${x.reply ? `<div class="note"><b>Reply:</b> ${esc(x.reply)}</div>` : ''}
      <div class="row" style="margin-top:8px"><select data-chg="ts" data-id="${x.id}" style="width:auto">${['open','in_progress','closed'].map(s=>`<option value="${s}" ${x.status===s?'selected':''}>${label(s)}</option>`).join('')}</select>
      <button class="sm" data-act="treply" data-id="${x.id}">Reply</button></div></div>`).join('') || '<div class="empty">No tickets.</div>';
  } else if (t === 'users') {
    const d = await api('GET', '/api/admin/users');
    const permAll = ['users','listings','disputes','tickets','orders','fees','ads','permissions'];
    h += `<div class="card scroll"><table><tr><th>Name</th><th>Email</th><th>Location</th><th>Role</th><th>Plan</th><th>Listings</th><th>Orders</th></tr>` +
      d.items.map(u => `<tr><td>${esc(u.name)}</td><td>${esc(u.email)}</td><td>${esc(u.city)}, ${esc(u.country)}</td>
      <td>${d.can_edit_roles && u.id !== S.user.id ? `<select data-chg="role" data-id="${u.id}">${Object.keys(d.roles).map(r => `<option ${u.role===r?'selected':''}>${r}</option>`).join('')}</select>` : esc(u.role)}</td>
      <td><span class="badge ${u.membership}">${u.membership}</span></td><td>${u.products + u.services + u.tasks}</td><td>${u.orders}</td></tr>`).join('') + `</table></div>
      <h2>Role permissions</h2><div class="card scroll"><table><tr><th>Role</th>${permAll.map(p => `<th>${p}</th>`).join('')}</tr>` +
      Object.entries(d.roles).map(([r, ps]) => `<tr><td><b>${r}</b></td>${permAll.map(p => `<td>${ps.includes(p) ? '✓' : ''}</td>`).join('')}</tr>`).join('') + '</table></div>';
  } else if (t === 'listings') {
    const {items} = await api('GET', '/api/admin/listings');
    h += `<div class="card scroll"><table><tr><th>Type</th><th>Title</th><th>Owner</th><th>Price</th><th>State</th><th></th></tr>` +
      items.map(l => `<tr><td>${one(l.kind)}</td><td>${esc(l.title)}</td><td>${esc(l.owner_name)}</td><td>${money(l.price,l.currency)}</td><td><span class="badge ${l.moderation}">${l.moderation}</span></td>
      <td><button class="sm" data-act="mod" data-kind="${l.kind}" data-id="${l.id}" data-v="${l.moderation==='visible'?'removed':'visible'}">${l.moderation==='visible'?'Remove':'Restore'}</button></td></tr>`).join('') + '</table></div>';
  } else if (t === 'orders') {
    const {items} = await api('GET', '/api/admin/orders');
    h += `<div class="card scroll"><table><tr><th>#</th><th>Product</th><th>Buyer</th><th>Seller</th><th>Total</th><th>Fee</th><th>Status</th><th>Tracking</th></tr>` +
      items.map(o => `<tr><td>${o.id}</td><td>${esc(o.product_title)} &times; ${o.qty}</td><td>${esc(o.buyer_name)}</td><td>${esc(o.store_name || o.seller_name)}</td><td>${money(o.total,o.currency)}</td><td>${money(o.fee,o.currency)}</td><td><span class="badge ${o.status}">${o.status}</span></td><td>${esc(o.tracking)}</td></tr>`).join('') + '</table></div>';
  } else if (t === 'fees') {
    const d = await api('GET', '/api/admin/fees'), s = d.settings;
    const fld = (k, lab) => `<div><label>${lab}</label><input data-set="${k}" type="number" min="0" value="${s[k]}" ${d.can_edit?'':'disabled'}></div>`;
    h += `<div class="kpis">${d.totals.map(x => `<div class="kpi"><b style="font-size:17px">${money(x.total, x.currency)}</b><span>${x.type} (${x.n})</span></div>`).join('')}</div>
      <div class="card"><h3>Fee &amp; plan settings</h3><div class="filters">${fld('commission_free','Commission % (Free)')}${fld('commission_plus','Commission % (Plus)')}${fld('commission_pro','Commission % (Pro)')}</div>
      <div class="filters">${fld('limit_free','Listing limit (Free)')}${fld('limit_plus','Listing limit (Plus)')}${fld('limit_pro','Listing limit (Pro)')}</div>
      <div class="filters">${fld('plus_inr','Plus price INR')}${fld('plus_idr','Plus price IDR')}${fld('pro_inr','Pro price INR')}${fld('pro_idr','Pro price IDR')}</div>
      <div class="filters">${fld('featured_inr','Featured price INR')}${fld('featured_idr','Featured price IDR')}${fld('featured_days','Featured days')}</div>
      ${d.can_edit ? '<button class="p" data-act="savesettings">Save settings</button>' : '<div class="mute">View only.</div>'}</div>
      <h2>Recent ledger</h2><div class="card scroll"><table><tr><th>Date</th><th>User</th><th>Type</th><th>Details</th><th>Amount</th></tr>${d.ledger.map(l => `<tr><td>${when(l.created)}</td><td>${esc(l.user_name)}</td><td>${l.type}</td><td>${esc(l.ref)}</td><td>${money(l.amount,l.currency)}</td></tr>`).join('')}</table></div>`;
  } else if (t === 'ads') {
    const {items} = await api('GET', '/api/admin/ads');
    h += `<div class="row"><h2 style="flex:1;margin:0">Homepage ads</h2><button class="p" data-act="newad">New ad</button></div><br>` +
      items.map(a => `<div class="card"><div class="row"><span style="font-size:28px">${esc(a.emoji)}</span><div style="flex:1"><b>${esc(a.title)}</b><div class="mute">${esc(a.text)} &middot; links to ${a.link_kind}</div></div>
      <span class="badge ${a.active?'visible':'removed'}">${a.active?'live':'paused'}</span><button class="sm" data-act="adtoggle" data-id="${a.id}" data-v="${a.active?0:1}">${a.active?'Pause':'Activate'}</button><button class="d sm" data-act="addel" data-id="${a.id}">Delete</button></div></div>`).join('');
  }
  $('#app').innerHTML = h;
}

/* ------------------------------------------------ roadmap */
function viewRoadmap(){
  const P = [
    ['MVP (first release)', [['Unified account, buyer/seller switch', 1], ['Product and service listings, search, categories', 1], ['Orders with status tracking', 1], ['Service booking requests', 1], ['Task posting and offers', 1], ['Disputes and admin review', 1], ['Reviews, favorites, questions', 1], ['INR / IDR pricing, English UI', 1], ['Role-based admin permissions', 1], ['Real payment gateway (UPI / Midtrans)', 0], ['Email / SMS verification', 0]]],
    ['Phase 2', [['Seller fees and commission', 1], ['Memberships and listing limits', 1], ['Support tickets: complaints, suggestions', 1], ['Native iOS and Android apps', 0], ['In-app chat and push notifications', 0], ['Courier integration and live tracking', 0], ['Seller identity verification', 0]]],
    ['Phase 3', [['Featured listings and homepage ads', 1], ['Personalised recommendations', 1], ['Self-serve ad campaigns and analytics', 0], ['Escrow payouts and refunds', 0], ['Indonesian and Hindi language packs', 0], ['More countries and currencies', 0]]],
  ];
  $('#app').innerHTML = `<h2>Development roadmap</h2><div class="hint">Items marked <b>In this demo</b> can be tried now. Items marked <b>Planned</b> are scoped for the production build.</div>` +
    P.map(p => `<div class="card phase"><h3>${p[0]}</h3><ul class="clean">${p[1].map(i => `<li>${i[1] ? '✅' : '\u{1F7E1}'} ${i[0]} <span class="badge ${i[1]?'visible':'pending'}">${i[1] ? 'In this demo' : 'Planned'}</span></li>`).join('')}</ul></div>`).join('');
}

/* ------------------------------------------------ auth */
function viewAuth(){
  const countries = Object.keys(S.cities);
  $('#app').innerHTML = `<div class="card" style="max-width:420px;margin:30px auto">
    <div class="seg" style="margin-bottom:10px"><button id="s1" class="on">Log in</button><button id="s2">Sign up</button></div><form id="af"></form>
    <p class="mute">Demo accounts (password <b>demo123</b>): asha@, budi@, dev@ (sellers), riya@, sari@ (buyers), all @marketplace.demo.<br>
    Staff (password <b>staff123</b>): moderator@, support@, finance@. Admin: admin@marketplace.demo / admin123</p></div>`;
  let signup = false;
  const draw = () => {
    $('#s1').className = signup ? '' : 'on'; $('#s2').className = signup ? 'on' : '';
    $('#af').innerHTML = (signup ? `<label>Name</label><input id="a_name" required>` : '') +
      `<label>Email</label><input id="a_email" type="email" required value="${signup?'':'riya@marketplace.demo'}"><label>Password</label><input id="a_pw" type="password" required value="${signup?'':'demo123'}">` +
      (signup ? `<label>Country</label><select id="a_country">${countries.map(c=>`<option>${c}</option>`).join('')}</select><label>City</label><select id="a_city"></select>` : '') +
      `<div style="margin-top:14px"><button class="p" style="width:100%">${signup ? 'Create account' : 'Log in'}</button></div>`;
    if (signup) { const c = $('#a_country'), ci = $('#a_city'); const f = () => ci.innerHTML = S.cities[c.value].map(x=>`<option>${x}</option>`).join(''); c.onchange = f; f(); }
  };
  $('#s1').onclick = () => { signup = false; draw(); }; $('#s2').onclick = () => { signup = true; draw(); };
  $('#af').onsubmit = async e => {
    e.preventDefault();
    try {
      const body = {email:$('#a_email').value, password:$('#a_pw').value};
      if (signup) Object.assign(body, {name:$('#a_name').value, country:$('#a_country').value, city:$('#a_city').value});
      const r = await api('POST', signup ? '/api/register' : '/api/login', body);
      localStorage.setItem('mp_token', r.token); S.user = r.user; S.tab = 'home'; S.sub = {}; render();
    } catch(err){ toast(err.message); }
  };
  draw();
}

/* ------------------------------------------------ actions (click delegation) */
const ACT = {
  closepromo: () => {$('#promo').hidden=true; sessionStorage.setItem('gocart.promo','hidden')},
  go: d => go(d.tab),
  scrolllist: () => $('#list').scrollIntoView({behavior:'smooth'}),
  adgo: d => { S.kind = d.kind; S.filters.category = ''; render().then(() => $('#list').scrollIntoView({behavior:'smooth'})); },
  kind: d => { S.kind = d.v; S.filters.category = ''; S.filters.sort = S.filters.sort === 'rating' && d.v === 'tasks' ? '' : S.filters.sort; render(); },
  cat: d => { S.filters.category = d.v; render(); },
  sub: d => { S.sub[d.key] = d.v; syncRoute(); render().then(()=>window.scrollTo(0,0)); },
  open: d => go('item', {kind:d.kind, id:+d.id}),
  store: d => go('store', +d.id),
  fav: async d => { if (needLogin()) return; await act(() => api('POST', '/api/favorites', {kind:d.kind, item_id:+d.id})); },
  buy: async d => { if (needLogin()) return; const r = await api('GET', '/api/products/' + d.id); const it = r.item;
    modal('Buy: ' + it.title, [{name:'qty', label:`Quantity (${it.stock} in stock)`, type:'number', min:1, value:1}, {name:'address', label:'Delivery address', type:'textarea'}], 'Place order',
      v => api('POST', '/api/orders', {product_id:+d.id, ...v}).then(x => { toast('Order placed: ' + money(x.total, it.currency)); S.sub.buyer = 'orders'; S.tab = 'dash'; }),
      `${money(it.price, it.currency)} each. Payment is simulated in this demo.`); },
  book: d => needLogin() || modal('Request booking', [{name:'date', label:'Preferred date', type:'date'}, {name:'note', label:'Note to provider', type:'textarea'}], 'Send request',
    v => api('POST', '/api/bookings', {service_id:+d.id, ...v}).then(() => { toast('Booking request sent'); S.sub.buyer = 'bookings'; S.tab = 'dash'; })),
  offer: d => needLogin() || modal('Make an offer', [{name:'price', label:'Your price', type:'number', min:0}, {name:'message', label:'Message', type:'textarea'}], 'Send offer',
    v => api('POST', `/api/tasks/${d.id}/offers`, v).then(() => { toast('Offer sent'); S.sub.seller = 'offers'; })),
  ask: d => needLogin() || modal('Ask the seller', [{name:'message', label:'Your question', type:'textarea'}], 'Send',
    v => api('POST', '/api/inquiries', {kind:d.kind, item_id:+d.id, ...v}).then(() => toast('Question sent'))),
  review: d => modal('Write a review', [{name:'rating', label:'Rating', type:'select', value:'5', options:[[5,'5 - Excellent'],[4,'4 - Good'],[3,'3 - OK'],[2,'2 - Poor'],[1,'1 - Terrible']]}, {name:'comment', label:'Your review', type:'textarea'}], 'Submit',
    v => api('POST', '/api/reviews', {kind:d.kind, item_id:+d.id, ...v}).then(() => toast('Thanks for your review'))),
  report: d => needLogin() || reportModal(d.kind, d.id),
  bs: d => act(() => api('POST', `/api/bookings/${d.id}/status`, {status:d.v}), 'Booking ' + d.v),
  os: d => act(() => api('POST', `/api/orders/${d.id}/status`, {status:d.v}), 'Order ' + d.v),
  ship: d => modal('Mark as shipped', [{name:'tracking', label:'Tracking number (optional)'}], 'Mark shipped', v => api('POST', `/api/orders/${d.id}/status`, {status:'shipped', ...v})),
  accept: d => act(() => api('POST', `/api/offers/${d.id}/accept`), 'Offer accepted'),
  newtask: () => listingModal('tasks'),
  new: d => listingModal(d.kind),
  edit: d => listingModal(d.kind, S.mine[d.kind].find(x => x.id == d.id)),
  del: d => confirm('Delete this listing?') && act(() => api('DELETE', `/api/${d.kind}/${d.id}`), 'Deleted'),
  promote: d => { const f = S.set; const cur = S.user.currency.toLowerCase(); const price = S.user.membership === 'pro' ? 0 : f['featured_' + cur];
    confirm(`Feature this listing for ${f.featured_days} days? ${price ? 'Cost: ' + money(price, S.user.currency) + ' (simulated payment).' : 'Free on your Pro plan.'}`) && act(() => api('POST', `/api/${d.kind}/${d.id}/feature`), 'Listing is now featured'); },
  reply: d => modal('Reply to question', [{name:'reply', label:'Your answer', type:'textarea'}], 'Send reply', v => api('POST', `/api/inquiries/${d.id}/reply`, v)),
  plan: d => confirm(`Switch to ${cap(d.id)}? ${+d.price ? 'You will be charged ' + money(+d.price, d.cur) + ' (simulated).' : ''}`) && act(async () => { const r = await api('POST', '/api/membership', {plan:d.id}); S.user = r.user; }, 'Plan updated'),
  newticket: () => modal('Contact support', [{name:'type', label:'Type', type:'select', options:[['complaint','Complaint'],['suggestion','Suggestion'],['question','Question']]}, {name:'subject', label:'Subject'}, {name:'message', label:'Message', type:'textarea'}], 'Send',
    v => api('POST', '/api/tickets', v).then(() => toast('Sent. We will get back to you.'))),
  dnote: d => modal('Add admin note', [{name:'note', label:'Note (visible to the reporter)', type:'textarea'}], 'Save note', v => api('POST', `/api/admin/disputes/${d.id}`, v)),
  treply: d => modal('Reply to ticket', [{name:'reply', label:'Reply', type:'textarea'}], 'Send reply', v => api('POST', `/api/admin/tickets/${d.id}`, {...v, status:'in_progress'})),
  mod: d => act(() => api('POST', `/api/admin/listings/${d.kind}/${d.id}`, {moderation:d.v}), 'Listing ' + d.v),
  savesettings: () => act(() => { const b = {}; document.querySelectorAll('[data-set]').forEach(i => b[i.dataset.set] = i.value); return api('POST', '/api/admin/settings', b); }, 'Settings saved'),
  newad: () => modal('New ad', [{name:'title', label:'Title'}, {name:'text', label:'Text'}, {name:'emoji', label:'Emoji', value:'\u{1F4E3}'}, {name:'link_kind', label:'Links to', type:'select', options:[['products','Products'],['services','Services'],['tasks','Tasks']]}], 'Publish', v => api('POST', '/api/admin/ads', v)),
  adtoggle: d => act(() => api('POST', `/api/admin/ads/${d.id}`, {active:+d.v})),
  addel: d => confirm('Delete this ad?') && act(() => api('DELETE', `/api/admin/ads/${d.id}`)),
  setmode: d => act(async () => { const r = await api('POST', '/api/mode', {mode:d.v}); S.user = r.user; }, 'Switched to ' + (d.v === 'buyer' ? 'Buyer / Client' : 'Seller / Helper')),
  logout: async () => { await api('POST','/api/logout'); localStorage.removeItem('mp_token'); S.user = null; S.sub = {}; go('home'); },
};
document.addEventListener('click', async e => {
  const el = e.target.closest('[data-act]');
  if (!el || !ACT[el.dataset.act]) return;
  e.preventDefault();
  try { await ACT[el.dataset.act](el.dataset, el); } catch(err){ toast(err.message); }
});
document.addEventListener('change', e => {
  const el = e.target, k = el.dataset.chg;
  if (!k) return;
  if (['country','city','sort'].includes(k)) { S.filters[k] = el.value; if (k === 'country') S.filters.city = ''; render(); }
  else if (k === 'dfilter') { S.dfilter = el.value; render(); }
  else if (k === 'ds') act(() => api('POST', `/api/admin/disputes/${el.dataset.id}`, {status:el.value}), 'Status updated');
  else if (k === 'ts') act(() => api('POST', `/api/admin/tickets/${el.dataset.id}`, {status:el.value}), 'Ticket updated');
  else if (k === 'role') act(() => api('POST', `/api/admin/users/${el.dataset.id}/role`, {role:el.value}), 'Role updated');
});
let inpTimer;
document.addEventListener('input', e => {
  const el = e.target, k = el.dataset.inp;
  if (!k) return;
  S.filters[k] = el.value; clearTimeout(inpTimer);
  inpTimer = setTimeout(async () => { const p = el.selectionStart; await render(); const n = document.querySelector(`[data-inp="${k}"]`); if (n) { n.focus(); try { n.setSelectionRange(p, p); } catch(_){} } }, 350);
});

/* ------------------------------------------------ shell */
async function render(){
  S.set=Local.snapshot().settings;
  const u = S.user;
  if (!u && ['dash','support','admin','favs'].includes(S.tab)) S.tab = 'auth';
  if (u && S.tab === 'admin' && !u.perms.length) S.tab = 'home';
  renderShell();
  try {
    if (S.tab === 'order') await viewOrder();
    else if (S.tab === 'cart') await viewCart();
    else if (S.tab === 'checkout') await viewCheckout();
    else if (S.tab === 'account') await viewAccount();
    else if (S.tab === 'workspaces') viewWorkspaces();
    else if (S.tab === 'sellers') viewSellers();
    else if (S.tab === 'success') viewSuccess();
    else if (S.tab === 'about') viewAbout();
    else if (S.tab === 'auth' && !u) viewAuth();
    else if (S.tab === 'item') await viewItem();
    else if (S.tab === 'store') await viewStore();
    else if (S.tab === 'favs') await viewFavs();
    else if (S.tab === 'dash') await (u.mode === 'buyer' ? viewBuyer() : viewSeller());
    else if (S.tab === 'support') await viewSupport();
    else if (S.tab === 'admin') await viewAdmin();
    else if (S.tab === 'roadmap') viewRoadmap();
    else { S.tab = 'home'; await viewHome(); }
    afterRender();
  } catch(e){ toast(e.message); $('#app').innerHTML='<div class=empty><h2>Let’s try that again</h2><p>'+esc(e.message)+'</p><button data-act=go data-tab=home>Explore GoCart</button></div>'; }
}
async function boot(){
 try {await Local.init(); const r=await api('GET','/api/me');S.user=r.user;S.cities=r.cities;S.cur=r.currencies;S.cats=r.categories;S.set=r.settings;readRoute();await render();}catch(e){$('#app').innerHTML='<div class="empty"><h2>GoCart needs a moment</h2><p>'+esc(e.message)+'</p><button onclick="location.reload()">Try again</button></div>';}
}
