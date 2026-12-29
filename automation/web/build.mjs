import fs from 'node:fs';
import {createHash} from 'node:crypto';
const read=file=>fs.readFileSync(file,'utf8').replaceAll('\r\n','\n');
const yaml=read('multi-platform-yaml-automation/ClashMeta-Custom.yaml');
const marker='https://subscription.invalid/replace-locally';
if(yaml.split(marker).length!==2 || !yaml.includes('    url: '+marker+'\n'))throw Error('Unexpected provider placeholder');
const hash=(text,encoding)=>createHash('sha256').update(text).digest(encoding);
const html=read('automation/web/index.html').replace('__VERSION__',hash(yaml,'hex').slice(0,10))
  .replace('__TEMPLATE__',()=>JSON.stringify(yaml).replaceAll('<','\\u003c'));
const page=html.replace('__HASH__',hash(html.split('<script>')[1].split('</script>')[0],'base64'));
fs.mkdirSync('_site',{recursive:true});
fs.writeFileSync('_site/index.html',page);
fs.writeFileSync('_site/CMFA-Offline.html',page.replace(/<a download=.*?<\/a>/,'离线版'));
