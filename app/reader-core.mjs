export function splitText(text) {
  const parts=text.match(/[^。！？!?]+[。！？!?]*(?:[”」』’])?|[。！？!?]+/g)??[text];
  return parts.flatMap(part=>part.length<=70?[part]:(part.match(/[^，；、,;]+[，；、,;]*|[，；、,;]+/g)??[part]).flatMap(c=>c.length>70?(c.match(/[\s\S]{1,58}/gu)??[c]):[c]));
}

// Resolve only approved verse rows. Full Bible cards remain the canonical text.
export function resolveTopicLibrary(bible, library) {
  if (library.schemaVersion !== 1 || library.status !== 'reviewed' ||
      library.libraryId !== 'biblecards-reviewed-topics-v1' ||
      library.localization?.editionId !== 'cmn-cu89s' ||
      library.localization?.language !== 'zh-Hans' ||
      library.localization?.bibleBlobSha !== 'e141ecda73b9df7663d454e676223d609f24d6d7' ||
      library.reviewDigestSha256 !== 'd22b44d964696a65df7def45f99291d813898b0848377284527b6c9eb7aa46c7') throw Error('正式主题库版本不兼容');
  const {topicLabels, categoryLabels, passageMappings} = library.localization;
  const passages = new Map();
  const verseBounds = label => {
    const values = label.split(/[,，、]/).flatMap(part => {
      const m = part.trim().match(/^(\d+)(?:\s*[-–—]\s*(\d+))?$/);
      if (!m) throw Error('主题库经文行节号无效');
      return [Number(m[1]), Number(m[2]??m[1])];
    });
    return [Math.min(...values), Math.max(...values)];
  };
  let rowsCount = 0;
  for (const {id, reference} of library.passages) {
    const {book,start,end} = reference;
    const bookIndex = bible.books.findIndex(b => b[0] === book);
    const slices = passageMappings[id]?.slices;
    if (passages.has(id) || bookIndex < 0 || !slices?.length) throw Error('主题段落映射缺失: '+id);
    const rows = [];
    let first, last;
    const multipleChapters = start[0] !== end[0];
    for (const {cardId,rowIndices} of slices) {
      const source = bible.cards[cardId];
      if (!Number.isInteger(cardId) || !source || source[0] !== bookIndex || !rowIndices.length) throw Error('主题段落卡片无效: '+id);
      for (const rowIndex of rowIndices) {
        const row = source[7][rowIndex];
        if (!Number.isInteger(rowIndex) || !row) throw Error('主题经文行不存在: '+id);
        if (last && !(cardId === last.cardId && rowIndex === last.rowIndex+1 ||
            cardId === last.cardId+1 && last.rowIndex === bible.cards[last.cardId][7].length-1 && rowIndex === 0))
          throw Error('主题段落经文行不连续: '+id);
        const [lo,hi] = verseBounds(row[0]);
        const chapter = source[1];
        if (chapter < start[0] || chapter > end[0] ||
            chapter === start[0] && lo < start[1] || chapter === end[0] && hi > end[1])
          throw Error('主题经文行超出审核边界: '+id);
        const address = {cardId,rowIndex,chapter,lo,hi};
        first ??= address; last = address;
        rows.push([multipleChapters ? chapter+':'+row[0] : row[0], row[1]]);
      }
    }
    if (first.chapter !== start[0] || first.lo !== start[1] || last.chapter !== end[0] || last.hi !== end[1])
      throw Error('主题经文段落起止节不符: '+id);
    rowsCount += rows.length;
    const mark = bible.books[bookIndex][1]+' '+start.join(':')+
      (multipleChapters ? '-'+end.join(':') : end[1]===start[1] ? '' : '-'+end[1]);
    passages.set(id,{id,reference,first,last,mark,card:[bookIndex,start[0],String(start[1]),String(end[1]),1,1,true,rows]});
  }
  const seen = new Set();
  let relations = 0;
  const topics = library.topics.map(t => {
    if (seen.has(t.id) || !topicLabels[t.id] || !categoryLabels[t.categoryId] ||
        !t.passageIds.length || new Set(t.passageIds).size !== t.passageIds.length ||
        t.passageIds.some(id => !passages.has(id))) throw Error('无效主题关系: '+t.id);
    seen.add(t.id); relations += t.passageIds.length;
    return {id:t.id,label:topicLabels[t.id],category:categoryLabels[t.categoryId],passageIds:t.passageIds};
  });
  if (topics.length !== 37 || passages.size !== 620 || relations !== 732 || rowsCount !== 2850 ||
      Object.keys(passageMappings).length !== passages.size ||
      library.counts.topics !== topics.length || library.counts.passages !== passages.size ||
      library.counts.relations !== relations || library.counts.passageVerseRowMappings !== rowsCount)
    throw Error('正式主题库统计校验失败');
  return {topics,passages};
}

