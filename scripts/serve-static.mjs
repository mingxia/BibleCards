import {createServer} from 'node:http';
import {createReadStream,statSync} from 'node:fs';
import {resolve,extname,sep} from 'node:path';
const root=resolve('out');
const mime={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.webmanifest':'application/manifest+json','.svg':'image/svg+xml','.txt':'text/plain; charset=utf-8','.woff2':'font/woff2','.png':'image/png'};
if(!statSync(root).isDirectory())throw Error('Run npm run build first');
createServer((req,res)=>{try{let p=resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));if(p!==root&&!p.startsWith(root+sep))throw Error('invalid path');if(statSync(p).isDirectory())p=resolve(p,'index.html');const s=statSync(p);if(!s.isFile())throw Error('not a file');res.writeHead(200,{'Content-Type':mime[extname(p)]||'application/octet-stream','Content-Length':s.size});if(req.method==='HEAD')res.end();else createReadStream(p).pipe(res);}catch{res.writeHead(404);res.end('Not found');}}).listen(Number(process.env.PORT||3000),'127.0.0.1',()=>console.log('BibleCards static preview: http://localhost:'+ (process.env.PORT||3000)));
