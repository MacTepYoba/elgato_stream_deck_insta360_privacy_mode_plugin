'use strict';
const $=id=>document.getElementById(id);
const client=typeof SDPIComponents!=='undefined'?SDPIComponents.streamDeckClient:null;
let settings={},initialized=false,saving=false,writing=false,browsing=false,dirty=false;
let confirmedMic=null,request=null,requestTimer=null,sequence=0,browseTimer=null,readAfterSave=false;
function normalize(s={}){return {exe:(typeof s.exe==='string'?s.exe:'').trim().replace(/^"(.*)"$/, '$1'),camera:(typeof s.camera==='string'?s.camera:'').trim()};}
function current(){return normalize({exe:$('exe').value,camera:$('camera').value});}
function same(a,b){a=normalize(a);b=normalize(b);return a.exe.replace(/\\/g,'/').toLowerCase()===b.exe.replace(/\\/g,'/').toLowerCase()&&a.camera.toLowerCase()===b.camera.toLowerCase();}
function status(text,error=false){$('status').textContent=text;$('status').className=error?'error':'';}
function controls(){ $('save').disabled=!initialized||saving; $('browse').disabled=!initialized||browsing; $('mic').disabled=!initialized||!current().exe||writing||saving; }
function showSettings(s){settings=s||{};$('exe').value=normalize(settings).exe;$('camera').value=normalize(settings).camera;dirty=false;}
function bounded(p,ms){let timer;return Promise.race([Promise.resolve(p),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Stream Deck did not return settings.')),ms);})]).finally(()=>clearTimeout(timer));}
function clearRequest(){clearTimeout(requestTimer);request=null;requestTimer=null;writing=false;}
async function preference(enabled,afterSave=false){
 clearRequest();if(!normalize(settings).exe){confirmedMic=null;controls();return;}
 const id=String(Date.now())+'-'+(++sequence),write=typeof enabled==='boolean';request=id;writing=write;readAfterSave=afterSave;controls();status(write?'Saving microphone preference…':afterSave?'Settings saved. Reading microphone preference…':'Reading microphone preference…');
 requestTimer=setTimeout(()=>{if(request!==id)return;clearRequest();if(write&&confirmedMic!==null)$('mic').checked=confirmedMic;controls();status('No CLI response. Check the selected executable.',true);},35000);
 try{await client.send('sendToPlugin',{type:write?'setPreference':'preferences',settings:normalize(settings),enabled,requestId:id});}
 catch(e){if(request===id){clearRequest();if(write&&confirmedMic!==null)$('mic').checked=confirmedMic;controls();status(String(e.message||e),true);}}
}
async function save(micAfter){
 if(!initialized||saving)return false;
 const desired={...settings,...current()};if(desired.exe&&!/^(?:[a-z]:[\\/]|\\\\)/i.test(desired.exe)){status('Enter an absolute Windows path.',true);return false;}
 clearRequest();saving=true;controls();status('Saving settings…');
 let saved=false;
 try{
   await bounded(client.send('setSettings',desired),5000);
   for(let i=0;i<3;i++){
     const payload=await bounded(client.getSettings(),5000);
     if(same(payload?.settings,desired)){settings={...desired,...payload.settings};saved=true;break;}
     if(i<2)await new Promise(resolve=>setTimeout(resolve,150));
   }
   if(!saved)throw Error('Stream Deck returned different settings.');
   dirty=!same(current(),settings);status(dirty?'Settings saved. New edits are not saved.':'Settings saved.');
 }catch(e){dirty=true;status('Could not verify settings: '+String(e.message||e),true);}
 finally{saving=false;controls();}
 if(saved&&!dirty&&settings.exe){if(typeof micAfter==='boolean')await preference(micAfter);else await preference(undefined,true);}
 return saved;
}
function selectedPath(raw){let v=String(raw||'');const fake=/^C:\\fakepath\\/i.test(v);if(fake)v=v.replace(/^C:\\fakepath\\/i,'');try{if(fake||!/^(?:[a-z]:[\\/]|\\\\)/i.test(v))v=decodeURIComponent(v);}catch{}return /^(?:[a-z]:[\\/]|\\\\)/i.test(v)?v:null;}
function applySelectedPath(v){if(!/(?:^|[\\/])Insta360CLI\.exe$/i.test(v)){status('Select Insta360CLI.exe (not Insta360Toggle.exe).',true);return;} $('exe').value=v;dirty=true;void save();}
async function windowsBrowse(){if(!initialized||browsing)return;browsing=true;controls();status('Opening file dialog…');browseTimer=setTimeout(()=>{browsing=false;controls();status('File dialog did not respond. Enter the path manually.',true);},305000);try{await client.send('sendToPlugin',{type:'browse',initialPath:current().exe});}catch(e){clearTimeout(browseTimer);browsing=false;controls();status(String(e.message||e),true);}}
function receive(e){const r=e.payload;if(!r)return;
 if(r.type==='browseResult'){clearTimeout(browseTimer);browsing=false;controls();if(r.error)status(r.error,true);else if(r.path)applySelectedPath(r.path);else status('File selection cancelled.');return;}
 if(r.type!=='preferenceResult'||!request||r.requestId!==request||!same(r.settings,settings)||!same(current(),settings))return;
 const write=writing,wasSaved=readAfterSave;clearRequest();if(typeof r.disableMic==='boolean'&&!r.error){confirmedMic=r.disableMic;$('mic').checked=confirmedMic;}else if(write&&confirmedMic!==null)$('mic').checked=confirmedMic;
 controls();status(r.error||r.warning||(write?'Microphone preference saved.':wasSaved?'Settings saved.':'Settings loaded.'),!!(r.error||r.warning));
}
for(const id of ['exe','camera'])$(id).oninput=()=>{dirty=!same(current(),settings);if(dirty){clearRequest();confirmedMic=null;status('Click Save.');}controls();};
$('save').onclick=()=>void save();
$('browse').onclick=()=>{if(!initialized||browsing)return;try{$('filePicker').value='';$('filePicker').click();}catch{void windowsBrowse();}};
$('filePicker').onchange=()=>{const f=$('filePicker');if(!f.value&&!f.files?.length)return;const v=selectedPath(f.files?.[0]?.path)||selectedPath(f.value);if(v)applySelectedPath(v);else void windowsBrowse();};
$('mic').onchange=()=>{if(!initialized||!current().exe||writing||saving)return;const desired=$('mic').checked;if(confirmedMic===null)confirmedMic=!desired;if(dirty)void save(desired);else void preference(desired);};
async function initialize(){
 if(!client){status('SDPI library missing. Run install_plugin.bat again.',true);return;}
 client.sendToPropertyInspector.subscribe(receive);
 client.didReceiveSettings.subscribe(e=>{if(!initialized||saving||dirty)return;const s=e.payload?.settings;if(!s||same(s,settings))return;showSettings(s);void preference();controls();});
 try{const p=await bounded(client.getSettings(),10000);showSettings(p?.settings||{});initialized=true;controls();if(settings.exe)await preference();else status('Select Insta360CLI.exe or enter its folder.');}
 catch(e){status('Could not load Stream Deck settings: '+String(e.message||e),true);}
}
void initialize();
