// node bauen.js  ->  layouts.html (eine Datei, offline nutzbar)
const fs=require('fs'),p=__dirname+'/',r=f=>fs.readFileSync(p+'../beispiel/'+f,'utf8').replace(/</g,'\\u003c');
const v=fs.readFileSync(p+'vorlage.html','utf8');
fs.writeFileSync(p+'layouts.html',v.replace('/*DATA*/0',()=>r('handscanner-v3_pcbdata.json')).replace('/*PINS*/0',()=>r('handscanner-v3_pins.json')));
