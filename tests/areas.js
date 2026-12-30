/* Run by test_graph.py: node areas.js template.html payload.json. Prints what the page works out for sets of areas. */
const fs=require('fs'),[,,page,file]=process.argv;
const src=fs.readFileSync(page,'utf8').match(/\/\* Graph \*\/([\s\S]*?)\/\* Questions \*\//)[1];
new Function('d',`let S={lv:4,closed:[],skip:[1]};${src}
const sum=(p,k)=>p.reduce((a,i)=>a+E[i][k],0),chain=p=>p.every((i,k)=>!k||E[p[k-1]].v===E[i].u),closed=p=>chain(p)&&(!p.length||E[p[0]].u===D.base&&E[p.at(-1)].v===D.base);
const n=d.areas.length,all=(1<<n)-1||1;
/* Every area chosen: the same graph as the full one, so the same answers as networkx */
const t0=Date.now();use(restrict(d,all));
const whole={nodes:N.length,edges:E.length,base:D.ids[D.base],total:D.total,loop:D.loop,low:D.low,high:D.high,tour:sum(D.tour,'s'),far:sum(D.far,'s'),longest:sum(D.longest,'len'),
  between:D.between,meet:D.meet.map(m=>m.minutes),laps:D.laps.map(l=>[l.lift,l.per_hour]),critical:Object.fromEntries(D.critical.map(c=>[c.lift,c.lost])),
  easiest:Object.fromEntries(D.easiest.map(r=>[r.lift,r.level])),steep:D.steep.map(r=>r.percent),stops:D.picks.stops.map(s=>s[0]),ms:Date.now()-t0};
/* Each area alone, and each pair */
const parts=[];for(let m=1;m<all;m++){const bits=m.toString(2).split('1').length-1;if(bits>2)continue;use(restrict(d,m));
  const l=loop(4,[]),bad=[],ok=(k,v)=>{if(!v)bad.push(k)};
  ok('only chosen areas',E.every(e=>e.t==='walk'||(e.t==='run'?e.a&m:(e.a&m)===e.a)));ok('loop',Math.abs(l.m/1000-D.loop)<.06);
  ok('tour',closed(D.tour)&&[...l.on].every(i=>E[i].t!=='run'||D.tour.includes(i)));ok('day',closed(D.picks.path)&&D.picks.path.every(i=>E[i].r<=D.picks.level));
  ok('stops',D.picks.stops.every(s=>s[4]>s[3]&&s[4]<=D.picks.path.length));ok('far',D.far.length&&chain(D.far));ok('longest',D.longest.length&&chain(D.longest)&&D.longest.every(i=>E[i].t==='run'));
  ok('easiest',D.easiest.every(r=>chain(r.edges)&&r.edges.every(i=>E[i].t!=='lift'&&E[i].r<=r.level)));ok('lists',D.laps.length&&D.steep.length&&D.critical.length&&D.meet.length);
  ok('demo',D.demo[0]!==D.demo[1]&&route(...D.demo,4,[]));ok('terrain',D.terrain.z.length===D.terrain.w*D.terrain.h&&D.terrain.z.every(z=>z!=null));
  ok('ground',E.every(e=>e.p.every(([x,y])=>x>=D.terrain.x&&y>=D.terrain.y&&x<=D.terrain.x+D.terrain.step*D.terrain.w&&y<=D.terrain.y+D.terrain.step*D.terrain.h)));
  parts.push({areas:d.areas.filter((_,i)=>m>>i&1).map(a=>a.name),bad,total:D.total,loop:D.loop,apart:D.apart,base:N[D.base][3],stops:D.picks.stops.length})}
console.log(JSON.stringify({whole,parts}))`)(JSON.parse(fs.readFileSync(file)));
