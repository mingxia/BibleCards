import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
for(const p of ['index.html','sw.js','manifest.webmanifest','icons/icon.svg','icons/maskable.svg','data/bible-cards.json','data/topic-library.json','data/daily.json'])assert(existsSync('out/'+p),'Missing export: '+p);
const html=readFileSync('out/index.html','utf8');assert(html.includes('卡片圣经'));for(const m of html.matchAll(/(?:src|href)="(\/_next\/static\/[^"\s]+)"/g))assert(existsSync('out'+m[1]),'Missing asset: '+m[1]);
assert(!existsSync('out/data/topics.json'),'Legacy topic format must not be deployed');
assert(!existsSync('out/research'),'Research archive must not be deployed');
console.log('Static export checks passed');
