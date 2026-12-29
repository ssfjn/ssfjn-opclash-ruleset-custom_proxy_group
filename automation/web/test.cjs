const {chromium}=require('playwright'),fs=require('fs'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try{
 const ctx=await browser.newContext({viewport:{width:360,height:780},isMobile:true});
 const page=await ctx.newPage(), requests=[],errors=[];
 page.on('request',r=>requests.push(r.url()));
 page.on('pageerror',e=>errors.push(e.message));
 const remote=process.argv[2];
 const local=f=>require('url').pathToFileURL('_site/'+f).href;
 await page.goto(remote||local('index.html'));
 if(remote){
 const [dl]=await Promise.all([page.waitForEvent('download',{timeout:7000}),page.click('a')]);
 assert.deepEqual(fs.readFileSync(await dl.path()),fs.readFileSync('_site/CMFA-Offline.html'));
 }
 for(const offline of [false,true]){
 if(offline){await ctx.setOffline(true);await page.goto(local('CMFA-Offline.html'))}
 requests.length=0;
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 for(const bad of ['','javascript:alert(1)','http://example.com','https://a.test/ a','https://subscription.invalid/replace-locally']){
 await page.fill('#url',bad);await page.click('#save');assert.equal(await page.locator('output').getAttribute('class'),'error')}
 const value='https://example.test/path?key=$&%2B&test=中文"abc';
 await page.fill('#url',value);
 const [dl]=await Promise.all([page.waitForEvent('download',{timeout:5000}),page.click('#save')]);
 assert.equal(dl.suggestedFilename(),'SSFJN-CMFA.yaml');
 const out=fs.readFileSync(await dl.path(),'utf8');
 assert.equal(out,fs.readFileSync('multi-platform-yaml-automation/ClashMeta-Custom.yaml','utf8').replaceAll('\r\n','\n').replace('https://subscription.invalid/replace-locally',()=>JSON.stringify(value)));
 assert.equal(await page.inputValue('#url'),'');
 assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
 console.log('PASS',offline?'offline':'online layout',out.length,'zero requests');
 }
 }finally{await browser.close()}
})()
