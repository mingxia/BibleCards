import assert from 'node:assert/strict';
import {splitText} from '../app/reader-core.mjs';
for(const t of ['你好。世界！','？！','他说：“你好。”\n然后离开。','甲'.repeat(200),'甲，'.repeat(100),'😀'.repeat(90),'甲\n'.repeat(90),'']) assert.equal(splitText(t).join(''),t);
console.log('8 text preservation cases passed');

import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {resolveTopicLibrary,readingCard,sequentialTarget,continuousTarget} from '../app/reader-core.mjs';
const raw=readFileSync(new URL('../public/data/bible-cards.json',import.meta.url));
const bible=JSON.parse(raw);
const formalRaw=readFileSync(new URL('../public/data/topic-library.json',import.meta.url));
const formal=JSON.parse(formalRaw);
assert.equal(createHash('sha1').update('blob '+formalRaw.length+'\0').update(formalRaw).digest('hex'),'7118114abff999cb2bb795d46b15f8b314e5bd65');
assert.equal(createHash('sha1').update('blob '+raw.length+'\0').update(raw).digest('hex'),formal.localization.bibleBlobSha);
const library=resolveTopicLibrary(bible,formal);
assert.equal(library.topics.length,37);
assert.equal(library.passages.size,620);
let rowCount=0,partial=0;
for(const passage of formal.passages){
  const id=passage.id;
  const slices=formal.localization.passageMappings[id].slices;
  const expected=slices.flatMap(({cardId,rowIndices})=>rowIndices.map(i=>bible.cards[cardId][7][i]));
  const rendered=readingCard(bible,library,id);
  assert.deepEqual(rendered[7],expected,id);
  const spoken=rendered[7].flatMap(([,text])=>splitText(text)).join('');
  assert.equal(spoken,expected.map(r=>r[1]).join(''),id);
  rowCount+=expected.length;
  for(const {cardId,rowIndices} of slices)if(rowIndices.length!==bible.cards[cardId][7].length)partial++;
  for(const step of [-1,1]){
    const slice=step===1?slices.at(-1):slices[0];
    const row=step===1?slice.rowIndices.at(-1):slice.rowIndices[0];
    const adjacent=row+step;
    const same=adjacent>=0&&adjacent<bible.cards[slice.cardId][7].length;
    const next=sequentialTarget(bible,library,id,step);
    assert.equal(next.target,same?slice.cardId:(slice.cardId+step+bible.cards.length)%bible.cards.length);
    if(same){
      const count=bible.cards[slice.cardId][7].slice(0,step===1?adjacent:adjacent+1).reduce((n,r)=>n+splitText(r[1]).length,0);
      assert.equal(next.anchor,step===1?count:count-1);
    }
  }
}
assert.equal(rowCount,2850);
assert.equal(partial,321);
let relations=0;
for(const t of library.topics){
  for(let i=0;i<t.passageIds.length;i++){
    assert.equal(continuousTarget(bible,library,t.passageIds[i],t.id),t.passageIds[i+1]??null);
    relations++;
  }
}
assert.equal(relations,732);
assert.equal(continuousTarget(bible,library,bible.cards.length-1,'all'),0);
assert.equal(readingCard(bible,library,0),bible.cards[0]);
assert.equal(continuousTarget(bible,library,formal.passages[0].id,'all'),null);
assert.throws(()=>resolveTopicLibrary(bible,{...formal,status:'provisional'}));
const corrupt=structuredClone(formal);
const first=corrupt.passages[0].id;corrupt.localization.passageMappings[first].slices[0].rowIndices=[999];
assert.throws(()=>resolveTopicLibrary(bible,corrupt));
console.log('620 exact passage displays and speech streams, 2,850 rows, 321 partial slices, 1,240 horizontal boundary transitions, 732 continuous relations checked');

