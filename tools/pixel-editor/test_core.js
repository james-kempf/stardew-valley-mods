// Run: node tools/pixel-editor/test_core.js  (tests the DOM-free core block of index.html)
const fs=require('fs'),path=require('path'),assert=require('assert');
const html=fs.readFileSync(path.join(__dirname,'index.html'),'utf8');
const m=/<script id="core">([\s\S]*?)<\/script>/.exec(html);
const core=new Function(m[1]+';return {pack,unpack,toHex,parseHex,detectCell,downsample,upsample,floodFill,linePoints,rectPoints,ellipsePoints,diffPx,transformBlock,paletteOf,isUniform,textRender};')();
const {pack,toHex,parseHex,detectCell,downsample,upsample,floodFill,linePoints,ellipsePoints,rectPoints,diffPx,transformBlock,paletteOf,textRender}=core;

// hex round trip incl. alpha
assert.strictEqual(toHex(parseHex('#12ab34')),'#12AB34FF');
assert.strictEqual(toHex(parseHex('#12ab3480')),'#12AB3480');
assert.strictEqual(parseHex('zz'),null);

// roundtrip: 256x144 grid at 5px must be pixel-exact through downsample/upsample
const W=256,H=144,n=5,logical=new Uint32Array(W*H);
for(let i=0;i<logical.length;i++)logical[i]=pack((i*7)&255,(i*13)&255,(i*29)&255,i%11?255:0);
const full=upsample(logical,W,H,n);
assert.strictEqual(full.length,1280*720);
assert.strictEqual(detectCell(full,1280,720),n);
const d=downsample(full,1280,720,n);
assert.strictEqual(d.W,W);assert.deepStrictEqual(d.data,logical);
assert.deepStrictEqual(upsample(d.data,d.W,d.H,n),full);

// native sprite (non-uniform) -> cell 1
const spr=Uint32Array.from({length:16*16},(_,i)=>pack(i&255,0,0,255));
assert.strictEqual(detectCell(spr,16,16),1);

// flood fill: bounded by different color, no-op when same color
const g=new Uint32Array(25);for(let i=0;i<5;i++)g[2*5+i]=1;
assert.strictEqual(floodFill(g,5,5,0,0,7),10);
assert.strictEqual(g[24],0);assert.strictEqual(g[0],7);
assert.strictEqual(floodFill(g,5,5,0,0,7),0);

// shapes
assert.strictEqual(linePoints(0,0,4,2).length,5);
assert.strictEqual(rectPoints(0,0,3,3,false).length,12);
assert.strictEqual(rectPoints(0,0,3,3,true).length,16);
const eo=ellipsePoints(0,0,8,8,false),ef=ellipsePoints(0,0,8,8,true);
assert.ok(eo.length<ef.length&&eo.length>0);

// diff + transforms + palette
const a=new Uint32Array([1,2,3,4]),b=new Uint32Array([1,9,3,8]);
const df=diffPx(a,b);assert.deepStrictEqual([...df.idx],[1,3]);assert.deepStrictEqual([...df.oldv],[2,4]);
const r=transformBlock(new Uint32Array([1,2,3,4,5,6]),3,2,'rotr'); // 3x2 -> 2x3
assert.deepStrictEqual([r.w,r.h,[...r.data]],[2,3,[4,1,5,2,6,3]]);
const l=transformBlock(r.data,r.w,r.h,'rotl');assert.deepStrictEqual([...l.data],[1,2,3,4,5,6]);
const fx=transformBlock(new Uint32Array([1,2,3,4]),2,2,'flipx');assert.deepStrictEqual([...fx.data],[2,1,4,3]);
assert.deepStrictEqual(paletteOf(new Uint32Array([0,pack(1,1,1,255),pack(1,1,1,255),pack(2,2,2,255)]))[0][1],2);

// text renderer vs tools/cover/cover/text.py (skipped when the cover font is not installed)
{
  const {execFileSync}=require('child_process');
  const ref=path.join(__dirname,'ref_text.py');
  let out=null;
  try{out=JSON.parse(execFileSync('python3',['-I',ref],{encoding:'utf8',maxBuffer:1<<26}));}catch(e){console.log('text parity skipped:',String(e.stderr||e.message).split('\n')[0]);}
  if(out)for(const c of out){
    const r=textRender(c.glyphs,c.opts,c.x0,c.top),got={};
    for(const [k,v] of r.cells)got[k]=v;
    assert.strictEqual(r.w,c.w,c.name+' width');
    assert.deepStrictEqual(Object.keys(got).sort(),Object.keys(c.cells).sort(),c.name+' cell set');
    for(const k in got)assert.strictEqual(got[k],c.cells[k],c.name+' colour at '+k);
  }
  // effects that python does not have only move/skew pixels; italic keeps the baseline row and slants the top
  const g={chars:[{dx:0,pts:[[0,0],[0,1],[0,2],[0,3]]}],w:1};
  const base=textRender(g,{scale:1,fill:'a'},0,0),it=textRender(g,{scale:1,fill:'a',skew:2},0,0);
  assert.ok(base.cells.has('0,3')&&it.cells.has('0,3')&&it.cells.has('1,1')&&!it.cells.has('0,0'));
  const wv=textRender({chars:[{dx:0,pts:[[0,0],[3,0]]}],w:4},{scale:1,fill:'a',wave:2,waveLen:12},0,10);
  assert.ok(wv.cells.has('3,12')&&wv.cells.has('0,10'));   // sin(2*pi*3/12)=1 -> +2 rows
}
console.log('core ok');
