'use strict';
const {Controller}=require('./core.js');
const {execFile}=require('node:child_process');
const fs=require('node:fs');const path=require('node:path');
const args=process.argv.slice(2);const arg=k=>args[args.indexOf(k)+1];
const port=arg('-port'),uuid=arg('-pluginUUID'),event=arg('-registerEvent');
if(!args.includes('-port')||!args.includes('-pluginUUID')||!args.includes('-registerEvent')||!/^\d+$/.test(port))process.exit(1);
const logPath=path.join(__dirname,'..','plugin.log');
function log(s){try{if(fs.existsSync(logPath)&&fs.statSync(logPath).size>1024*1024)fs.renameSync(logPath,logPath+'.old');fs.appendFileSync(logPath,new Date().toISOString()+' '+s+'\n');}catch{}}
const ws=new WebSocket('ws://127.0.0.1:'+port);
const send=m=>{if(ws.readyState===WebSocket.OPEN)ws.send(JSON.stringify(m));};
const ctl=new Controller(send,undefined,log);
log('Plugin 1.1.3 started');
let timer;
const browsing=new Set();
function browse(context,initialPath){
  if(browsing.has(context))return;
  browsing.add(context);
  log("Opening Windows file dialog");
  const reply=payload=>send({event:'sendToPropertyInspector',context,payload:{type:'browseResult',...payload}});
  const ps=path.join(process.env.SystemRoot||'C:\\Windows','System32','WindowsPowerShell','v1.0','powershell.exe');
  execFile(ps,['-NoLogo','-NoProfile','-STA','-ExecutionPolicy','Bypass','-File',path.join(__dirname,'browse.ps1')],{windowsHide:false,timeout:300000,encoding:'utf8',env:{...process.env,IPM_BROWSE_INITIAL:typeof initialPath==='string'&&initialPath?initialPath:''}},(err,out,stderr)=>{
    browsing.delete(context);
    if(err){const error=String(stderr||err.message).slice(0,600);log('Browse failed: '+error);reply({error});return;}
    try{reply(JSON.parse(out.trim()));}catch(e){log('Browse response could not be parsed: '+String(e));reply({error:'Could not retrieve the selected path.'});}
  });
}
ws.addEventListener('open',()=>{send({event,uuid});timer=setInterval(()=>ctl.poll().catch(e=>log(e)),3000);});
ws.addEventListener('message',e=>{
  try{
    const m=JSON.parse(e.data);
    if(m.action && m.action!=='com.insta360.webcam.privacy.mode.toggle')return;
    let task;
    switch(m.event){
      case 'willAppear': task=ctl.show(m.context,m.payload?.settings||{});break;
      case 'willDisappear': ctl.hide(m.context);break;
      case 'didReceiveSettings': task=ctl.settingsReceived(m.context,m.payload?.settings||{});break;
      case 'keyDown':
        task=ctl.keyDown(m.context,m.payload?.settings);break;
      case 'sendToPlugin':{
        const q=m.payload||{};
        log('Inspector request '+String(q.type)+' context='+String(m.context));
        if(q.type==='browse')browse(m.context,q.initialPath);
        else if(q.type==='preferences'||q.type==='setPreference')task=ctl.preference(m.context,q.settings||{},q.type==='setPreference'?q.enabled:undefined,q.requestId);
        break;
      }
    }
    task?.catch(err=>log(err));
  }catch(err){log(err);}
});
ws.addEventListener('error',()=>log('Stream Deck WebSocket error'));
ws.addEventListener('close',()=>{clearInterval(timer);process.exit(0);});
