'use strict'
const $ = id => document.getElementById(id)
const key = document.querySelector('meta[name=studio]').content
const labels = {id:'Indonesia',ms:'Melayu',en:'Inggris',ja:'Jepang',ko:'Korea',zh:'Mandarin',ar:'Arab',fr:'Prancis',de:'Jerman',ru:'Rusia',es:'Spanyol',hi:'Hindi',th:'Thai',vi:'Vietnam'}
const language = code => (labels[code] || code.toUpperCase()) + ' · ' + code
const player = $('player')
let file, output, mic = false, busy = false, running, dirty = false, textual = false
let mediaURL, duration = 0, stem = 'mikrofon'
const statusMsg = (s, error=false) => {
  $('status').textContent = s
  $('status').classList.toggle('error', error)
}
async function request(route, body='', headers={}) {
  const res = await fetch('/'+route, {method:'POST', headers:{'X-Studio':key,...headers}, body})
  if (!res.ok) throw Error((await res.json()).error || 'Studio tidak tersedia')
  return route === 'export' ? res.blob() : res.json()
}
function settings() {
  const opt = {}
  for (const id of ['lang','beam','threads','title','description','caption','candidates']) opt[id] = $(id).value.trim()
  for (const id of ['low','para']) opt[id] = $(id).checked
  return opt
}
async function refresh() {
  const data = await request('info')
  $('local').textContent = 'Lokal · v' + data.version
  $('packs').textContent = 'Terpasang · ' + (data.installed.join(', ') || 'Belum ada')
  $('pack').replaceChildren(...data.languages.map(x=>new Option(language(x),x)))
  $('pack').value = data.installed.includes('id') ? 'en' : 'id'
  $('lang').replaceChildren(new Option('Otomatis · TinyLID','auto'),
    ...data.installed.map(x=>new Option(language(x),x)))
  statusMsg(data.ready ? 'Siap · ' + data.installed.length + ' bahasa terpasang' : 'Buka Kelola model untuk melengkapi instalasi.', !data.ready)
}
$('models').onclick = () => $('dialog').showModal()
$('close').onclick = () => $('dialog').close()
$('install').onclick = async () => {
  $('install').disabled = true
  $('message').textContent = 'Mengunduh model…'
  try {
    const lang = $('pack').value
    await request('install',JSON.stringify({lang}))
    await refresh()
    $('lang').value = lang
    $('message').textContent = language(lang) + ' siap digunakan.'
  } catch(e) { $('message').textContent = e.message }
  finally { $('install').disabled = false }
}
function toggle(a,b,state) {
  $(a).setAttribute('aria-pressed', String(!state))
  $(b).setAttribute('aria-pressed', String(state))
}
function mode(record) {
  if (busy) return
  mic = record
  player.pause()
  $('filePane').hidden = mic
  $('micPane').hidden = $('eco').hidden = !mic
  toggle('fileTab','micTab',mic)
  $('run').textContent = mic ? 'Mulai merekam' : 'Mulai transkripsi'
}
$('fileTab').onclick = () => mode(false)
$('micTab').onclick = () => mode(true)
function clearOutput() {
  output = null
  dirty = false
  $('cues').replaceChildren()
  $('text').textContent = $('confirmed').textContent = $('partial').textContent = ''
  $('count').textContent = '0 baris'
  $('info').textContent = 'Pemrosesan lokal'
  $('save').disabled = true
  $('empty').hidden = false
  $('live').hidden = $('text').hidden = $('cues').hidden = true
  draw()
}
function canReplace() {
  return !dirty || confirm('Buang suntingan yang belum diunduh?')
}
function selectFile(f) {
  if (!f || busy || !canReplace()) return
  file = f
  if (mediaURL) URL.revokeObjectURL(mediaURL)
  mediaURL = URL.createObjectURL(f)
  player.src = mediaURL
  $('name').textContent = f.name
  $('preview').hidden = false
  $('drop').hidden = true
  clearOutput()
  statusMsg('Media dipilih · ' + (f.size/1048576).toFixed(1) + ' MB')
}
$('file').onchange = e => { selectFile(e.target.files[0]); e.target.value = '' }
$('change').onclick = () => $('file').click()
$('drop').tabIndex = 0
$('drop').onkeydown = e => { if (e.key === 'Enter') $('file').click() }
$('drop').ondragover = e => { e.preventDefault(); $('drop').classList.add('over') }
$('drop').ondragleave = () => $('drop').classList.remove('over')
$('drop').ondrop = e => {
  e.preventDefault()
  $('drop').classList.remove('over')
  selectFile(e.dataTransfer.files[0])
}
const time = seconds => [Math.floor(seconds/60),Math.floor(seconds%60)].map(n=>String(n).padStart(2,'0')).join(':')
function draw() {
  duration = Math.max(output?.cues.at(-1)?.end || 0, !mic && Number.isFinite(player.duration) ? player.duration : 0)
  $('track').replaceChildren()
  $('playhead').style.left = '0'
  $('ruler').replaceChildren(...Array.from({length:5},(_,i)=>{
    const label=document.createElement('span')
    label.textContent = time((duration || 60)*i/4)
    return label
  }))
  if (output && duration) for(const cue of output.cues) {
    const mark = document.createElement('i')
    mark.style.left = 100*cue.start/duration + '%'
    mark.style.width = 100*(cue.end-cue.start)/duration + '%'
    $('track').append(mark)
  }
}
function seek(seconds) {
  if (!file || mic || !Number.isFinite(player.duration)) return
  player.currentTime = seconds
  player.play().catch(e=>statusMsg(e.message,true))
}
$('timeline').onclick = e => {
  const box = $('timeline').getBoundingClientRect()
  seek((e.clientX-box.left)/box.width * duration)
}
player.onloadedmetadata = draw
player.ontimeupdate = () => {
  if (mic || !duration) return
  $('playhead').style.left = Math.min(100,100*player.currentTime/duration)+'%'
  if (output) output.cues.forEach((c,i)=>{
    $('cues').children[i].classList.toggle('active', c.start<=player.currentTime && player.currentTime<c.end)
  })
}
function tab(showText) {
  textual = showText
  toggle('cueTab','textTab',textual)
  $('text').hidden = !output || !textual
  $('cues').hidden = !output || textual
}
$('cueTab').onclick = () => tab(false)
$('textTab').onclick = () => tab(true)
function changed(cue) {
  dirty = true
  cue.words = []
  output.text = output.cues.map(c=>c.text.replaceAll('\n',' ')).join('\n')
  $('text').textContent = output.text
}
function show(result) {
  output = result
  $('empty').hidden = $('live').hidden = true
  $('save').disabled = false
  $('info').textContent = language(result.lang) + (result.probability == null ? '' : ' · '+Math.round(result.probability*100)+'%')
  $('count').textContent = result.cues.length + ' baris'
  $('text').textContent = result.text
  $('cues').replaceChildren(...result.cues.map((c,i)=>{
    const row = document.createElement('div')
    row.className = 'cue'
    const index = document.createElement('button')
    index.textContent = i+1
    index.title = 'Putar dari sini'
    index.disabled = mic
    index.onclick = () => seek(c.start)
    const times = document.createElement('div')
    for(const side of ['start','end']){
      const input = document.createElement('input')
      input.type='number'; input.step='0.01'; input.min='0'
      input.setAttribute('aria-label',(side==='start'?'Awal':'Akhir')+' detik baris '+(i+1))
      input.value = c[side].toFixed(3)
      input.onchange = () => {
        const t = input.valueAsNumber
        if (!Number.isFinite(t) || t<0 || (side==='start'?t>=c.end:t<=c.start)){
          input.value = c[side]; statusMsg('Waktu akhir harus setelah waktu awal.',true); return
        }
        c[side]=t; changed(c); draw()
      }
      times.append(input)
    }
    const area=document.createElement('textarea')
    area.setAttribute('aria-label','Subtitle '+(i+1))
    area.value=c.text
    area.oninput=()=>{c.text=area.value; changed(c)}
    row.append(index,times,area)
    return row
  }))
  draw()
  tab(textual)
  if (result.probability != null && result.probability < 0.5) {
    statusMsg('Bahasa kurang pasti. Periksa hasil atau pilih bahasa manual.', true)
  } else statusMsg('Selesai · waktu dalam detik')
}
$('save').onclick = async () => {
  const format = $('format').value.toLowerCase()
  try {
    const blob = await request('export', JSON.stringify({...output,format}))
    const link=document.createElement('a')
    link.href=URL.createObjectURL(blob)
    link.download=stem+'.'+format
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),10000)
    dirty=false
  } catch(e) { statusMsg(e.message,true) }
}
function lock(state) {
  busy=state
  for(const el of document.querySelectorAll('.source input,.source select,.source button:not(#run),#models')) el.disabled=state
  $('run').classList.toggle('stop',state)
  $('run').disabled=false
  if (!state) mode(mic)
}
async function fromFile() {
  $('run').textContent='Batalkan'
  stem=file.name.replace(/\.[^.]+$/,'')
  statusMsg('Menyiapkan media…')
  const poll=setInterval(async()=>{
    try { const s=await request('status'); if (busy && s.progress) statusMsg(s.progress) } catch {}
  },750)
  try { show(await request('file',file,{'X-Options':encodeURIComponent(JSON.stringify(settings()))})) }
  finally { clearInterval(poll); lock(false) }
}
function connectText(words) {
  return words.map(w=>(w.join?'':' ')+w.text).join('')
}
function receive(data) {
  if (data.lang !== 'auto') $('info').textContent = language(data.lang)
  for(const e of data.events) {
    if(e.type==='commit' || e.type==='replace') {
      $('confirmed').textContent = (e.type==='replace'?'':$('confirmed').textContent)+connectText(e.words)
      $('partial').textContent=''
    }
    if(e.type==='partial') $('partial').textContent=connectText([...e.open,...e.tail])
    if(e.type==='eou') $('micNote').textContent=(e.p>0.5?'Akhir kalimat':'Jeda')+' · '+time(e.at)
  }
  $('live').scrollTop=$('live').scrollHeight
}
async function cleanup(s) {
  s.stream?.getTracks().forEach(t=>t.stop())
  if (s.ctx && s.ctx.state!=='closed') await s.ctx.close()
  if (s.id) await request('abort','',{'X-Session':s.id}).catch(()=>{})
  if (running===s) {
    running=null
    $('micNote').textContent='Mikrofon tidak aktif'
    lock(false)
  }
}
async function record() {
  const s=running={chain:Promise.resolve(),samples:0,pending:0}
  $('run').disabled=true
  try {
    if(!navigator.mediaDevices?.getUserMedia) throw Error('Buka Studio di 127.0.0.1 dengan browser yang mendukung mikrofon.')
    $('clock').textContent='00:00'
    s.ctx=new AudioContext({sampleRate:16000})
    await s.ctx.resume()
    s.stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true}})
    await s.ctx.audioWorklet.addModule('/mic.js')
    s.node=new AudioWorkletNode(s.ctx,'capture',{channelCount:1,channelCountMode:'explicit'})
    s.id=(await request('start',JSON.stringify(settings()))).session
    stem='mikrofon-'+Date.now()
    $('live').hidden=false; $('empty').hidden=true
    $('micNote').textContent='Mendengarkan…'
    $('run').textContent='Hentikan & proses'
    $('run').disabled=false
    statusMsg('Merekam · audio tetap di perangkat')
    s.flushed=new Promise(resolve=>{s.flush=resolve})
    s.node.port.onmessage=({data})=>{
      if(data===null){s.flush();return}
      if(s.failed) return
      s.samples+=data.length
      $('clock').textContent=time(s.samples/16000)
      Array.from($('meter').children).forEach((bar,i)=>{
        bar.style.height=(4+Math.min(62,Math.abs(data[Math.floor(i*data.length/28)])*330))+'px'
      })
      if(++s.pending>100) {
        s.failed=true
        statusMsg('CPU tertinggal. Gunakan mode hemat CPU atau transkripsi file.',true)
        cleanup(s);return
      }
      s.chain=s.chain.then(async()=>{
        if(s.failed) return
        receive(await request('pcm',data,{'X-Session':s.id}))
        s.pending--
      }).catch(err=>{s.failed=true;statusMsg(err.message,true);return cleanup(s)})
    }
    s.ctx.createMediaStreamSource(s.stream).connect(s.node).connect(s.ctx.destination)
    s.stream.getAudioTracks()[0].onended=()=>{if(s===running && !s.stopping) stop(s).catch(e=>statusMsg(e.message,true))}
  } catch(e) {await cleanup(s);throw e}
}
async function stop(s) {
  s.stopping=true
  $('run').disabled=true
  statusMsg('Menyelesaikan transkrip…')
  try {
    s.node.port.postMessage('flush')
    await Promise.race([s.flushed,new Promise((_,reject)=>setTimeout(()=>reject(Error('Mikrofon tidak merespons')),3000))])
    s.stream.getTracks().forEach(t=>t.stop())
    await s.chain
    if(s.failed) return
    const result=await request('finish','',{'X-Session':s.id})
    s.id=null
    show(result)
  } finally {await cleanup(s)}
}
$('run').onclick=async()=>{
  try {
    if(busy) {
      if(mic) await stop(running)
      else await request('cancel')
      return
    }
    if(!mic && !file) return $('file').click()
    if(!canReplace()) return
    clearOutput()
    player.pause()
    lock(true)
    if(mic) await record()
    else await fromFile()
  } catch(e) {statusMsg(e.message,true)}
}
window.addEventListener('pagehide',()=>{
  if(running?.id) fetch('/abort',{method:'POST',keepalive:true,headers:{'X-Studio':key,'X-Session':running.id}})
})
for(const h of [8,13,23,17,33,49,27,43,62,36,21,32,50,26,16,28,19,12,7]){
  const bar=document.createElement('i');bar.style.height=h+'px';document.querySelector('.wave').append(bar)
}
for(let i=0;i<28;i++) $('meter').append(document.createElement('i'))
draw()
refresh().catch(e=>statusMsg(e.message,true))
