// node extra/coil-detail.mjs [stack|detail|scanner] | solidcraft-cli run - ...
import {execFileSync} from 'node:child_process'
const mode=process.argv[2]||'stack', exploded=mode==='stack',full=mode==='scanner'
const {commands:base}=JSON.parse(execFileSync(process.execPath,['extra/motorized.mjs',full?'':'probe']))
const commands=[], add=(command,params)=>commands.push({command,params})
const paint=(body,color)=>add('appearance.assign',{bodies:[body],color})
function box(name,center,length,width,height,color){
add('solid.box',{name,body_name:name,operation:'new',center,length,width,height});paint(name,color)}
const skip=/RF winding|axial slice gradient|readout gradient/
for(let {command,params:p} of base){
 let n=p.body_name||p.bodies?.[0]||p.targets?.[0]||p.name
 if(skip.test(n))continue
 if(!full&&n==='Glass composite shaft')continue
 if(exploded&&/Sealed insert|Water |Tail cap|Quick change ferrule/.test(n)&&p.base)p.base[1]+=' - 39 mm'
 add(command,p)
}
const rf='RF transceiver helix'
add('solid.coil',{name:rf,body_name:rf,axis:'Y',base:[0,-12.35,0],turns:13,pitch:1.9,diameter:21.2,section_size:1,operation:'new'})
paint(rf,'#eb7027')
for(let side of [-1,1])for(let axial of [false,true]){
 let label=(side>0?'Upper ':'Lower ')+(axial?'Gy slice':'Gx readout')
 let t=axial?2:3,z=side*(exploded?(axial?42:25):(axial?20:17.5))
 // The illustrative loops are on the +Z side of each carrier, within its original envelope.
 box(label+' substrate',[0,0,z-.12],64,64,t-.24,axial?'#6c52bc':'#078f88')
 let plane=z+t/2-.12
 for(let sign of [-1,1])for(let k=0;k<3;k++){
  let a=26-4*k,b=55-4*k,x=axial?0:sign*15,y=axial?sign*15:0
  let w=axial?b:a,h=axial?a:b
  let id=label+(sign>0?' positive ':' negative ')+(k+1)
  box(id,[x,y,plane],w,h,.24,'#ffb35a')
  add('solid.box',{name:id+' window',operation:'cut',targets:[id],center:[x,y,plane],length:w-2.4,width:h-2.4,height:1})
  add('solid.box',{name:id+' break',operation:'cut',targets:[id],center:[x,y-h/2+.6,plane],length:2,width:2,height:1})
 }
 for(let x of [-4,4])box(label+' pad '+x,[x,-30,plane],5,2,.24,'#ffc967')
}
if(!full){
 for(let side of [-1,1]){
 let name=(side>0?'Upper':'Lower')+' pole face'
 if(exploded&&side>0)continue
 add('solid.cylinder',{name,body_name:name,base:[0,0,exploded?-59:(side>0?21:-27)],radius:45,height:6,operation:'new'})
 paint(name,'#9fb5cf')
 }
}
console.log(JSON.stringify({commands}))
