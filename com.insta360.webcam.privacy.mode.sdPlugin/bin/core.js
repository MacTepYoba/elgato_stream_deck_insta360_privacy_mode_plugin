'use strict';
const path = require('node:path');
const fs = require('node:fs');
const {execFile} = require('node:child_process');
const CLI_TIMEOUT=25000;
function settingsOf(raw={}) {
  const exe = typeof raw.exe === 'string' ? raw.exe.trim().replace(/^"(.*)"$/, '$1') : '';
  const camera = typeof raw.camera === 'string' ? raw.camera.trim() : '';
  return {exe,camera};
}
function resolveCLI(raw, paths=path.win32) {
  if (!raw) throw new Error('Select Insta360CLI.exe or enter its folder.');
  if (!paths.isAbsolute(raw)) throw new Error('Enter an absolute path to a folder or Insta360CLI.exe.');
  if (/\.exe$/i.test(raw)) {
    if (paths.basename(raw).toLowerCase()!=='insta360cli.exe') throw new Error('Select Insta360CLI.exe (not Insta360Toggle.exe).');
    return paths.normalize(raw);
  }
  return paths.join(raw,'Insta360CLI.exe');
}
function parseResult(stdout, action) {
  let result;
  try {result=JSON.parse(stdout.trim());} catch {throw new Error('The CLI did not return JSON. Select the console version, Insta360CLI.exe.');}
  if (['preferences','mic-config-on','mic-config-off'].includes(action)) {
    if(!result || result.ok!==true || result.action!==action || typeof result.disable_mic!=='boolean' ||
       (action!=='preferences' && result.disable_mic!==(action==='mic-config-on'))) throw new Error(result?.error || 'This CLI does not support microphone preferences. Select the newly built Insta360CLI.exe.');
    return {disableMic:result.disable_mic,applied:result.applied===true,warning:result.warning||null};
  }
  const micAction=action==='mic-on'||action==='mic-off';
  if (!result || result.ok !== true || result.action !== action ||
      (!micAction && typeof result.privacy_enabled !== 'boolean' && !(action==='status' && typeof result.mic_in_privacy==='boolean')) ||
      (action==='toggle' && result.confirmed !== true) ||
      (micAction && (result.confirmed!==true || result.mic_in_privacy!==(action==='mic-on')))) {
    throw new Error(result?.error || 'Device state could not be confirmed.');
  }
  return {privacy:typeof result.privacy_enabled==='boolean'?result.privacy_enabled:null,
          mic:typeof result.mic_in_privacy==='boolean'?result.mic_in_privacy:null};
}
function callCLI(settings, action) {
  const {camera}=settings;
  let exe; try { exe=resolveCLI(settings.exe); } catch(e) { return Promise.reject(e); }
  if (!fs.existsSync(exe)) return Promise.reject(new Error('CLI executable not found: '+exe));
  const args=['--'+action]; if(camera) args.push('--camera',camera);
  return new Promise((resolve,reject)=>{
    let finished=false;
    const child=execFile(exe,args,{cwd:path.dirname(exe),windowsHide:true,timeout:CLI_TIMEOUT,maxBuffer:1024*1024,encoding:'utf8',env:{...process.env,PYTHONIOENCODING:'utf-8'}},(err,stdout,stderr)=>{
      if(finished)return;finished=true;clearTimeout(watchdog);
      if(err){let msg;if(/unrecognized arguments|unknown option/i.test(String(stderr)) && ['preferences','mic-config-on','mic-config-off'].includes(action))return reject(new Error('Outdated CLI. Select the newly built dist/Insta360CLI.exe.'));try{msg=JSON.parse(stdout).error;}catch{};return reject(new Error(msg || (err.killed?'CLI request timed out. Run Insta360CLI.exe --status in CMD.':String(stderr||err.message).slice(0,600))));}
      try{resolve(parseResult(stdout,action));}catch(e){reject(e);}
    });
    const watchdog=setTimeout(()=>{if(finished)return;finished=true;try{child.kill();}catch{};reject(new Error('CLI request timed out. Run Insta360CLI.exe --status in CMD.'));},CLI_TIMEOUT+1000);
  });
}
class Controller {
  constructor(send, run=callCLI, log=()=>{}) {this.send=send;this.run=run;this.log=log;this.visible=new Map();this.tail=Promise.resolve();this.polling=false;this.presses=new Set();this.reads=new Map();}
  groupKey(s){return JSON.stringify([s.exe.toLowerCase(),s.camera.toLowerCase()]);}
  enqueue(fn){const job=this.tail.then(fn);this.tail=job.catch(e=>this.log(String(e)));return job;}
  show(context,raw){this.visible.set(context,{settings:settingsOf(raw),last:null,error:null});this.send({event:'setTitle',context,payload:{title:'',target:0}});return this.refresh(context);}
  hide(context){this.visible.delete(context);}
  change(context,raw){const entry=this.visible.get(context);if(!entry)return Promise.resolve();if(this.groupKey(entry.settings)===this.groupKey(settingsOf(raw)))return Promise.resolve();return this.show(context,raw);}
  ensure(context,raw){
    const settings=settingsOf(raw);let entry=this.visible.get(context);
    if(!entry||this.groupKey(entry.settings)!==this.groupKey(settings)){
      entry={settings,last:null,error:null};this.visible.set(context,entry);
      this.send({event:'setTitle',context,payload:{title:'',target:0}});
    }
    return entry;
  }
  configure(context,raw,requestId){
    const entry=this.ensure(context,raw);
    this.send({event:'setSettings',context,payload:{...raw,...entry.settings}});
    return this.refresh(context,undefined,requestId);
  }
  settingsReceived(context,raw){
    this.log('Host didReceiveSettings context='+context+' '+JSON.stringify(settingsOf(raw)));
    if(!this.visible.has(context))return this.show(context,raw);
    return this.change(context,raw);
  }
  reply(context,settings,result,error,action,requestId){
    this.send({event:'sendToPropertyInspector',context,payload:{type:'deviceStatus',settings,
      privacy:error?null:result.privacy,mic:error?null:result.mic,error,action,requestId}});
  }
  render(context,entry,result,error,action){
    if(this.visible.get(context)!==entry)return;
    if(error){
      if(entry.error!==error || action!=='status'){this.send({event:'showAlert',context});this.log(error);}
      entry.error=error;
    }else{
      const state=result.privacy;
      if(typeof state==='boolean' && (entry.last!==state || entry.error!==null)){
        this.send({event:'setState',context,payload:{state:state?1:0}});
      }
      if(typeof state==='boolean')entry.last=state;
      entry.error=null;
    }
    this.reply(context,entry.settings,result,error,action);
  }
  async readGroup(key,settings,action){
    const entries=[...this.visible].filter(([,v])=>this.groupKey(v.settings)===key);
    let result=null,error=null;
    this.log('CLI '+action+' started: '+(settings.exe||'(no path)'));
    const started=Date.now();
    try{result=await this.run(settings,action);}
    catch(e){error=String(e.message||e);}
    this.log('CLI '+action+' finished in '+(Date.now()-started)+' ms: '+(error||'OK'));
    for(const [c,v] of entries)this.render(c,v,result,error,action);
    return {result,error};
  }
  setMic(context,raw,enabled,requestId){
    const entry=this.visible.get(context),settings=settingsOf(raw);
    const action=enabled?'mic-on':'mic-off';
    if(!entry || typeof enabled!=='boolean' || this.groupKey(settings)!==this.groupKey(entry.settings)){
      if(requestId)this.reply(context,settings,null,'Save the CLI path before changing the microphone setting.',action,requestId);
      return Promise.resolve();
    }
    return this.enqueue(async()=>{
      if(this.visible.get(context)!==entry){if(requestId)this.reply(context,settings,null,'Settings changed.',action,requestId);return;}
      const {result,error}=await this.readGroup(this.groupKey(entry.settings),entry.settings,action);
      if(requestId)this.reply(context,settings,result,error,action,requestId);
    });
  }
  refresh(context,raw,requestId){
    const entry=raw!==undefined?this.ensure(context,raw):this.visible.get(context);
    if(!entry){if(requestId)this.reply(context,settingsOf(raw),null,'Action is not available. Reopen its settings.','status',requestId);return Promise.resolve();}
    let job=this.reads.get(entry);
    if(!job){
      job=this.enqueue(async()=>{
        if(this.visible.get(context)!==entry)return {result:null,error:'Settings changed.'};
        return this.readGroup(this.groupKey(entry.settings),entry.settings,'status');
      });
      this.reads.set(entry,job);
      job.finally(()=>{if(this.reads.get(entry)===job)this.reads.delete(entry);}).catch(()=>{});
    }
    return job.then(({result,error})=>{if(requestId)this.reply(context,entry.settings,result,error,'status',requestId);});
  }
  preference(context,raw,enabled,requestId){
    const entry=this.ensure(context,raw);
    const action=typeof enabled==='boolean'?(enabled?'mic-config-on':'mic-config-off'):'preferences';
    return this.enqueue(async()=>{
      let result=null,error=null;
      try{if(this.visible.get(context)!==entry)throw Error('Settings changed.');
        this.log('CLI '+action+' started: '+entry.settings.exe);
        result=await this.run(entry.settings,action);
        this.log('CLI '+action+' finished: OK');
      }catch(e){error=String(e.message||e);this.log('CLI '+action+' failed: '+error);}
      this.send({event:'sendToPropertyInspector',context,payload:{type:'preferenceResult',settings:entry.settings,requestId,action,disableMic:result?.disableMic,applied:result?.applied,warning:result?.warning,error}});
    });
  }
  press(context){const entry=this.visible.get(context);if(!entry||this.presses.has(context))return Promise.resolve();this.presses.add(context);return this.enqueue(async()=>{try{if(this.visible.get(context)===entry)await this.readGroup(this.groupKey(entry.settings),entry.settings,'toggle');}finally{this.presses.delete(context);}});}
  keyDown(context,raw){
    if(raw!==undefined)this.ensure(context,raw);
    return this.press(context);
  }
  poll(){
    if(this.polling||this.reads.size||this.presses.size||this.visible.size===0)return Promise.resolve();
    this.polling=true;
    return this.enqueue(async()=>{
      try{
        const groups=new Map();for(const {settings} of this.visible.values())groups.set(this.groupKey(settings),settings);
        for(const [key,s] of groups){
          if(this.presses.size||this.reads.size)break;
          await this.readGroup(key,s,'status');
        }
      }finally{this.polling=false;}
    });
  }
}
module.exports={Controller,settingsOf,parseResult,callCLI,resolveCLI};