export function readingCard(bible, library, target, daily=null) {
  return typeof target === 'number' ? bible.cards[target] : library?.passages.get(target)?.card ?? daily?.segments.get(target)?.card;
}

// Horizontal gestures leave the reviewed passage and resume whole-Bible order.
// When the boundary is inside a source card, resume at its adjacent verse.
export function sequentialTarget(bible, library, target, step) {
  const count = bible.cards.length;
  const sentenceCount = rows => rows.reduce((n,row)=>n+splitText(row[1]).length,0);
  const passage = typeof target === 'string' ? library?.passages.get(target) : null;
  if (passage) {
    const boundary = step === 1 ? passage.last : passage.first;
    const source = bible.cards[boundary.cardId];
    const adjacent = boundary.rowIndex + step;
    if (adjacent >= 0 && adjacent < source[7].length) {
      const anchor = step === 1 ? sentenceCount(source[7].slice(0,adjacent)) : sentenceCount(source[7].slice(0,adjacent+1))-1;
      return {target:boundary.cardId,anchor};
    }
    target = boundary.cardId;
  }
  const next = (target + step + count) % count;
  return {target:next,anchor:step===1 ? 0 : Math.max(0,sentenceCount(bible.cards[next][7])-1)};
}

export function continuousTarget(bible, library, target, scope) {
  if (typeof target === 'number') return (target+1)%bible.cards.length;
  const ids = library?.topics.find(t=>t.id===scope)?.passageIds ?? [];
  const position = ids.indexOf(target);
  return position >= 0 ? ids[position+1] ?? null : null;
}

