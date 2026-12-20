const $ = id => document.getElementById(id);
const names = ['Slot','Skip','Relay'];
const colors = ['#ff974e','#9ed5b8','#a9b4ff','#ef97b4','#f2d279','#56c1cb','#d7a4ed','#c1db69'];
const programs = {
  pipeline: ['Eight samples pass through input, squaring and addition. The sum is 204.',4],
  ring: ['A single message circles the contexts 16 times.',1],
  euclid: ['Euclid’s algorithm finds the greatest common divisor of 156 and 84.',1],
  atomic: ['Two contexts use atomic exchange to guard a shared counter.',2],
  parallel: ['Each context squares and increments its own value 12 times.',1]
};
const clock = $('clock'), seek = $('seek'), play = $('play');
let runs, logic, current, limit, pos, timer, spacing;
const fmt = v => v.toLocaleString('en-US');
const word = v => v === 1 ? 'clock' : 'clocks';

function stop() {
  clearInterval(timer);
  timer = null;
  play.querySelector('span').textContent = 'Play';
  play.querySelector('path').setAttribute('d','M2 0 14 7 2 14Z');
}
function showClock(value) {
  pos = Math.max(0,Math.min(limit,Math.round(value)));
  clock.value = seek.value = pos;
  $('prev').disabled = pos===0;
  $('next').disabled = pos===limit;
  if (pos===limit) stop();
  const canvas = $('lane0');
  $('cursor').style.left = (canvas.offsetLeft + (pos+.5)*canvas.clientWidth/(limit+1))+'px';
  current.forEach(({events,cycles},i) => {
    const event = events.get(pos), el = $('pc'+i);
    el.style.color = event ? colors[event[1]] : '';
    el.innerHTML = event ? `C${event[1]} ${event[3]}<small>PC ${event[2]}</small>` :
      pos>=cycles ? 'Done' : 'Idle';
  });
}
function draw() {
  const count = +$('n').value;
  const pixels = window.devicePixelRatio || 1;
  const lane = count===1 ? 42 : count<=4 ? 18 : 12;
  const h = lane*count + 18, w = $('lane0').clientWidth;
  if (!w) return;
  spacing = w/(limit+1);
  const step = [5,10,20,25,50,100,200,250,500,1000,2000,5000].find(v => v*spacing >= 54);
  const ticks = [];
  for (let c=0;c<=limit && c*spacing<w-15;c+=step) ticks.push(c);
  $('ticks').innerHTML = ticks.map(c => `<span style="left:${(c+.5)*spacing}px">${c}</span>`).join('');
  current.forEach(({cycles,trace},i) => {
    const el = $('lane'+i);
    el.width = Math.round(w*pixels);
    el.height = Math.round(h*pixels);
    el.style.height = h+'px';
    const ctx = el.getContext('2d');
    ctx.scale(pixels,pixels);
    ctx.fillStyle = '#1e201e';
    ctx.fillRect(0,0,cycles*spacing,h);
    ctx.fillStyle = '#383b35';
    for (const tick of ticks) ctx.fillRect(Math.floor(tick*spacing),0,1,h);
    for (let t=1;t<count;t++) ctx.fillRect(0,8+t*lane,w,.65);
    for (const [c,tid] of trace) {
      ctx.fillStyle = colors[tid];
      ctx.fillRect(c*spacing,9+tid*lane,Math.max(1/pixels,spacing*.84),lane-2);
    }
    ctx.fillStyle = '#b7b6ad';
    ctx.fillRect(Math.min(w-1,cycles*spacing),0,1,h);
  });
  showClock(pos);
}
function compare(rows, n, mul, name) {
  const [slot,skip,relay] = current.map(r => r.cycles);
  function compareClocks(i,j) {
    const diff = current[i].cycles - current[j].cycles;
    if (!diff) return `${names[i]} and ${names[j]} tied at ${fmt(current[i].cycles)} clocks.`;
    return `${names[i]} used ${fmt(Math.abs(diff))} ${diff<0?'fewer':'more'} ${word(Math.abs(diff))} than ${names[j]}.`;
  }
  const entries = current.map(({cycles,trace},i) => {
    const {max_levels,cycles:total} = rows[i];
    const count = trace.length;
    return `<tr><th scope="row">${names[i]}</th><td class="${cycles===Math.min(slot,skip,relay)?'best':''}">${fmt(cycles)}</td>
      <td>${fmt(cycles-count)}</td><td>${(count/cycles).toFixed(3)}</td><td>${fmt(+total)}</td><td>${max_levels}</td></tr>`;
  });
  $('totals').innerHTML = entries.join('');
  $('finding').textContent = slot===skip && skip===relay
    ? `All three policies finished in ${fmt(slot)} clocks.`
    : compareClocks(1,0)+' '+compareClocks(2,1);
  $('note').textContent = `Underlines mark the shortest program runs. The suite totals span ${rows[0].cases} benchmarks for this configuration. Logic levels measure primitive depth. Actual clock frequency depends on synthesis and routing.`;
  const build = name==='ring' || name==='parallel';
  const args = name==='pipeline' ? ' --inputs 1 2 3 4 5 6 7 8' : name==='euclid' ? ' --inputs 156 84' : '';
  $('runNote').textContent = build ? 'The benchmark generator builds this program for each context count. Run the suite with Python 3.11 from the repository root.' :
    'Replay the Relay trace with Python 3.11 from the repository root. Change the policy to slot or skip for the other traces.';
  $('command').textContent = build ? 'python bench.py\npython gatecheck.py' :
    `python simulate.py programs/${name}.asm${args} --contexts ${n} --mul ${mul} --policy relay --trace`;
}

