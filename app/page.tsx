'use client';
import type React from 'react';
import { splitText, resolveTopicLibrary, resolveDailyLibrary, readingCard, sequentialTarget, continuousTarget } from './reader-core.mjs';
import type { ReadingTarget, ResolvedLibrary, ResolvedDailyLibrary, DailyEntry } from './reader-core.mjs';
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { BookOpen, CalendarDays, ChevronDown, ChevronLeft, ChevronRight, Heart, LocateFixed, Settings2, Shuffle, X } from 'lucide-react';

type Verse = [string, string];
type Book = [string, string];
type BibleCard = [number,number,string,string,number,number,boolean,Verse[]];
type Bible = {books:Book[];cards:BibleCard[];source:string;paragraphCount:number};
type Dialog = 'guide'|'scope'|'settings'|'locate'|'daily'|'stats'|'favourites'|null;
type Context = {kind:'normal'}|{kind:'daily';date:string|null;entryDate:string;period:'morning'|'evening';indices:string[];position:number;returnTarget:ReadingTarget;returnAnchor:number};
const TOPIC_POSITION = 'biblecards.topic-position.v1';
const ADDRESS = 'biblecards.address.v1';
const sentences=(card:BibleCard)=>card[7].flatMap(([verse,text])=>splitText(text).map((text,i)=>({verse,text,first:i===0})));
const GUIDE = 'biblecards.guide.v1';
const PROGRESS = 'biblecards.progress.v8';
const CONFIG = 'biblecards.settings.v8';
const STATS = 'biblecards.study.v8';
const FAVS = 'biblecards.favorites.v8';
const COMPLETED = 'biblecards.daily-completed.v8';
const verseNumbers=(label:string):number[]=>label.split(/[,，、]/).flatMap(part=>{const m=part.trim().match(/^(\d+)(?:\s*[-–—]\s*(\d+))?/);if(!m)return [];const a=Number(m[1]),b=Number(m[2]??m[1]);return b>=a&&b-a<200?Array.from({length:b-a+1},(_,i)=>a+i):[a]});
const dateKey = (d: Date) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
const monthDay = (d:Date) => dateKey(d).slice(5);
const read = <T,>(key:string,fallback:T):T => {try{const x=localStorage.getItem(key);return x?JSON.parse(x) as T:fallback}catch{return fallback}};
const formatSec = (n:number) => n<60?`${Math.floor(n)} 秒`:`${Math.floor(n/60)} 分 ${Math.floor(n%60)} 秒`;
const pickRandom = (pool:ReadingTarget[],current:ReadingTarget,history:ReadingTarget[]) => {
  if(!pool.length)return current;
  let candidates=pool.filter(id=>id!==current&&!history.includes(id));
  if(!candidates.length)candidates=pool.filter(id=>id!==current);
  if(!candidates.length)return pool[0];
  const arr = new Uint32Array(1);let index=0;
  if(typeof crypto!=='undefined'&&crypto.getRandomValues){crypto.getRandomValues(arr);index=arr[0]%candidates.length}
  else index=Math.floor(Math.random()*candidates.length);
  return candidates[index];
};

