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

export function readingCard(bible, library, target) {
  return typeof target === 'number' ? bible.cards[target] : library?.passages.get(target)?.card;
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