// Daily Light preserves the original citation group sequence (even repeated
// or descending verse references). Only the verified row(s) are read aloud.
const DAILY_COUNTS={entries:732,referenceGroups:5712,verseReferences:7731,orderedRows:7728,uniqueRowsPerEntry:7710,repeatedRowsAcrossGroups:18,nonAscendingGroups:22,combinedBoundaryExceptions:6,headingCorrections:1,historicalReviewedEntries:33};
const DAILY_BOUNDARIES=new Set(['01-23.evening.2:9045:0:3','01-29.evening.2:8174:1:3','02-11.morning.7:9771:0:7','04-22.evening.3:7844:0:9','05-31.morning.1:11880:0:5','06-17.evening.4:7939:0:6']);
const expandVerseLabel=label=>label.split(/[,，、]/).flatMap(p=>{
  const m=p.trim().match(/^(\d+)(?:\s*[-–—]\s*(\d+))?$/);
  if(!m)throw Error('晨晚读经文节号无效');
  const a=Number(m[1]),z=Number(m[2]??m[1]);
  if(a<1||z<a||z-a>=200)throw Error('晨晚读经文节号范围无效');
  return Array.from({length:z-a+1},(_,i)=>a+i);
});
function sequenceLabel(verses){
  const spans=[];
  let first=verses[0],last=first;
  for(const v of verses.slice(1)){
    if(v===last+1){last=v;continue}
    spans.push(first===last?String(first):first+'-'+last);first=last=v;
  }
  spans.push(first===last?String(first):first+'-'+last);
  return spans.join(',');
}
export function resolveDailyLibrary(bible,daily){
  if(daily.schemaVersion!==1||daily.libraryId!=='biblecards-daily-light-v1'||daily.status!=='reviewed-reference-mapping'||
      daily.localization?.language!=='zh-Hans'||daily.localization?.editionId!=='cmn-cu89s'||daily.localization?.bibleBlobSha!=='e141ecda73b9df7663d454e676223d609f24d6d7'||
      daily.sourceBlobSha!=='683a2bdfea1f80c733d65fc0044f4bbdd8a6f984'||daily.sourceReviewBlobSha!=='b314f9b7a523f858a22147d56ac001d1da0c34ab')
    throw Error('正式晨晚读库版本不兼容');
  for(const [k,v] of Object.entries(DAILY_COUNTS))if(daily.counts?.[k]!==v)throw Error('正式晨晚读统计校验失败');
  const index=new Map(),rowVerses=new Map();
  bible.cards.forEach((card,cardId)=>card[7].forEach(([label],rowIndex)=>{
    const vals=expandVerseLabel(label),key=cardId+':'+rowIndex;
    rowVerses.set(key,vals);
    for(const v of vals){
      const ref=bible.books[card[0]][0]+':'+card[1]+':'+v;
      if(index.has(ref))throw Error('晨晚读底本节号有歧义');
      index.set(ref,[cardId,rowIndex]);
    }
  }));
  const dates=[];
  for(let month=1;month<=12;month++)
    for(let day=1;day<=new Date(Date.UTC(2000,month,0)).getUTCDate();day++)
      for(const period of ['morning','evening'])dates.push([String(month).padStart(2,'0')+'-'+String(day).padStart(2,'0'),period]);
  if(daily.entries?.length!==dates.length)throw Error('晨晚读日期不完整');
  const segments=new Map(),entries=[],seenEx=new Set();
  let referenceGroups=0,verseReferences=0,orderedRows=0,uniqueRowsPerEntry=0,repeatedRowsAcrossGroups=0,nonAscendingGroups=0;
  daily.entries.forEach((entry,i)=>{
    const [date,period]=dates[i];
    if(entry.date!==date||entry.period!==period||!entry.groups?.length)throw Error('晨晚读日期或顺序错误');
    const ids=[],seenRows=new Set();
    entry.groups.forEach((g,position)=>{
      const id='daily:'+date+':'+period+':'+position,bookIndex=bible.books.findIndex(b=>b[0]===g.book);
      if(bookIndex<0||!Number.isInteger(g.chapter)||!g.verses?.length||new Set(g.verses).size!==g.verses.length||g.verses.some(v=>!Number.isInteger(v)||v<1))throw Error('晨晚读原著引用无效: '+id);
      const expected=[],rowKeys=new Set();
      for(const v of g.verses){
        const address=index.get(g.book+':'+g.chapter+':'+v);
        if(!address)throw Error('晨晚读经文不存在: '+id);
        const k=address.join(':');
        if(!rowKeys.has(k)){expected.push(address);rowKeys.add(k)}
      }
      if(JSON.stringify(expected)!==JSON.stringify(g.rows))throw Error('晨晚读经文行与引用不一致: '+id);
      const boundaries=[],rows=[],actualVerses=[];
      for(const [cardId,rowIndex] of expected){
        const k=cardId+':'+rowIndex,original=bible.cards[cardId][7][rowIndex],vv=rowVerses.get(k);
        const additionalVerses=vv.filter(v=>!g.verses.includes(v));
        if(additionalVerses.length){
          const exKey=[date,period,position].join('.')+':'+k+':'+additionalVerses.join(',');
          if(!DAILY_BOUNDARIES.has(exKey)||seenEx.has(exKey))throw Error('未裁决的中文合并节: '+id);
          seenEx.add(exKey);boundaries.push({row:[cardId,rowIndex],label:original[0],additionalVerses});
        }
        rows.push(original);actualVerses.push(...vv);
        if(seenRows.has(k))repeatedRowsAcrossGroups++;
        seenRows.add(k);
      }
      if(JSON.stringify(g.combinedBoundaries??[])!==JSON.stringify(boundaries))throw Error('晨晚读合并节裁决不一致: '+id);
      const prefix=bible.books[bookIndex][1]+' '+g.chapter+':';
      const mark=prefix+sequenceLabel(actualVerses),requestedMark=prefix+sequenceLabel(g.verses);
      segments.set(id,{id,date,period,position,mark,requestedMark,combinedBoundary:boundaries.length>0,card:[bookIndex,g.chapter,rows[0][0],rows[rows.length-1][0],1,1,true,rows]});
      ids.push(id);referenceGroups++;verseReferences+=g.verses.length;orderedRows+=rows.length;
      if(g.verses.some((v,i)=>i>0&&v<g.verses[i-1]))nonAscendingGroups++;
    });
    uniqueRowsPerEntry+=seenRows.size;
    entries.push({date,period,segmentIds:ids});
  });
  const observed={referenceGroups,verseReferences,orderedRows,uniqueRowsPerEntry,repeatedRowsAcrossGroups,nonAscendingGroups,combinedBoundaryExceptions:seenEx.size};
  for(const [k,v] of Object.entries(observed))if(DAILY_COUNTS[k]!==v)throw Error('晨晚读实际映射统计失败: '+k);
  return {entries,segments};
}