export default function Page(){
  const [bible,setBible]=useState<Bible|null>(null);
  const [library,setLibrary]=useState<ResolvedLibrary|null>(null);
  const topics=useMemo(()=>library?.topics??[],[library]);
  const [daily,setDaily]=useState<ResolvedDailyLibrary|null>(null);
  const [loadError,setLoadError]=useState('');
  const [target,setTarget]=useState<ReadingTarget>(0);
  const [scope,setScope]=useState('all');
  const [dialog,setDialog]=useState<Dialog>(null);
  const [category,setCategory]=useState('');
  const [context,setContext]=useState<Context>({kind:'normal'});
  const [fontSize,setFontSize]=useState(32);
  const [rate,setRate]=useState(0.9);
  const [morningTime,setMorningTime]=useState('07:00');
  const [eveningTime,setEveningTime]=useState('20:00');
  const [currentVerse,setCurrentVerse]=useState(-1);
  const [reading,setReading]=useState(false);
  const [paused,setPaused]=useState(false);
  const [continuous,setContinuous]=useState(false);
  const [anim,setAnim]=useState('');
  const [favourites,setFavourites]=useState<ReadingTarget[]>([]);
  const [history,setHistory]=useState<Record<string,number>>({});
  const [completed,setCompleted]=useState<string[]>([]);
  const [now,setNow]=useState<Date|null>(null);
  const [firstEntry,setFirstEntry]=useState(false);
  const [notice,setNotice]=useState('');
  const utterRef=useRef<SpeechSynthesisUtterance|null>(null);
  const tokenRef=useRef(0);
  const startedRef=useRef<number|null>(null);
  const historyRef=useRef<Record<string,number>>({});
  const positionRef=useRef({target:0 as ReadingTarget,scope:'all',context:{kind:'normal'} as Context});
  const recentRef=useRef<ReadingTarget[]>([]);
  const swipeRef=useRef<{x:number;y:number;time:number;longText:boolean;scrollTop:number;scrollLimit:number}|null>(null);
  const timerRef=useRef<number|undefined>(undefined);
  const passage=typeof target==='string'?library?.passages.get(target):undefined;
  const dailySegment=typeof target==='string'?daily?.segments.get(target):undefined;
  const current = bible?readingCard(bible,library,target,daily):undefined;
  const lines=useMemo(()=>current?sentences(current):[],[current]);
  const [anchor,setAnchor]=useState(0);
  const [located,setLocated]=useState(-1);
  const closeDialog=()=>{if(dialog==='guide'){try{localStorage.setItem(GUIDE,'true')}catch{}}setDialog(dialog==='stats'||dialog==='favourites'?'settings':null)};
  const [pages,setPages]=useState<number[][]>([]);
  const [queued,setQueued]=useState<ReadingTarget|null>(null);
  const [returnPoint,setReturnPoint]=useState<{target:ReadingTarget;anchor:number}|null>(null);
  const measureRef=useRef<HTMLDivElement>(null);
  const viewportRef=useRef<HTMLDivElement>(null);
  const movingRef=useRef(false);
  const moveTimer=useRef<number|undefined>(undefined);
  const returnTimer=useRef<number|undefined>(undefined);
  const pool=useMemo<ReadingTarget[]>(()=>!bible?[]:scope==='all'?bible.cards.flatMap((c,i)=>c[6]?[i]:[]):(topics.find(t=>t.id===scope)?.passageIds??[]),[bible,scope,topics]);
  useEffect(()=>{setQueued(pool.length?pickRandom(pool,target,recentRef.current):null)},[pool,target]);
  useLayoutEffect(()=>{
    const root=viewportRef.current,measure=measureRef.current;
    if(!root||!measure||!current)return;
    const calculate=()=>{
      const heights=Array.from(measure.children).map(e=>e.getBoundingClientRect().height);
      const gap=parseFloat(getComputedStyle(measure).rowGap)||0;
      const available=root.clientHeight;
      if(!available)return;
      const result:number[][]=[];let group:number[]=[],used=0;
      heights.forEach((h,i)=>{if(group.length&&used+gap+h>available){result.push(group);group=[];used=0}used+=h+(group.length?gap:0);group.push(i)});
      if(group.length)result.push(group);
      setPages(result);
    };
    calculate();if(typeof ResizeObserver==='undefined'){window.addEventListener('resize',calculate);return()=>window.removeEventListener('resize',calculate)}const observer=new ResizeObserver(calculate);observer.observe(root);observer.observe(measure);
    return()=>observer.disconnect();
  },[current,fontSize,context.kind]);
  const activeAnchor=reading&&currentVerse>=0?currentVerse:anchor;
  const pageNumber=Math.max(0,pages.findIndex(p=>p.includes(activeAnchor)));
  const visible=pages[pageNumber]??lines.map((_,i)=>i);
  useLayoutEffect(()=>{if(viewportRef.current)viewportRef.current.scrollTop=0},[current,pageNumber,context.kind]);
  const backCard=queued===null||!bible?null:readingCard(bible,library,queued);
  useEffect(()=>()=>{window.clearTimeout(moveTimer.current);window.clearTimeout(returnTimer.current)},[]);
  const activeTopic = topics.find(t=>t.id===scope);
  const scopeLabel = context.kind==='daily' ? (context.date?'今日':context.entryDate+' ')+(context.period==='morning'?'晨读':'晚读') : (activeTopic?.label??'全本圣经');

  useEffect(()=>{
    if('serviceWorker' in navigator){
      const alreadyControlled=Boolean(navigator.serviceWorker.controller);
      const onChange=()=>{if(alreadyControlled)window.location.reload()};
      navigator.serviceWorker.addEventListener('controllerchange',onChange);
      navigator.serviceWorker.register('/sw.js').catch(()=>{});
      return ()=>navigator.serviceWorker.removeEventListener('controllerchange',onChange);
    }
  },[]);
  useEffect(()=>{
    let gone=false;
    Promise.all([
      fetch('/data/bible-cards.json').then(r=>{if(!r.ok)throw new Error('中文圣经全文尚未入库');return r.arrayBuffer()}),
      fetch('/data/topic-library.json').then(r=>{if(!r.ok)throw new Error('正式主题库尚未入库');return r.arrayBuffer()}),
      fetch('/data/daily.json').then(r=>{if(!r.ok)throw new Error('晨晚读数据尚未入库');return r.arrayBuffer()})
    ]).then(async ([bytes,topicBytes,dailyBytes])=>{
      const b=JSON.parse(new TextDecoder().decode(bytes)) as Bible;
      const t=JSON.parse(new TextDecoder().decode(topicBytes));
      const d=JSON.parse(new TextDecoder().decode(dailyBytes));
      if(globalThis.crypto?.subtle){
        const gitBlobSha=async(data:ArrayBuffer)=>{
          const header=new TextEncoder().encode('blob '+data.byteLength+'\0');
          const contents=new Uint8Array(header.length+data.byteLength);contents.set(header);contents.set(new Uint8Array(data),header.length);
          return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-1',contents)),x=>x.toString(16).padStart(2,'0')).join('');
        };
        const [bibleSha,topicSha,dailySha]=await Promise.all([gitBlobSha(bytes),gitBlobSha(topicBytes),gitBlobSha(dailyBytes)]);
        if(bibleSha!==t.localization?.bibleBlobSha||topicSha!=='7118114abff999cb2bb795d46b15f8b314e5bd65'||dailySha!=='fbf8a8306eeccdce0eb3a67458d33bb5431351da')throw new Error('正式主题库、晨晚读或中文底本版本不一致');
      }
      if(gone)return;
      if(b.books.length!==66||b.cards.length!==16255)throw new Error('经文数据校验失败，未通过完整性检查');
      const resolved=resolveTopicLibrary(b,t);
      const dailyResolved=resolveDailyLibrary(b,d);
      setBible(b);setLibrary(resolved);setDaily(dailyResolved);
      const savedAddress=read<{book:number;chapter:number;first:string;part:number;verse:string;anchor:number;sentence?:boolean}|null>(ADDRESS,null);
      let restored=Math.min(b.cards.length-1,Math.max(0,read(PROGRESS,0)));
      if(savedAddress){const exact=b.cards.findIndex(c=>c[0]===savedAddress.book&&c[1]===savedAddress.chapter&&c[2]===savedAddress.first&&c[4]===savedAddress.part);const fallback=b.cards.findIndex(c=>c[0]===savedAddress.book&&c[1]===savedAddress.chapter&&c[7].some(v=>v[0]===savedAddress.verse));if(exact>=0||fallback>=0){restored=exact>=0?exact:fallback;const ls=sentences(b.cards[restored]);const v=ls.findIndex(v=>v.verse===savedAddress.verse);const a=savedAddress.anchor;setAnchor(savedAddress.sentence===true&&ls[a]?.verse===savedAddress.verse?a:Math.max(0,v))}}
      setTarget(restored);
      if(!read(GUIDE,false))setDialog('guide');
      const cfg=read(CONFIG,{fontSize:32,rate:0.9,morningTime:'07:00',eveningTime:'20:00',scope:'all'});
      setFontSize(Math.max(22,Math.min(42,Math.round(cfg.fontSize/2)*2)));setRate(cfg.rate);setMorningTime(cfg.morningTime);setEveningTime(cfg.eveningTime);const validScope=resolved.topics.find(t=>t.id===cfg.scope);setScope(validScope?.id??'all');
      const savedTopic=read<{id:string;anchor:number}|null>(TOPIC_POSITION,null);
      if(savedTopic&&validScope?.passageIds.includes(savedTopic.id)){const card=resolved.passages.get(savedTopic.id)?.card;if(card){setTarget(savedTopic.id);setAnchor(Math.max(0,Math.min(sentences(card).length-1,Number.isInteger(savedTopic.anchor)?savedTopic.anchor:0)))}}
      setFavourites(read<ReadingTarget[]>(FAVS,[]).filter(id=>typeof id==='number'?Number.isInteger(id)&&id>=0&&id<b.cards.length:(resolved.passages.has(id)||dailyResolved.segments.has(id))));const saved=read<Record<string,number>>(STATS,{});setHistory(saved);historyRef.current=saved;
      setCompleted(read(COMPLETED,[]));setNow(new Date());setFirstEntry(true);
    }).catch(e=>!gone&&setLoadError(String(e)));
    return ()=>{gone=true};
  },[]);
  useEffect(()=>{positionRef.current={target,scope,context};if(bible&&context.kind==='normal'&&typeof target==='number')localStorage.setItem(PROGRESS,JSON.stringify(target))},[target,scope,context,bible]);
  useEffect(()=>{if(!current||context.kind!=='normal')return;const a=reading&&currentVerse>=0?currentVerse:anchor;try{if(typeof target==='string'){localStorage.setItem(TOPIC_POSITION,JSON.stringify({id:target,anchor:a}));return}localStorage.removeItem(TOPIC_POSITION);localStorage.setItem(ADDRESS,JSON.stringify({book:current[0],chapter:current[1],first:current[2],part:current[4],verse:lines[a]?.verse??current[2],anchor:a,sentence:true}))}catch{}},[current,context,anchor,reading,currentVerse,lines,target]);
  useEffect(()=>{if(!bible)return;localStorage.setItem(CONFIG,JSON.stringify({fontSize,rate,morningTime,eveningTime,scope}))},[bible,fontSize,rate,morningTime,eveningTime,scope]);
  useEffect(()=>{const t=setInterval(()=>setNow(new Date()),60_000);return()=>clearInterval(t)},[]);

  const commitStudy=useCallback(()=>{
    const start=startedRef.current;startedRef.current=null;
    if(start===null)return;
    let begin=start;const end=Date.now();const h={...historyRef.current};
    while(begin<end){const d=new Date(begin);const midnight=new Date(d.getFullYear(),d.getMonth(),d.getDate()+1).getTime();const stop=Math.min(end,midnight);const key=dateKey(d);h[key]=(h[key]??0)+(stop-begin)/1000;begin=stop}
    historyRef.current=h;try{localStorage.setItem(STATS,JSON.stringify(h))}catch{}setHistory(h);
  },[]);
  const stopSpeech=useCallback(()=>{
    tokenRef.current++;
    commitStudy();
    utterRef.current=null;
    if(typeof window!=='undefined'&&'speechSynthesis' in window){try{speechSynthesis.cancel()}catch{}}
    setReading(false);setContinuous(false);setPaused(false);setCurrentVerse(-1);
  },[commitStudy]);
  useEffect(()=>{
    const onHide=()=>{if(document.visibilityState==='hidden'){stopSpeech()}};
    const interval=window.setInterval(()=>{if(startedRef.current!==null){commitStudy();if(document.visibilityState==='visible'&&speechSynthesis.speaking&&!speechSynthesis.paused)startedRef.current=Date.now()}},10000);
    document.addEventListener('visibilitychange',onHide);
    window.addEventListener('pagehide',commitStudy);
    return()=>{window.clearInterval(interval);document.removeEventListener('visibilitychange',onHide);window.removeEventListener('pagehide',commitStudy)};
  },[commitStudy,stopSpeech]);
  useEffect(()=>()=>{tokenRef.current++;try{speechSynthesis.cancel()}catch{}},[]);

  const showNotice=useCallback((msg:string)=>{
    setNotice(msg);if(timerRef.current)window.clearTimeout(timerRef.current);
    timerRef.current=window.setTimeout(()=>setNotice(''),3600);
  },[]);
  const changeTo=useCallback((next:ReadingTarget,direction:'left'|'right'|'up'|'down'='left',quiet=false,nextAnchor?:number)=>{
    const b=bible;if(!b)return;const card=readingCard(b,library,next,daily);if(!card)return;
    if(!quiet)stopSpeech();
    window.clearTimeout(moveTimer.current);movingRef.current=false;setReturnPoint(null);setLocated(-1);setAnchor(nextAnchor??(direction==='right'?Math.max(0,sentences(card).length-1):0));if(next!==positionRef.current.target)setPages([]);setTarget(next);setCurrentVerse(-1);setAnim('page-turn-'+direction);
    window.setTimeout(()=>setAnim(''),230);
  },[bible,library,daily,stopSpeech]);
  const closeDaily=useCallback(()=>{
    if(context.kind!=='daily')return;
    stopSpeech();setContext({kind:'normal'});setLocated(-1);setAnchor(context.returnAnchor);setPages([]);setTarget(context.returnTarget);
  },[context,stopSpeech]);
  const nextCard=useCallback((direction:'left'|'right'|'up'|'down')=>{
    if(!bible||movingRef.current)return;
    const c=positionRef.current;
    if(direction==='left'||direction==='right'){
      const p=pageNumber+(direction==='left'?1:-1);
      if(p>=0&&p<pages.length){stopSpeech();setAnchor(pages[p][0]);return}
    }
    if(c.context.kind==='daily'){
      const p=c.context.position+(direction==='right'||direction==='down'?-1:1);
      if(p<0||p>=c.context.indices.length){showNotice('当天的经文已经读完');return}
      setContext({...c.context,position:p});changeTo(c.context.indices[p],direction);return;
    }
    if(direction==='left'||direction==='right'){
      const next=sequentialTarget(bible,library,c.target,direction==='left'?1:-1);changeTo(next.target,direction,false,next.anchor);return;
    }
    if(queued===null||queued===c.target||!pool.includes(queued)){showNotice('当前范围暂无其他经文');return}
    const to=queued;
    stopSpeech();movingRef.current=true;
    setReturnPoint({target:c.target,anchor:activeAnchor});
    window.clearTimeout(returnTimer.current);
    setAnim('reveal-'+direction);
    moveTimer.current=window.setTimeout(()=>{
      recentRef.current=[to,...recentRef.current].slice(0,12);
      setLocated(-1);setTarget(to);setAnchor(0);setPages([]);setAnim('');movingRef.current=false;
      returnTimer.current=window.setTimeout(()=>setReturnPoint(null),5500);
    },window.matchMedia('(prefers-reduced-motion: reduce)').matches?0:340);
  },[bible,library,changeTo,showNotice,queued,pool,pageNumber,pages,activeAnchor,stopSpeech]);
  const speak=useCallback((startCard:ReadingTarget,startVerse:number,keepGoing:boolean)=>{
    if(!bible||movingRef.current)return;
    if(!('speechSynthesis' in window)||!('SpeechSynthesisUtterance' in window)){
      showNotice('当前浏览器不支持语音朗读');return;
    }
    stopSpeech();
    const myToken=tokenRef.current;
    let playContext=positionRef.current.context;
    setContinuous(keepGoing);setReading(true);setPaused(false);
    const speakPart=(cardIdx:ReadingTarget,verseIdx:number)=>{
      if(tokenRef.current!==myToken)return;
      const c=readingCard(bible,library,cardIdx,daily);if(!c){setReading(false);return}
      const verses=sentences(c);
      if(verseIdx>=verses.length){
        if(!keepGoing){stopSpeech();return}
        const ctx=playContext;
        let next:ReadingTarget|null;
        if(ctx.kind==='daily'){
          const p=ctx.position+1;
          if(p>=ctx.indices.length){stopSpeech();showNotice('今天的经文已听完');return}
          next=ctx.indices[p];playContext={...ctx,position:p};setContext(playContext);
        }else next=continuousTarget(bible,library,cardIdx,positionRef.current.scope);
        if(next===null){stopSpeech();showNotice('本主题经文已听完');return}
        setAnchor(0);setPages([]);setTarget(next);setAnim('page-turn-left');window.setTimeout(()=>setAnim(''),230);
        speakPart(next,0);return;
      }
      setAnchor(verseIdx);setCurrentVerse(verseIdx);
      const u=new SpeechSynthesisUtterance(verses[verseIdx].text);
      u.lang='zh-CN';u.rate=rate;
      const voices=speechSynthesis.getVoices();
      const preferred=voices.find(v=>v.lang.toLowerCase().startsWith('zh')&&v.localService)||voices.find(v=>v.lang.toLowerCase().startsWith('zh'));
      if(preferred)u.voice=preferred;
      utterRef.current=u;
      u.onstart=()=>{if(myToken===tokenRef.current&&document.visibilityState==='visible')startedRef.current=Date.now()};
      u.onend=()=>{if(myToken!==tokenRef.current)return;commitStudy();utterRef.current=null;speakPart(cardIdx,verseIdx+1)};
      u.onerror=e=>{if(myToken!==tokenRef.current)return;commitStudy();utterRef.current=null;stopSpeech();if(e.error!=='canceled'&&e.error!=='interrupted')showNotice(`朗读中断：${e.error}`)};
      try{speechSynthesis.resume();speechSynthesis.speak(u)}catch{stopSpeech();showNotice('语音服务暂时不可用')}
    };
    window.setTimeout(()=>speakPart(startCard,startVerse),120);
  },[bible,library,daily,rate,stopSpeech,commitStudy,showNotice]);
  const tapSentence=(i:number)=>{
    setLocated(-1);setAnchor(i);
    if(reading&&currentVerse===i&&!paused){tokenRef.current++;commitStudy();try{speechSynthesis.cancel()}catch{}utterRef.current=null;setPaused(true);return}
    speak(target,i,reading&&continuous);
  };
  // A sentence can exceed the viewport at the largest font size. In that
  // case a vertical drag scrolls that sentence before it can turn the card.
  const onSwipeStart=(e:React.TouchEvent)=>{
    const p=e.touches[0],root=viewportRef.current;
    if(e.touches.length!==1||movingRef.current||!p){swipeRef.current=null;return}
    const limit=root?Math.max(0,root.scrollHeight-root.clientHeight):0;
    swipeRef.current={x:p.clientX,y:p.clientY,time:Date.now(),longText:!!root&&root.contains(e.target as Node)&&limit>2,scrollTop:root?.scrollTop??0,scrollLimit:limit};
  };
  const onSwipeMove=(e:React.TouchEvent)=>{
    const origin=swipeRef.current,p=e.touches[0],root=viewportRef.current;
    if(!origin||!p||!root||!origin.longText||e.touches.length!==1)return;
    const dx=p.clientX-origin.x,dy=p.clientY-origin.y;
    if(Math.abs(dy)>Math.abs(dx)*1.85&&Math.abs(dy)>8)root.scrollTop=Math.max(0,Math.min(origin.scrollLimit,origin.scrollTop-dy));
  };
  const onSwipeEnd=(e:React.TouchEvent)=>{
    const origin=swipeRef.current;const p=e.changedTouches[0];swipeRef.current=null;
    if(!origin||!p)return;
    const dx=p.clientX-origin.x,dy=p.clientY-origin.y;
    if(origin.longText&&Math.abs(dy)>Math.abs(dx)*1.85&&Math.abs(dy)>8){
      if((dy<0&&origin.scrollTop<origin.scrollLimit-2)||(dy>0&&origin.scrollTop>2)){
        if(viewportRef.current)viewportRef.current.scrollTop=Math.max(0,Math.min(origin.scrollLimit,origin.scrollTop-dy));
        return;
      }
    }
    if(Date.now()-origin.time>1300)return;
    if(Math.abs(dx)>=65&&Math.abs(dx)>Math.abs(dy)*1.65)nextCard(dx<0?'left':'right');
    else if(Math.abs(dy)>=85&&Math.abs(dy)>Math.abs(dx)*1.85)nextCard(dy<0?'up':'down');
  };
  useEffect(()=>{
    const handler=(e:KeyboardEvent)=>{
      if(e.key==='Escape'&&dialog){e.preventDefault();if(dialog==='guide'){localStorage.setItem(GUIDE,'true');setDialog(null)}else setDialog(dialog==='stats'||dialog==='favourites'?'settings':null);return}
      if(dialog||e.target instanceof HTMLInputElement||e.target instanceof HTMLSelectElement)return;
      const dirs:Record<string,'left'|'right'|'up'|'down'>={ArrowLeft:'right',ArrowRight:'left',ArrowUp:'up',ArrowDown:'down'};
      if(dirs[e.key]){e.preventDefault();nextCard(dirs[e.key])}
      else if(e.key==='Escape')setDialog(null);
    };
    window.addEventListener('keydown',handler);return()=>window.removeEventListener('keydown',handler);
  },[nextCard,dialog]);
  const chooseTopic=(id:string)=>{
    stopSpeech();setScope(id);setCategory('');setDialog(null);
    if(id!=='all'){const pool=topics.find(t=>t.id===id)?.passageIds??[];if(pool.length)changeTo(pickRandom(pool,target,recentRef.current),'up')}else if(passage){changeTo(passage.first.cardId,'left',false,Math.max(0,sentences(bible!.cards[passage.first.cardId]).findIndex(v=>v.verse===bible!.cards[passage.first.cardId][7][passage.first.rowIndex][0])))}
  };
  const openDaily=(entry:DailyEntry,position:number,completionDate:string|null)=>{
    if(!entry.segmentIds[position])return;
    stopSpeech();setContext({kind:'daily',period:entry.period,date:completionDate,entryDate:entry.date,indices:entry.segmentIds,position,returnTarget:context.kind==='daily'?context.returnTarget:target,returnAnchor:context.kind==='daily'?context.returnAnchor:activeAnchor});
    window.clearTimeout(moveTimer.current);movingRef.current=false;setAnim('');setLocated(-1);setAnchor(0);if(target!==entry.segmentIds[position])setPages([]);setReturnPoint(null);setTarget(entry.segmentIds[position]);setDialog(null);setFirstEntry(false);
  };
  const startDaily=(period:'morning'|'evening')=>{
    const d=now??new Date();const entry=daily?.entries.find(x=>x.date===monthDay(d)&&x.period===period);
    if(!entry||!entry.segmentIds.length){showNotice('今天的晨晚读数据尚不可用');return}
    openDaily(entry,0,dateKey(d));
  };
  const finishDaily=()=>{
    if(context.kind==='daily'&&context.date){
      const key=`${context.date}-${context.period}`;
      const next=[...new Set([...completed,key])];setCompleted(next);localStorage.setItem(COMPLETED,JSON.stringify(next));
      closeDaily();showNotice('已记录本次晨晚读');return;
    }
    closeDaily();showNotice('已结束本次读经');
  };
  const openFavourite=(id:ReadingTarget)=>{
    const segment=typeof id==='string'?daily?.segments.get(id):undefined;
    if(segment){
      const entry=daily?.entries.find(e=>e.date===segment.date&&e.period===segment.period);
      if(entry)openDaily(entry,segment.position,null);
      return;
    }
    setContext({kind:'normal'});
    if(typeof id==='string')setScope(topics.find(t=>t.id===scope&&t.passageIds.includes(id))?.id??topics.find(t=>t.passageIds.includes(id))?.id??'all');
    changeTo(id);setDialog(null);
  };
  const toggleFavourite=()=>{
    const next=favourites.includes(target)?favourites.filter(x=>x!==target):[target,...favourites];
    setFavourites(next);localStorage.setItem(FAVS,JSON.stringify(next));
    showNotice(next.includes(target)?'已收藏这张卡片':'已取消收藏');
  };
  const navigateRef=(bk:number,ch:number,verse:number)=>{
    if(!bible)return;
    const found=bible.cards.findIndex(c=>c[0]===bk&&c[1]===ch&&c[7].some(v=>verseNumbers(v[0]).includes(verse)));
    if(found<0){showNotice('无法定位该节');return}
    setContext({kind:'normal'});changeTo(found);const v=sentences(bible.cards[found]).findIndex(v=>verseNumbers(v.verse).includes(verse));setAnchor(Math.max(0,v));setLocated(v);setDialog(null);
  };
  const [locateBook,setLocateBook]=useState(0);const [locateChapter,setLocateChapter]=useState(1);const [locateVerse,setLocateVerse]=useState(1);
  const chapters=bible?Array.from(new Set(bible.cards.filter(x=>x[0]===locateBook).map(x=>x[1]))):[];
  const availableVerses=bible?Array.from(new Set(bible.cards.filter(c=>c[0]===locateBook&&c[1]===locateChapter).flatMap(c=>c[7].flatMap(v=>verseNumbers(v[0]))))).sort((a,b)=>a-b):[];
  const openLocate=()=>{if(!current)return;setLocateBook(current[0]);setLocateChapter(current[1]);setLocateVerse(Number(current[2].match(/\d+/)?.[0]??1));stopSpeech();setDialog('locate')};
  const date=now??new Date();const today=dateKey(date);const currentTime=date.toTimeString().slice(0,5);
  const morningDue=currentTime>=morningTime&&currentTime<'12:00'&&!completed.includes(`${today}-morning`);
  const eveningDue=currentTime>=eveningTime&&!completed.includes(`${today}-evening`);
  const canPrompt=!reading&&!dialog&&firstEntry&&context.kind==='normal'&&(morningDue||eveningDue);
  const currentBook=current&&bible?bible.books[current[0]][1]:'';
  const mark=dailySegment?.mark??passage?.mark??(current?`${currentBook} ${current[1]}:${current[2]}${current[3]!==current[2]?'-'+current[3]:''}`:'');
  const isFavourite=favourites.includes(target);
  const scopeNames=[...new Set(topics.map(t=>t.category))];

  if(loadError)return <main className="loading"><div><h2>无法载入完整圣经资料</h2><p>{loadError}</p><p className="note">请检查正式主题库与中文圣经底本是否已完整部署。</p></div></main>;
  if(!bible||!current)return <main className="loading"><div><BookOpen size={44}/><p>正在准备经文卡片…</p></div></main>;
  return <main className={`app ${reading?'immersive':''}`}>
    <header className="header">
      <div className="header-title"><img className="brand-symbol" src="/icons/icon.svg" alt="" width={37} height={44}/><div><div className="brand-main">卡片圣经</div><div className="brand-sub">一张卡片，一段经文，一刻陪伴。</div></div></div>
      {reading&&<span className="status header-status">{paused?'已暂停':continuous?'连读中':'诵读中'}</span>}
      <div className="header-actions">
        {reading?<><button className="outlinebtn" onClick={stopSpeech}>结束</button></>:<>
          <button title="今日晨晚读" aria-label="今日晨晚读" className="iconbtn" onClick={()=>setDialog('daily')}><CalendarDays size={24}/></button>
          <button title="经文定位" aria-label="经文定位" className="iconbtn" onClick={openLocate}><LocateFixed size={23}/></button>
          <button title="设置及记录" aria-label="设置及记录" className="iconbtn" onClick={()=>setDialog('settings')}><Settings2 size={24}/></button>
        </>}
      </div>
    </header>
    {canPrompt&&<div className="banner" role="status"><strong>{morningDue?'早上好，今日晨读已经准备好。':'晚上好，今日晚读已经准备好。'}</strong><div className="action-row"><button className="solidbtn" onClick={()=>startDaily(morningDue?'morning':'evening')}>开始{morningDue?'晨读':'晚读'}</button><button className="outlinebtn" onClick={()=>setFirstEntry(false)}>稍后再说</button></div></div>}
    <section className="reading" aria-label="圣经阅读区域">
      <div className="edge-card" aria-hidden="true">{backCard&&context.kind==='normal'&&<><strong>{typeof queued==='string'?library?.passages.get(queued)?.mark:`${bible.books[backCard[0]][1]} ${backCard[1]}:${backCard[2]}`}</strong><p>{backCard[7][0]?.[1]}</p></>}</div>
      <article className={`card ${anim}`} style={{'--verse-size':`${fontSize}px`} as React.CSSProperties} onTouchStart={onSwipeStart} onTouchMove={onSwipeMove} onTouchEnd={onSwipeEnd} onTouchCancel={()=>{swipeRef.current=null}}>
        <div className="card-head"><div><div className="reference">{mark}</div>{dailySegment?.combinedBoundary&&<div className="note daily-boundary">原著：{dailySegment.requestedMark}；中文合并节完整保留</div>}</div><div className="card-controls">
          <button className={`seg ${reading&&!continuous?'active':''}`} onClick={()=>reading&&!continuous?stopSpeech():speak(target,anchor,false)} aria-label="单读本卡">单读</button>
          <button className={`seg ${reading&&continuous?'active':''}`} onClick={()=>reading&&continuous?stopSpeech():speak(target,anchor,true)} aria-label="连续朗读">连读</button>
        </div></div>
        <div className="verses" ref={viewportRef} aria-live="off">{visible.map(i=>{const item=lines[i];if(!item)return null;const {verse:v,text}=item;return <div className={`verse ${reading&&currentVerse===i?'active':located===i?'located':''}`} key={i} onClick={()=>tapSentence(i)} role="button" tabIndex={0} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();tapSentence(i)}}}>{(item.first||i===visible[0])&&<sup>{v}</sup>}<span className="verse-text">{text}</span></div>})}</div>
        <div className="verse-measure" ref={measureRef} aria-hidden="true">{lines.map(({verse:v,text},i)=><div className="verse" key={i}><sup>{v}</sup><span className="verse-text">{text}</span></div>)}</div>
        <div className="footnote"><span>{context.kind==='daily'?'经文 '+(context.position+1)+' / '+context.indices.length:passage&&activeTopic?`主题 · ${activeTopic.label}`:'完整圣经 · 66 卷'}</span><button className="iconbtn" aria-label={isFavourite?'取消收藏':'收藏经文'} title={isFavourite?'取消收藏':'收藏经文'} onClick={toggleFavourite}><Heart size={21} fill={isFavourite?'#873f37':'none'}/></button></div>
      </article>
      {returnPoint&&!movingRef.current&&context.kind==='normal'&&<button className="return-reading" onClick={()=>{stopSpeech();setTarget(returnPoint.target);setAnchor(returnPoint.anchor);setPages([]);setReturnPoint(null)}}>↶ 回到刚才</button>}
    </section>
    <nav className="footer" aria-label="经文翻页及随机范围">
      <button className="squarebtn" title="上一段经文" aria-label="上一段经文" onClick={()=>nextCard('right')}><ChevronLeft size={27}/></button>
      <div className="footer-center"><button className="scope-pill" onClick={()=>context.kind==='daily'?showNotice('完成晨晚读后可选择主题'):setDialog('scope')}><Shuffle size={16}/><span>{scopeLabel}</span><ChevronDown size={15}/></button><div style={{marginTop:6}}>{context.kind==='daily'?'按原著顺序阅读':'左右顺序 · 上下随机'}</div></div>
      <button className="squarebtn" title="下一段经文" aria-label="下一段经文" onClick={()=>nextCard('left')}><ChevronRight size={27}/></button>
    </nav>
    {context.kind==='daily'&&<div className="action-row" style={{justifyContent:'center',paddingBottom:4}}><button className="outlinebtn" onClick={closeDaily}>返回原阅读位置</button><button className="solidbtn" onClick={finishDaily}>{context.date?'完成本次'+(context.period==='morning'?'晨读':'晚读'):'结束本次读经'}</button></div>}
    {notice&&<div role="status" style={{position:'fixed',zIndex:30,bottom:105,left:'50%',transform:'translateX(-50%)',background:'#873f37',color:'white',padding:'11px 20px',borderRadius:12,maxWidth:'85vw',textAlign:'center',fontSize:13}}>{notice}</div>}
    {dialog&&<div className="dialog-cover" onClick={closeDialog}><div className="dialog" role="dialog" aria-modal="true" onClick={e=>e.stopPropagation()}>
      <div className="dialog-title"><h2>{dialog==='guide'?'如何阅读卡片圣经':dialog==='scope'?'选择随机阅读范围':dialog==='settings'?'设置':dialog==='locate'?'经文定位':dialog==='daily'?'今日晨读与晚读':dialog==='stats'?'听读记录':'我的收藏'}</h2><button className="iconbtn" onClick={closeDialog} aria-label="关闭"><X size={24}/></button></div>
      {dialog==='guide'&&<><p>左右翻动，按圣经顺序连续阅读；上下翻动，随机遇见一段经文。</p><p>长经文可以左右分页。选择主题后，上下翻动只在该主题内随机。</p><p>点击单读或连读，即可聆听经文。</p><button className="solidbtn" onClick={()=>{localStorage.setItem(GUIDE,'true');setDialog(null)}}>开始阅读</button></>}
      {dialog==='scope'&&<>
        <button className={`topic ${scope==='all'?'active':''}`} onClick={()=>chooseTopic('all')}>全本圣经 · 随机</button>
        <p className="note">上下翻动只选取已审核的主题段落；左右分页，读完段落后返回全本圣经顺序。主题连读按审核段落顺序播放。</p>
        {!category?<div className="category-grid">{scopeNames.map(cat=><button key={cat} className="category" onClick={()=>setCategory(cat)}>{cat}<small>{topics.filter(t=>t.category===cat).length} 个主题</small></button>)}</div>:<><button className="back" onClick={()=>setCategory('')}>〈 返回主题分类</button><h3 className="section-title">{category}</h3><div className="topic-list">{topics.filter(t=>t.category===category).map(t=><button key={t.id} className={`topic ${scope===t.id?'active':''}`} onClick={()=>chooseTopic(t.id)}>{t.label}<small> · {t.passageIds.length} 段</small></button>)}</div></>}
        <p className="note">{topics.length} 个正式主题 · {library?.passages.size} 个独立经文段落</p>
      </>}
      {dialog==='settings'&&<>
        <div className="setting-row"><label htmlFor="font-size">经文字号</label><select id="font-size" value={fontSize} onChange={e=>setFontSize(Number(e.target.value))}>{[22,24,26,28,30,32,34,36,38,40,42].map(n=><option key={n} value={n}>{n} px</option>)}</select></div>
        <div className="setting-row"><label htmlFor="voice-speed">朗读速度</label><select id="voice-speed" value={rate} onChange={e=>setRate(Number(e.target.value))}>{[0.7,0.8,0.9,1,1.1,1.2].map(n=><option key={n} value={n}>{n} 倍</option>)}</select></div>
        <div className="setting-row"><label htmlFor="am-time">每日晨读时间</label><input id="am-time" type="time" value={morningTime} onChange={e=>setMorningTime(e.target.value)}/></div>
        <div className="setting-row"><label htmlFor="pm-time">每日晚读时间</label><input id="pm-time" type="time" value={eveningTime} onChange={e=>setEveningTime(e.target.value)}/></div>
        <p className="note">Web 版会在打开应用时提示到时的晨晚读。关闭浏览器后的可靠定时通知需要未来的 Android 原生提醒或独立推送服务；目前不会伪称已设置系统通知。</p>
        <button className="back" onClick={()=>setDialog('guide')}>查看阅读指南</button><h3 className="section-title">我的阅读</h3>
        <div className="small-list"><button className="small-item" onClick={()=>setDialog('favourites')}><span>我的收藏</span><strong>{favourites.length} 张</strong></button><button className="small-item" onClick={()=>setDialog('stats')}><span>听读记录</span><strong>最近七天</strong></button><button className="small-item" onClick={()=>setDialog('daily')}><span>今日晨读 / 晚读</span><strong>打开</strong></button></div>
      </>}
      {dialog==='locate'&&<>
        <div className="setting-row"><label>圣经卷名</label><select value={locateBook} onChange={e=>{setLocateBook(+e.target.value);setLocateChapter(1);setLocateVerse(1)}}>{bible.books.map(([code,name],i)=><option key={code} value={i}>{name}</option>)}</select></div>
        <div className="setting-row"><label>章</label><select value={locateChapter} onChange={e=>{setLocateChapter(+e.target.value);setLocateVerse(1)}}>{chapters.map(n=><option key={n} value={n}>第 {n} 章</option>)}</select></div>
        <div className="setting-row"><label>节</label><select value={locateVerse} onChange={e=>setLocateVerse(+e.target.value)}>{availableVerses.map(n=><option key={n} value={n}>第 {n} 节</option>)}</select></div>
        <button className="solidbtn" style={{width:'100%',marginTop:18}} onClick={()=>navigateRef(locateBook,locateChapter,locateVerse)}>跳转到经文</button>
      </>}
      {dialog==='daily'&&<>
        <div className="banner">{date.toLocaleDateString('zh-CN',{year:'numeric',month:'long',day:'numeric',weekday:'long'})} · 每日灵光原著编排</div>
        <div className="small-list" style={{marginTop:15}}>
          <button className="small-item" onClick={()=>startDaily('morning')}><span>☀️ 今日晨读 · {morningTime}</span><strong>{completed.includes(`${today}-morning`)?'已完成':'开始'}</strong></button>
          <button className="small-item" onClick={()=>startDaily('evening')}><span>🌙 今日晚读 · {eveningTime}</span><strong>{completed.includes(`${today}-evening`)?'已完成':'开始'}</strong></button>
        </div><p className="note">点击后暂时进入当天的原著经文序列，结束可以回到原有阅读位置。</p>
      </>}
      {dialog==='stats'&&<>
        <div><span className="stat">{formatSec(history[today]??0)}</span><p className="note">今天的实际朗读时间</p></div>
        <h3 className="section-title">最近七天</h3><div className="small-list">{Array.from({length:7},(_,i)=>{const d=new Date(date);d.setDate(d.getDate()-i);const k=dateKey(d);return <div key={k} className="small-item"><strong>{d.toLocaleDateString('zh-CN',{month:'numeric',day:'numeric',weekday:'short'})}</strong><span>{formatSec(history[k]??0)}</span></div>})}</div>
        <p className="note">只统计浏览器确认朗读启动后的时间；数据仅保存在当前设备，不上传服务器。</p>
      </>}
      {dialog==='favourites'&&<>
        {favourites.length===0?<p className="empty">还没有收藏。轻点经文卡片下方的爱心即可收藏。</p>:<div className="small-list">{favourites.map(i=>{const c=readingCard(bible,library,i,daily);return c?<button key={i} className="small-item" onClick={()=>openFavourite(i)}><strong>{typeof i==='string'?(daily?.segments.get(i)?.mark??library?.passages.get(i)?.mark):`${bible.books[c[0]][1]} ${c[1]}:${c[2]}`}</strong><span>{c[7][0]?.[1].slice(0,16)}…</span></button>:null})}</div>}
      </>}
    </div></div>}
  </main>;
}