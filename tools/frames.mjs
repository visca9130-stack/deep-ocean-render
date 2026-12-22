// node frames.mjs <comp> <props.json> : prints durationInFrames of the composition
import {bundle} from '@remotion/bundler';
import {selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
const [comp, propsFile] = process.argv.slice(2);
const serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), publicDir: path.resolve('public')});
const c = await selectComposition({serveUrl, id: comp, inputProps: JSON.parse(fs.readFileSync(propsFile, 'utf8')), logLevel: 'error'});
process.stdout.write(String(c.durationInFrames));