function configure() {
  stop();
  const name = $('program').value, mul = $('mul').value;
  const [example, minimum] = programs[name];
  for (const option of $('n').options) option.disabled = +option.value < minimum;
  if (+$('n').value < minimum) $('n').value = minimum;
  const n = +$('n').value;
  $('example').textContent = example;
  $('legend').innerHTML = colors.slice(0,n).map((color,i) =>
    '<span><i style="background:'+color+'"></i>C'+i+'</span>').join('');
  const rows = names.map(policy => logic.find(row => +row.n===n && row.mul===mul && row.policy===policy.toLowerCase()));
  current = names.map(policy => {
    const run = runs[[name,n,mul,policy.toLowerCase()].join('-')];
    return {...run, events:new Map(run.trace.map(e => [e[0],e]))};
  });
  limit = Math.max(...current.map(r=>r.cycles))-1;
  pos = Math.min(limit,24);
  seek.max = clock.max = limit;
  $('lanes').innerHTML = current.map(({cycles},i) =>
    '<div class="policy"><div><h3>'+names[i]+'</h3><span class="length">'+fmt(cycles)+'<span> clocks</span></span></div>'+
    '<canvas id="lane'+i+'" role="img" aria-label="'+names[i]+' instructions by context and clock"></canvas>'+
    '<div class="readout" id="pc'+i+'"></div></div>').join('');
  for (const canvas of document.querySelectorAll('canvas')) {
    const scrub = e => {
      stop();
      showClock(Math.floor((e.clientX-canvas.getBoundingClientRect().left)/spacing));
    };
    canvas.onpointerdown = e => { canvas.setPointerCapture(e.pointerId); scrub(e) };
    canvas.onpointermove = e => { if (canvas.hasPointerCapture(e.pointerId)) scrub(e) };
  }
  compare(rows,n,mul,name);
  draw();
}

async function load() {
  const [a,b] = await Promise.all([fetch('traces.json'),fetch('logic.csv')]);
  if (!a.ok || !b.ok) throw Error('Missing results');
  runs = await a.json();
  const [header,...lines] = (await b.text()).trim().split(/\r?\n/);
  const keys = header.split(',');
  logic = lines.map(row => Object.fromEntries(row.split(',').map((v,i)=>[keys[i],v])));
  $('loading').textContent = '';
  $('lab').hidden = false;
  configure();
  for (const el of document.querySelectorAll('select')) el.onchange = configure;
  play.onclick = () => {
    if (timer) return stop();
    if (pos===limit) showClock(0);
    play.querySelector('span').textContent = 'Pause';
    play.querySelector('path').setAttribute('d','M2 0h4v14H2ZM9 0h4v14H9Z');
    timer = setInterval(() => showClock(pos+1), 65);
  };
  $('prev').onclick = () => {stop(); showClock(pos-1)};
  $('next').onclick = () => {stop(); showClock(pos+1)};
  seek.oninput = () => {stop(); showClock(+seek.value)};
  clock.onfocus = stop;
  clock.onchange = () => {stop(); showClock(+clock.value)};
  document.addEventListener('visibilitychange', () => {if (document.hidden) stop()});
  new ResizeObserver(draw).observe($('ticks'));
}
load().catch(() => {
  $('lab').hidden = true;
  $('loading').textContent = 'Could not read the traces. Reload the page or open the program results below.';
});
