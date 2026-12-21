// SolidCraft CLI script generator. node extra/motorized.mjs [open|probe] > /tmp/assembly.json
const mode=process.argv[2],cmd=[],bodies=[],pi=Math.PI
const navy='#24384f',dark='#122337',aqua='#19afaa',metal='#91aabd',al='#d7e3ed',cu='#ee8734',gold='#ecb84c',violet='#7669cf',blue='#169fde',green='#218477',red='#f05b44'
const add=(command,params)=>cmd.push({command,params})
add('parameters.add',{name:'travel',expression:'0 mm'})
add('parameters.add',{name:'turn',expression:'0 deg',unit:'deg'})
let moving=false
const yy=y=>moving?'travel + ('+y+' mm)':y
function solid(command,name,color,params,V){
 add('solid.'+command,{...params,name,body_name:name,operation:'new'})
 add('appearance.assign',{bodies:[name],color})
 bodies.push({name,V})
}
function box(name,x,y,z,length,width,height,color){
 solid('box',name,color,{center:[x,yy(y),z],length,width,height},length*width*height)
}
function cyl(name,x,y,z,r,h,color,hole=0,vertical=false){
 let p={base:[x,yy(y),z],axis:vertical?[0,0,1]:[0,1,0],height:h,radius:r}
 solid('cylinder',name,color,p,pi*r*r*h)
 if(hole)cut(name,'bore',x,y,z,hole,h,vertical)
}
function cut(name,id,x,y,z,r,h,vertical=false){
 add('solid.cylinder',{name:name+' '+id,targets:[name],operation:'cut',axis:vertical?[0,0,1]:[0,1,0],base:[x,yy(y),z],height:h,radius:r})
 bodies.find(b=>b.name===name).V-=pi*r*r*h
}
const disk=(n,x,y,z,r,h,col,hole=0)=>cyl(n,x,y,z,r,h,col,hole,true)
function mount(n,y,z,w,d,h,bore){
 box(n,0,y,z,w,d,h,al);cut(n,'clearance',0,y-d/2,0,bore,d)
}
moving=true
cyl('Sealed insert',0,-13,0,7.8,26,navy)
for(let [id,x,z,r,y,h] of [['A',-3,-1,2.4,-12,24],['B',3,2,1.65,-9,16],['C',2,-3,1.15,-3,8]]){
 let X='('+x+' mm)*cos(turn) - ('+z+' mm)*sin(turn)',Z='('+x+' mm)*sin(turn) + ('+z+' mm)*cos(turn)'
 cut('Sealed insert','channel '+id,X,y,Z,r,h)
 cyl('Water '+id,X,y,Z,r,h,blue)
}
cyl('Tail cap',0,13,0,7.8,1,aqua)
cyl('Quick change ferrule',0,-20,0,7.6,7,gold,5)
cyl('Glass composite shaft',0,-140,0,5,127,al)
moving=false
cyl('Fixed RF bobbin',0,-17,0,10,34,al,8.5)
for(let i=0;i<13;i++)cyl('RF winding '+(i+1),0,-12.6+2*i,0,11.1,1.2,cu,10)
for(let s of [-1,1]){
 let n=s<0?'Entry':'Exit'
 cyl(n+' collar',0,s*15.5-1.5,0,11,3,navy,10)
 box(n+' probe foot',0,s*15.5,-13.5,10,3,5,navy)
}
box('RF matching board',20,0,-15,14,30,2,green)
for(let y of [-8,0,8])disk('Tuner '+y,20,y,-14,2.8,4,al)
if(mode!=='probe'){
box('Deck',36,-132,-68,230,440,8,navy)
for(let x of [-65,137])for(let y of [-336,72])disk('Isolation pad '+x+' '+y,x,y,-78,9,6,dark)
for(let s of [-1,1]){
 if(s>0&&mode==='open')continue
 const n=s>0?'Upper ':'Lower '
 box(n+'flux return',0,10,s*57,120,128,14,navy)
 disk(n+'magnet pack',0,0,s>0?27:-50,46,23,metal)
 disk(n+'pole shoe',0,0,s>0?21:-27,45,6,al)
 box(n+'axial slice gradient',0,0,s*20,64,64,2,violet)
 box(n+'readout gradient',0,0,s*17.5,64,64,3,aqua)
 for(let x of [-49,49])for(let y of [-42,62]){
 let k=n+'fastener '+x+' '+y
 if(s>0){disk(k,x,y,64,4,3,metal,1.7);disk(k+' socket',x,y,64,1.7,2,dark)}
 }
}
box('Magnetic back iron',0,63,0,120,22,100,navy)
mount('Fixed steady rest',-79,-25,30,10,78,9)
cyl('Low friction guide',0,-84,0,9,10,aqua,5.2)
for(let s of [-1,1]){
 let x=28*s,n=s>0?'Right ':'Left '
 cyl(n+'guide rail',x,-256,-40,5,158,metal)
 for(let y of [-261,-93]){
 box(n+'rail post '+y,x,y,-46,20,10,36,al)
 cut(n+'rail post '+y,'seat',x,y-5,-40,5,10)
 cyl(n+'rail end '+y,x,y-5,-40,5,10,metal)
 }
}
for(let y of [-261,-93]){
 box('Thrust pedestal '+y,0,y,-46,25,10,36,navy)
 cut('Thrust pedestal '+y,'race',0,y-5,-40,9,10)
 cyl('Thrust bearing '+y,0,y-5,-40,9,10,metal,4)
}
cyl('Axial lead screw',0,-279,-40,4,191,gold)
for(let i=0;i<9;i++)cyl('Screw detail '+i,0,-252+i*3,-40,4.35,1,cu,4)
function motor(n,y,z){
 box(n+' rotor housing',0,y+19,z,36,30,36,dark)
 for(let d of [0,34])box(n+' end bell '+d,0,y+d+2,z,36,4,36,metal)
 cyl(n+' output',0,y+38,z,2.5,16,metal)
 for(let x of [-14,14])for(let dz of [-14,14])cyl(n+' bolt '+x+' '+dz,x,y-2,z+dz,2,2,al)
 box(n+' plug',0,y+9,z+21,13,9,6,al)
}
motor('Feed',-335,-40)
box('Feed bracket',0,-294,-43,44,6,42,al)
cut('Feed bracket','motor clearance',0,-297,-40,6,6)
function coupling(n,y,z,r){
 cyl(n+' motor hub',0,y,z,9,7,aqua,2.5)
 cyl(n+' isolator',0,y+7,z,8,2,dark)
 cyl(n+' driven hub',0,y+9,z,9,8,aqua,r)
}
coupling('Feed',-288,-40,4)
moving=true
box('Moving table',0,-160,-21,80,94,6,metal)
for(let x of [-28,28])for(let y of [-182,-138]){
 let n='Slide '+x+' '+y
 box(n,x,y,-37,22,24,26,navy)
 cut(n,'liner seat',x,y-12,-40,8,24)
 cyl(n+' liner',x,y-12,-40,8,24,aqua,5.1)
 for(let j of [-7,7])disk(n+' bolt '+j,x,y+j,-18,3,2,al,1.25)
}
box('Nut carrier',0,-160,-38,24,22,28,al)
cut('Nut carrier','nut seat',0,-171,-40,8,22)
cyl('Feed nut',0,-171,-40,8,22,gold,4)
motor('Index',-196,0)
mount('Index motor plate',-155,2,42,6,40,6)
coupling('Index',-149,0,5)
mount('Rotary bearing block',-120,-2,32,12,32,11)
cyl('Spindle bearing',0,-126,0,11,12,metal,5)
cyl('Angle code wheel',0,-111,0,15,2,dark,5)
for(let i=0;i<12;i++){
 let a='('+i*30+' deg + turn)'
 cyl('Index tick '+i,'(-12 mm)*sin'+a,-109,'12 mm*cos'+a,i?.65:1.35,.4,i?al:gold)
}
box('Encoder support',21,-116.75,-1,10,16.5,34,navy)
box('Optical pickup',17,-107,0,12,3,8,red)
moving=false
for(let y of [-220,-100]){
 box('Limit support '+y,-48,y,-44,8,12,40,metal)
 box('Travel sensor '+y,-48,y,-21,12,10,6,red)
}
// The side bay contains functional envelopes, not routed electronics.
box('Console floor',100,-199,-62,94,260,4,metal)
for(let x of [55,145])box('Console side '+x,x,-199,-39,4,260,42,navy)
for(let y of [-327,-71])box('Console end '+y,100,y,-39,86,4,42,navy)
for(let [n,y,col,count] of [['RF switch and preamp',-99,aqua,3],['Pulse console and ADC',-158,green,2],['Gradient drivers',-218,violet,2],['Motor control and DC',-284,green,3]]){
 for(let x of [65,135])for(let dy of [-18,18])disk(n+' spacer '+x+' '+dy,x,y+dy,-60,2.5,6,gold)
 box(n,100,y,-53,80,48,2,col)
 for(let i=0;i<count;i++){
 let x=100+25*(i-(count-1)/2)
 box(n+' module '+i,x,y,-47,19,21,10,dark)
 if(y<=-218)for(let f=-2;f<=2;f++)box(n+' fin '+i+' '+f,x+3.5*f,y,-37,1.5,19,10,metal)
 else box(n+' shield '+i,x,y,-41,18,20,2,al)
 }
 box(n+' header',100,y-18,-48,32,8,8,al)
}
for(let x of [76,96,116]){
 cyl('Signal jack '+x,x,-69,-38,5,10,gold,2)
 cyl('Signal dielectric '+x,x,-69,-38,2,9,al)
}
box('Data socket',84,-335,-40,18,12,13,metal)
box('Data insert',84,-342,-40,14,2,8,dark)
cyl('DC inlet',120,-340,-40,7,11,dark,3)
if(mode!=='open'){
 box('Console cover',100,-199,-16,94,260,4,al)
 box('Status window',100,-263,-13,70,44,2,dark)
 for(let i=0;i<5;i++)box('Display level '+i,79+i*10,-264,-11.8,6,6+i*4,.4,aqua)
 for(let i=0;i<10;i++)box('Cooling slot indicator '+i,100,-107-6*i,-13.8,61,3,.4,navy)
 for(let x of [78,100,122])disk('Panel button '+x,x,-307,-14,6,3,x===122?red:navy)
 for(let x of [60,140])for(let y of [-321,-77])disk('Cover screw '+x+' '+y,x,y,-14,3,1,metal,1.3)
}
}
console.log(JSON.stringify({commands:cmd,expect:{volume_mm3:bodies.reduce((a,b)=>a+b.V,0),bodies:bodies.length,bbox:mode==='probe'?{min:[-11.1,-140,-16],max:[27,17,11.1]}:{min:[-79,-352,-78],max:[151,88,mode==='open'?50:67]}}}))
