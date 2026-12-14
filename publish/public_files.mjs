// Release packaging only. Remove Blender's source filename field from
// staged PNGs while keeping all encoded pixel and colour chunks byte-identical.
import { readFileSync, writeFileSync, renameSync, readdirSync, lstatSync } from 'node:fs';
import { join, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { strict as assert } from 'node:assert';

const stage = fileURLToPath(new URL('../build/public-release/stage/AI-Grand-Prix/', import.meta.url));
const magic = Buffer.from('89504e470d0a1a0a', 'hex');
const localPaths = ['Users', 'Volumes', 'home', 'var/folders'].map(folder => '/' + folder + '/');
localPaths.push('C:\\Users\\');
let omitted = 0;
let checked = 0;

function filterFilenameFields(source) {
  assert(source.subarray(0, 8).equals(magic), 'Invalid PNG header');
  const keep = [source.subarray(0, 8)];
  let cursor = 8;
  let end = false;
  while (cursor < source.length) {
    const size = source.readUInt32BE(cursor);
    const next = cursor + 12 + size;
    assert(next <= source.length && !end, 'Invalid PNG chunk length');
    const type = source.toString('ascii', cursor + 4, cursor + 8);
    const filename = ['tEXt', 'iTXt', 'zTXt'].includes(type) && size >= 5 &&
      source.toString('latin1', cursor + 8, cursor + 13) === 'File\0';
    if (filename) omitted++;
    else keep.push(source.subarray(cursor, next));
    end = type === 'IEND';
    cursor = next;
  }
  assert(end, 'Incomplete PNG');
  return Buffer.concat(keep);
}

function inspect(directory) {
  for (const entry of readdirSync(directory)) {
    const file = join(directory, entry);
    const stat = lstatSync(file);
    if (stat.isDirectory()) { inspect(file); continue; }
    assert(stat.isFile(), 'Unexpected file type in stage');
    const src = readFileSync(file);
    const body = extname(file).toLowerCase() === '.png' ? filterFilenameFields(src) : src;
    assert(localPaths.every(fragment => !body.includes(fragment)), 'Local path in ' + entry);
    if (body.length !== src.length) {
      writeFileSync(file + '.partial', body, { flag: 'wx' });
      renameSync(file + '.partial', file);
    }
    checked++;
  }
}
inspect(stage);
console.log('Verified ' + checked + ' files. Removed ' + omitted + ' source filename fields.');
