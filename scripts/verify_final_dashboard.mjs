import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import vm from 'node:vm';

// No packages required. This checks arithmetic and script behavior, not a real browser.
export function verify(root=fileURLToPath(new URL('../',import.meta.url))) {
  const html=readFileSync(resolve(root,'dashboard-prototype.html'),'utf8');
  const raw=readFileSync(resolve(root,'dashboard_browser_data.js'),'utf8');
  assert(raw.startsWith('window.DASHBOARD_DATA='),'Missing bundle prefix');
  const data=JSON.parse(raw.slice('window.DASHBOARD_DATA='.length).trim().replace(/;$/,''));
  const passed=[];
  const check=(name,fn)=>{fn();passed.push(name);};
  const sum=(rows,index)=>rows.reduce((n,row)=>n+row[index],0);
  const fmt=n=>n.toLocaleString('en-US');
  const pct=(a,b)=>b?(100*a/b).toFixed(1)+'%':'N/A';
  check('Scope totals reconcile with the final handoff baselines',()=>{
    assert.equal(data.allNotes,3137735);assert.equal(data.classifiedNotes,985734);
    assert.equal(sum(data.scopeDaily,2),3137735);assert.equal(sum(data.noteDaily,2),985734);
    assert.equal(sum(data.scopeDaily.filter(r=>r[1]==='classified'),2),985734);
    assert.equal(pct(data.classifiedNotes,data.allNotes),'31.4%');
  });
  check('Every daily group reconciles its numerators, denominators, and rating categories',()=>{
    for(const r of data.requestDaily){assert.equal(r[2],r[3]+r[5]);assert(r[4]>=0&&r[4]<=r[3]);}
    for(const r of data.noteDaily){
      assert.equal(r[4]+r[5]+r[6],r[7]);assert(r[3]<=r[2]&&r[8]<=r[2]&&r[9]<=r[8]);
      assert.equal(r[11].length,r[9]);assert(r[11].every(x=>Number.isFinite(x)&&x>=0&&x<=168));
    }
  });
  check('Default independent arithmetic matches the recorded baseline',()=>{
    const r=data.requestDaily.filter(r=>r[0]==='Standard'&&r[1]>='2026-09-07'&&r[1]<='2026-09-30');
    assert.deepEqual([sum(r,3),sum(r,4),sum(r,5)],[6372,3398,3004]);
    assert.equal(pct(sum(r,4),sum(r,3)),'53.3%');
    assert.deepEqual([sum(data.noteDaily,3),sum(data.noteDaily,8),sum(data.noteDaily,9)],[846885,863998,145774]);
  });

  // Small document substitute: enough to execute the real dashboard scripts and handlers.
  // It deliberately does not claim to validate browser layout, focus, or accessibility.
  const elements=new Map();
  function el(id){
    if(elements.has(id))return elements.get(id);
    let markup='',children=[];
    const e={value:'',hidden:false,textContent:'',dataset:{},checked:false,
      setAttribute(k,v){this[k]=v;},focus(){},click(){this.onclick?.();},
      get innerHTML(){return markup;},set innerHTML(v){
        markup=v;children=[];
        if(id==='topics')children=[...v.matchAll(/value="(\d+)"/g)].map(m=>({value:m[1],checked:false}));
        if(id==='weekChart')children=[...v.matchAll(/data-week="(\d+)"/g)].map(m=>({dataset:{week:m[1]},focus(){}}));
        if(id==='noteResults')children=[...v.matchAll(/data-topic="(\d+)"/g)].map(m=>({dataset:{topic:m[1]}}));
      },
      querySelectorAll(s){return s==='input:checked'?children.filter(x=>x.checked):children;},
      querySelector(s){const n=s.match(/(?:value|data-week)="(\d+)"/)?.[1];return children.find(x=>x.value===n||x.dataset?.week===n);}
    };
    elements.set(id,e);return e;
  }
  for(const m of html.matchAll(/<[^>]*\bid="([^"]+)"[^>]*>/g))el(m[1]).value=m[0].match(/\bvalue="([^"]*)"/)?.[1]||'';
  el('feed').value='Standard';
  const context={window:{},document:{getElementById:el}};
  vm.createContext(context);vm.runInContext(raw,context);
  vm.runInContext([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]).join('\n'),context);
  const cardValues=id=>[...el(id).innerHTML.matchAll(/<strong>([^<]*)<\/strong>/g)].map(m=>m[1]);
  const expectRequests=(feed,start,end)=>{
    const r=data.requestDaily.filter(r=>r[0]===feed&&r[1]>=start&&r[1]<=end);
    const n=sum(r,3),k=sum(r,4);
    assert.deepEqual(cardValues('requestCards'),[pct(k,n),fmt(n),fmt(n-k)]);
  };
  const expectNotes=indices=>{
    const r=data.noteDaily.filter(r=>(!indices.length||indices.includes(r[1]))&&r[0]>=el('noteStart').value&&r[0]<=el('noteEnd').value);
    assert.deepEqual(cardValues('noteCards'),[fmt(sum(r,2)),fmt(sum(r,3)),pct(sum(r,9),sum(r,8))]);
  };
  check('Both tabs switch and default summary cards match independent calculations',()=>{
    expectRequests('Standard','2026-09-07','2026-09-30');expectNotes([]);
    el('noteTab').click();assert(!el('notes').hidden&&el('requests').hidden);
    el('reqTab').click();assert(!el('requests').hidden&&el('notes').hidden);
  });
  check('All feed controls, Request dates, invalid ranges, and reset work in simulation',()=>{
    for(const feed of ['Standard','Small','Large','XL']){
      el('feed').value=feed;el('feed').onchange();expectRequests(feed,'2026-09-07','2026-09-30');
    }
    el('reqEnd').value='2026-09-14';el('reqEnd').onchange();expectRequests('XL','2026-09-07','2026-09-14');
    el('reqStart').value='2026-09-20';el('reqStart').onchange();assert(!el('reqWarning').hidden&&el('requestResults').hidden);
    el('resetReq').click();expectRequests('Standard','2026-09-07','2026-09-30');
  });
  const boxes=el('topics').querySelectorAll('input');
  check('Every single-topic selection and a multi-topic selection recalculate results',()=>{
    for(let i=0;i<boxes.length;i++){
      boxes.forEach((x,j)=>x.checked=i===j);el('topics').onchange();expectNotes([i]);
      assert(el('noteResults').innerHTML.includes('100.0%'));
      assert(!/NaN|Infinity/.test(el('noteResults').innerHTML));
    }
    boxes.forEach((x,i)=>x.checked=i<2);el('topics').onchange();expectNotes([0,1]);
    el('noteStart').value='2026-09-01';el('noteStart').onchange();expectNotes([0,1]);
  });
  check('Empty and invalid Notes selections clear stale findings and reset restores defaults',()=>{
    const emptyDay=data.scopeDaily.map(r=>r[0]).find(day=>!data.noteDaily.some(r=>r[0]===day&&r[1]===0));
    assert(emptyDay,'An empty selection fixture is required');
    boxes.forEach((x,i)=>x.checked=i===0);el('noteStart').value=emptyDay;el('noteEnd').value=emptyDay;el('noteEnd').onchange();
    assert.equal(el('noteInsights').innerHTML,'');assert(el('noteResults').innerHTML.includes('No classified Notes'));
    el('noteStart').value='2026-09-30';el('noteEnd').value='2026-09-01';el('noteEnd').onchange();
    assert.equal(el('noteResults').innerHTML,'');assert.equal(el('noteInsights').innerHTML,'');
    el('resetNotes').click();expectNotes([]);assert(el('noteInsights').innerHTML.includes('68.8%'));
  });
  return {method:'Independent arithmetic plus execution of real dashboard scripts with a simulated document',
    limitations:['No original row-level handoff was available for source reconciliation.','No live-browser, anonymous-access, layout, or availability acceptance is implied.'],
    sources:{html_sha256:createHash('sha256').update(html).digest('hex'),bundle_sha256:createHash('sha256').update(raw).digest('hex')},
    checks_passed:passed.length,checks:passed};
}

if(typeof process!=='undefined'&&process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
  console.log(JSON.stringify(verify(),null,2));
}