// Exercise the new worker lifecycle without depending on browser automation.
import vm from 'node:vm';
const workerSource=readFileSync(new URL('../public/sw.js',import.meta.url),'utf8');
function mockWorker(failedPath){
  const listeners={},stores=new Map([['biblecards-old',new Map()]]);
  let skipped=false,claimed=false,offline=false;
  const keyOf=k=>typeof k==='string'?new URL(k,'https://example.test').pathname:new URL(k.url).pathname;
  const caches={
    async open(name){if(!stores.has(name))stores.set(name,new Map());const storage=stores.get(name);return{put:async(k,v)=>storage.set(keyOf(k),v),match:async k=>storage.get(keyOf(k))?.clone()}},
    async keys(){return [...stores.keys()]},async delete(name){return stores.delete(name)}
  };
  const fetch=async k=>{
    const path=keyOf(k);
    if(offline)throw Error('offline');
    if(path===failedPath)return new Response('',{status:404});
    if(path==='/')return new Response('<script src="/_next/static/app.js"></script>');
    return new Response(path.startsWith('/data/')?'{}':'asset',{headers:{'content-type':path.startsWith('/data/')?'application/json':'text/plain'}});
  };
  const self={location:{origin:'https://example.test'},addEventListener:(name,fn)=>listeners[name]=fn,
    skipWaiting:async()=>{skipped=true},clients:{claim:async()=>{claimed=true}}};
  vm.runInNewContext(workerSource,{self,caches,fetch,Response,URL,Error});
  const dispatch=(name,request)=>new Promise((resolve,reject)=>{listeners[name]({request,waitUntil:p=>p.then(resolve,reject),respondWith:p=>p.then(resolve,reject)})});
  return {dispatch,stores,skipped:()=>skipped,claimed:()=>claimed,goOffline:()=>{offline=true}};
}
const broken=mockWorker('/data/topic-library.json');
await assert.rejects(broken.dispatch('install'));
assert.equal(broken.skipped(),false);
assert(broken.stores.has('biblecards-old'));
const worker=mockWorker();
await worker.dispatch('install');assert(worker.skipped());
await worker.dispatch('activate');assert(worker.claimed());
assert(!worker.stores.has('biblecards-old'));
worker.goOffline();
const offlineRequest=path=>worker.dispatch('fetch',{method:'GET',mode:'cors',url:'https://example.test'+path});
for(const path of ['/data/bible-cards.json','/data/daily.json','/data/topic-library.json'])assert.equal(await (await offlineRequest(path)).text(),'{}');
assert.equal((await offlineRequest('/data/topics.json')).type,'error');
assert.equal((await offlineRequest('/data/missing.json')).type,'error');
console.log('Offline worker: complete precache, failed-install isolation, old cache removal and no legacy/data-to-HTML fallback checked');

import {resolveDailyLibrary} from '../app/reader-core.mjs';
const dailyRaw=readFileSync(new URL('../public/data/daily.json',import.meta.url));
assert.equal(createHash('sha1').update('blob '+dailyRaw.length+'\0').update(dailyRaw).digest('hex'),'fbf8a8306eeccdce0eb3a67458d33bb5431351da');
const dailyJson=JSON.parse(dailyRaw), daily=resolveDailyLibrary(bible,dailyJson);
assert.equal(daily.entries.length,732);
assert.equal(daily.segments.size,5712);
let dailyRows=0,dailyExceptions=0;
for(const e of dailyJson.entries){
  const entry=daily.entries.find(x=>x.date===e.date&&x.period===e.period);
  assert.equal(entry.segmentIds.length,e.groups.length);
  for(const [position,g] of e.groups.entries()){
    const id=entry.segmentIds[position],segment=daily.segments.get(id),card=readingCard(bible,library,id,daily);
    const expected=g.rows.map(([i,j])=>bible.cards[i][7][j]);
    assert.deepEqual(card[7],expected,id);
    assert.equal(card[7].flatMap(([,text])=>splitText(text)).join(''),expected.map(r=>r[1]).join(''),id);
    if(g.combinedBoundaries){assert(segment.combinedBoundary);assert.notEqual(segment.mark,segment.requestedMark);dailyExceptions++;}
    else{assert(!segment.combinedBoundary);assert.equal(segment.mark,segment.requestedMark);}
    dailyRows+=expected.length;
  }
}
assert.equal(dailyRows,7728);assert.equal(dailyExceptions,6);
assert.equal(readingCard(bible,library,'daily:01-01:morning:0'),undefined);
assert.throws(()=>resolveDailyLibrary(bible,[]));
for(const mutate of [
  d=>d.entries[0].groups[0].rows.push([0,0]),
  d=>d.entries[0].groups[0].rows.reverse(),
  d=>d.entries[0].groups.pop(),
  d=>d.entries.reverse(),
  d=>delete d.entries.find(e=>e.date==='01-23'&&e.period==='evening').groups[2].combinedBoundaries,
  d=>d.localization.bibleBlobSha='incorrect',
]){
  const broken=structuredClone(dailyJson);mutate(broken);assert.throws(()=>resolveDailyLibrary(bible,broken));
}
console.log('Daily Light: 732 entries, 5,712 exact ordered groups, 7,728 rendered/speech rows and 6 disclosed combined boundaries; corruption rejected');
