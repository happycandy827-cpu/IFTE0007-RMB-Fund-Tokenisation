// Zero-install, offline build. All inputs are bundled with this directory.
const fs=require('node:fs'), vm=require('node:vm'), crypto=require('node:crypto')
process.chdir(__dirname)
const get=p=>fs.readFileSync(p,'utf8')
const {VueCompilerDOM}=vm.runInNewContext(get('vendor/compiler-dom.global.prod.js')+'\n;({VueCompilerDOM})')
const {code}=VueCompilerDOM.compile(get('src/view.html'),{mode:'function',decodeEntities:s=>s.replaceAll('&amp;','&'),hoistStatic:true,onError:e=>{throw e}})
const font=fs.readFileSync('vendor/dm-sans-latin-wght-normal.woff2').toString('base64')
const css=get('src/console.css').replace('@@FONT@@',font)
const payload=JSON.stringify(JSON.parse(get('src/archive.json'))).replace(/</g,'\\u003c')
const js=[get('vendor/vue.runtime.global.prod.js'),';(function(){','const DB='+payload,
  get('src/finance.js'),get('src/icons.js'),'const render=(function(){'+code+'})()',get('src/app.js'), '})()'].join('\n').replace(/<\/script/gi,'<\\/script')
const hash=s=>crypto.createHash('sha256').update(s).digest('base64')
const html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'+
  '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'sha256-'+hash(js)+'\'; style-src \'unsafe-inline\'; font-src data:; img-src data:; connect-src \'none\'; base-uri \'none\'; form-action \'none\'; object-src \'none\'">'+
  '<title>HKRMB Fund Console</title><style>'+css+'</style></head><body><div id="app"></div><noscript>Enable JavaScript for offline navigation and calculations.</noscript><script>'+js+'</script></body></html>'
fs.writeFileSync('index.html',html)
console.log('Built index.html · SHA-256',crypto.createHash('sha256').update(html).digest('hex'))
