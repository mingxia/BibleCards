import assert from 'node:assert/strict';
import {splitText} from '../app/reader-core.mjs';
for(const t of ['你好。世界！','？！','他说：“你好。”\n然后离开。','甲'.repeat(200),'甲，'.repeat(100),'😀'.repeat(90),'甲\n'.repeat(90),'']) assert.equal(splitText(t).join(''),t);
console.log('8 text preservation cases passed');
