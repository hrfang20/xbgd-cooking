import {test} from 'node:test';
import assert from 'node:assert/strict';
import {allocate} from './logic.js';
test('one unit cannot fill two slots',()=>assert.equal(allocate([['w'],['w']],{w:1}).enough,false));
test('two units fill repeated slots',()=>assert.equal(allocate([['w'],['w']],{w:2}).enough,true));
test('intersecting conditions reassign stock',()=>assert.equal(allocate([['a','b'],['a']],{a:1,b:1}).enough,true));
test('special slots remain unknown',()=>assert.equal(allocate([null,['w']],{w:99}).enough,false));
test('zero stock is missing',()=>assert.equal(allocate([['w']],{}).enough,false));
