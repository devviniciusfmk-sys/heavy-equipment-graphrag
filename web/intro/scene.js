// A frame is a pure function of scene, progress, language and stage size.
// Physical dimensions in metres. The callouts have fixed reading sizes in CSS px.
import * as T from 'three'
import { cue } from './timeline.js'
import { labels, sectionTitle } from './recordings.js'
import {GLTFLoader} from '../machine3d/vendor/examples/jsm/loaders/GLTFLoader.js'
const V=T.Vector3,pi=Math.PI
const ease=x=>x*x*(3-2*x)
const span=(x,a,b)=>ease(Math.min(1,Math.max(0,(x-a)/(b-a))))
const mix=(a,b,f)=>a+(b-a)*f
const vec=(x,y,z)=>new V(x,y,z)
const gold=0xffbd29,cream=0xfff7d0
const scene=new T.Scene(), camera=new T.PerspectiveCamera(32,1,.045,100)
const unit=vec(1,1,1)
const upper=new T.Group(),objects=new T.Group(),lower=new T.Group()
const projection=new T.Group()
let renderer,root,seal,answers,symptom,W,H,scale,small,pt,distance,mini
const words=(en,br)=>pt?br:en
const plane=new T.PlaneGeometry(1,1),ball=new T.SphereGeometry(1,20,12)
const tube=new T.CylinderGeometry(1,1,1,12),up=vec(0,1,0)
const ring=new T.TorusGeometry(1,.085,10,48)
const solid=(color)=>new T.MeshBasicMaterial({color})
const pool=new Map(),maps=new Map()
function mesh(key,g,mat,parent=projection){
  let obj=pool.get(key)
  if(!obj){
    obj=new T.Mesh(g,mat())
    pool.set(key,obj)
    parent.add(obj)
  }
  obj.visible=true
  obj.quaternion.identity()
  obj.scale.copy(unit)
  return obj
}
function texture(key,w,h,draw){
  if(!maps.has(key)){
    const canvas=document.createElement('canvas')
    canvas.width=w*3;canvas.height=h*3
    const ctx=canvas.getContext('2d')
    ctx.scale(3,3)
    draw(ctx,w,h)
    const map=new T.CanvasTexture(canvas)
    map.colorSpace=T.SRGBColorSpace
    map.anisotropy=4
    maps.set(key,map)
  }
  return maps.get(key)
}
function softFloor(x,y,z,width,depth){
  const map=texture('contact',128,128,c=>{
    const g=c.createRadialGradient(64,64,0,64,64,64)
    g.addColorStop(0,'#060e12e0');g.addColorStop(.66,'#0c151993');g.addColorStop(1,'#10161900')
    c.fillStyle=g;c.fillRect(0,0,128,128)
  })
  const o=new T.Mesh(plane,new T.MeshBasicMaterial({map,transparent:true,depthWrite:false}))
  o.rotation.x=-pi/2;o.scale.set(width,depth,1);o.position.set(x,y,z)
  lower.add(o);floorPlanes.push(o)
}
const pieces=[]
const floorPlanes=[]
function materials(name,node){
  node.traverse(o=>{
    if(!o.isMesh)return
    const src=o.material
    const inside=name==='swing-motor-seal',drive=name==='body-drive'
    const paint=src.name.startsWith('paint.')
    const dark=src.name.startsWith('rubber.')||src.name.startsWith('black.')
    const metal=src.metalness>.56
    const color=inside?(dark?0xb46304:gold):paint?0xe4e9ec:src.color
    const normal=new T.MeshPhongMaterial({
      color,shininess:inside?45:metal?38:14,specular:inside?0xffdf91:metal?0x596773:0x151a1e,
      side:T.DoubleSide,emissive:inside?0x6f3400:0x000000
    })
    if(src.name.startsWith('glass.')){normal.color.set(0x304a58);normal.specular.set(0xb0d5ee)}
    // Preserve the real paint contours without overlaying every internal triangle.
    const ghost=new T.MeshLambertMaterial({color:paint?0xacc4cc:0x657985,transparent:true,
      opacity:.15,depthWrite:false,side:T.FrontSide})
    o.material=normal
    o.userData.original=normal.color.clone()
    pieces.push({o,normal,ghost,inside,drive,paint,amber:src.name.startsWith('amber.')})
  })
}
export async function initialize(stage, data, context) {
  answers = data.answers
  symptom = data.symptom
  root = stage
  const model = new URL('../machine3d/px210-real.glb', import.meta.url)
  // All parts receive studio materials below. Skip the original embedded dirt maps
  // before decoding them, so the loader never creates temporary image URLs.
  const loader = new GLTFLoader()
  loader.register(() => ({ name: 'studioMaterials', loadTexture: () => Promise.resolve(null) }))
  const glb = await loader.loadAsync(model.href)
  const canvas = context.canvas
  renderer = new T.WebGLRenderer({ canvas, context, alpha: true, antialias: true })
  // Respect native density on 1× displays. Supersampling there multiplies fragment work.
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1))
  stage.dataset.model = 'px210-real.glb'
  for(const node of [...glb.scene.children]){
    const name=node.name
    if(name.startsWith('marker-'))continue
    const chassis=/^(body-(track|under)|sprocket-nut|shell-sprocket-nut|slew-bearing|shell-slew-bearing)$/.test(name)
    ;(chassis?lower:upper).add(node)
    materials(name,node)
    if(name==='swing-motor-seal')seal=node
  }
  if(!seal)throw Error('Missing seal')
  softFloor(0,-.008,0,7,4.7)
  for(const z of [-1.18,1.18])softFloor(0,-.006,z,5.9,1.35)
  objects.add(upper,lower)
  const sun=new T.DirectionalLight(0xfff2db,2.03)
  sun.position.set(-4,7,5)
  const rim=new T.DirectionalLight(0xd7e5ff,1.74)
  rim.position.set(2,3,-6)
  scene.add(objects,camera,projection,new T.HemisphereLight(0xf3faff,0x777468,1.57),sun,rim)
  // Capture an inset from the actual model and project the same physical seal into it.
  W=480;H=280;small=false
  renderer.setSize(W,H,false)
  const p=position(1,1)
  renderer.render(scene,camera)
  mini=texture('inset',W,H,(c,w,h)=>{
    c.drawImage(canvas,0,0,w,h)
    for(const [radius,color] of [[20,'#152124'],[14,'#ffc136']]){
      c.beginPath();c.arc(p.x,p.y,radius,0,2*pi);c.fillStyle=color;c.fill()
    }
  })
  size()
}
function size(){
  W=root.clientWidth;H=root.clientHeight;small=W<590
  scale=Math.min(W/820,H/660)
  camera.aspect=W/H;camera.updateProjectionMatrix()
  renderer.setSize(W,H,false)
}
// The whole machine opens up before the camera travels to the actual GLB seal.
function position(n,t){
  const opening=n===2?span(t,0,.127):n>=3&&n<=5?1:0
  const zoom=n===2?span(t,.148,.411):opening
  const training=n===7?span(t,.17,.7):0
  upper.rotation.y=n===1?mix(-.135,.09,span(t,0,1)):n===6?.03:
    n===7?mix(.03,.55,span(t,0,1)):.09
  upper.position.y=n===6?.026*Math.sin(t*pi*28)*(1-.8*span(t,.64,1)):0
  upper.position.x=n===6?.018*Math.sin(t*pi*22):0
  const fault=n===1?span(t,.12,.32)*(.85+.15*Math.cos(t*pi*8)):opening
  for(const {o,normal,ghost,inside,drive,paint,amber} of pieces){
    o.visible=true;o.material=normal
    normal.color.copy(o.userData.original)
    // A refusal must not identify a part, even through the GLB's amber boom decal.
    if(n===6){
      if(amber)normal.color.setHex(0xe4e9ec)
      if(inside)o.visible=false
    }else if(inside)normal.emissiveIntensity=.55+fault*1.1
    else if(opening>0){
      if(drive){
        normal.color.setHex(0x39444c)
        normal.color.lerp(o.userData.original,1-zoom)
      }else{
        const vanish=span(zoom,.1,.82)
        ghost.opacity=mix(1,paint?.13:.055,opening)*(1-vanish)
        o.visible=ghost.opacity>.003
        o.material=ghost
      }
    }
  }
  for(const o of floorPlanes)o.visible=zoom<.38
  const part=seal.getWorldPosition(new V())
  const wide=small?11.2:10.85
  const far=Math.max(wide/(2*Math.tan(16*pi/180)*camera.aspect),6.25/(2*Math.tan(16*pi/180)))
  const near=.40/(2*Math.tan(16*pi/180)*Math.min(.259*camera.aspect,.245))
  const sweep=(n===2?0:n===3?t:n===4?1+t:n===5?2+t:0)
  const az=mix(.36,.87+.16*sweep,zoom)
  const elev=mix(.365,.674+.05*Math.sin(sweep*pi/2),zoom)
  const aim=vec(2.25,2.08,0).lerp(part,zoom)
  distance=far*Math.pow(near/far,zoom)*(1+training*.72)
  const dir=new V().setFromSphericalCoords(distance,pi/2-elev,az)
  camera.position.copy(aim).add(dir)
  camera.lookAt(aim)
  const fx=mix(.5,.217,zoom)-training*.213
  const fy=mix(.50,.575,zoom)
  camera.setViewOffset(W,H,W*(.5-fx),H*(.5-fy),W,H)
  camera.updateMatrixWorld()
  const p=part.clone().project(camera)
  root.dataset.seal=[(1+p.x)*W/2,(1-p.y)*H/2].map(x=>x.toFixed(2)).join(',')
  root.dataset.eye=camera.position.toArray().map(x=>x.toFixed(4)).join(',')
  root.dataset.zoom=zoom.toFixed(4)
  return {part,x:(1+p.x)*W/2,y:(1-p.y)*H/2,zoom,opening,fault,training}
}
// Lay out annotations in perspective; depth is expressed as a fraction of the target distance.
function point(x,y,d=.65){
  const dir=vec(2*x/W-1,1-2*y/H,.2).unproject(camera).sub(camera.position)
  return dir.multiplyScalar(distance*d/dir.dot(camera.getWorldDirection(new V()))).add(camera.position)
}
const px=(v,d=.65)=>v*2*Math.tan(16*pi/180)*distance*d/H
function face(key,tex,x,y,w,h,d=.65,yaw=0,roll=0,alpha=1){
  const o=mesh(key,plane,()=>new T.MeshBasicMaterial({map:tex,transparent:true,depthWrite:false,side:T.DoubleSide}))
  o.material.map=tex;o.material.opacity=alpha
  o.position.copy(point(x,y,d));o.scale.set(px(w,d),px(h,d),1)
  o.quaternion.copy(camera.quaternion);o.rotateY(yaw);o.rotateZ(roll)
  o.renderOrder=10+Math.round((1-d)*100)
  return o
}
function wire(key,a,b,width=2,color=gold){
  const len=a.distanceTo(b)
  if(len<.000001)return
  const line=mesh(key,tube,()=>solid(color))
  line.material.color.set(color)
  line.position.lerpVectors(a,b,.5)
  line.scale.set(px(width/2),len,px(width/2))
  line.quaternion.setFromUnitVectors(up,b.clone().sub(a).normalize())
}
function halo(key,x,y,r,d=.65,color=gold){
  const o=mesh(key,ring,()=>solid(color))
  o.material.color.set(color);o.position.copy(point(x,y,d));o.scale.setScalar(px(r,d))
  o.quaternion.copy(camera.quaternion)
}
function dot(key,p,r,color=gold){
  const o=mesh(key,ball,()=>solid(color))
  o.material.color.set(color);o.position.copy(p);o.scale.setScalar(px(r))
}
function signal(n,t,{x,y,fault}){
  const f=span(t,.1,.28)
  if(f<=0)return
  const u=small?.72:1
  const r=(13+5*Math.cos(t*pi*8))*u*f
  dot('beacon',point(x,y,.49),6*u*f)
  halo('fault',x,y,r,.49)
  const lift=span(t,.17,.37)
  if(!lift)return
  const h=H*.215*lift
  wire('fault-leader',point(x,y-r,.49),point(x,y-h,.49),1.6)
  const tag=texture('fault',74,34,(c,w,h)=>{
    c.fillStyle='#ffbd29';c.fillRect(0,0,w,h)
    c.fillStyle='#182024';c.font='bold 21px Arial';c.textAlign='center';c.fillText(answers[0].names[0],37,24)
  })
  face('fault-tag',tag,x,y-h,74*u*lift,34*u*lift,.47)
}
export function draw(n,t,lang){
  pt=lang==='pt'
  if(n<2||n>5||t<=.392&&n===2)root.dataset.path='[]'
  if(root.dataset.landed)root.dataset.landed=''
  if(W!==root.clientWidth||H!==root.clientHeight)size()
  for(const o of pool.values())o.visible=false
  const p=position(n,t)
  frame(n,t,p)
  renderer.render(scene,camera)
}
const ink='#172327',honey='#ffbf34',paper='#fffdf2'
function text(c,s,x,y,font,color=ink,width=999,align='left'){
  c.fillStyle=color;c.font=font;c.textAlign=align;c.fillText(s,x,y,width)
}
function pathLine(k,nodes,progress,width=2.7,color=gold){
  const lengths=nodes.slice(1).map((v,i)=>v.distanceTo(nodes[i]))
  const len=lengths.reduce((a,b)=>a+b,0)
  let offset=0
  for(let i=0;i<lengths.length;i++){
    const f=Math.min(1,(progress*len-offset)/lengths[i])
    if(f<=0)break
    const end=nodes[i].clone().lerp(nodes[i+1],f)
    wire(k+i,nodes[i],end,width,color)
    if(f<.99999)dot(k+'tip',end,width*2.2,cream)
    offset+=lengths[i]
  }
}
function graph(n,t,p){
  const fold=n===2?0:n===3?span(t,0,.38):1
  const a=answers[n===5&&t>=cue.swap?1:0]
  const xx=mix(.471,.425,fold)*W
  const u=small?.68:Math.min(1.1,scale)
  const base=point(p.x+.048*W,p.y,.62)
  const nodes=Array.from({length:4},(_,i)=>point(xx,mix(.194+.199*i,.33+.116*i,fold)*H,.63+.026*i))
  const lamp=n===2?(t-.33)/.145:5
  const kinds=pt?['FALHA','CAUSA','REPARO','TORQUE']:['FAULT','CAUSE','REPAIR','TORQUE']
  const names=labels(a,pt?'pt':'en')
  root.dataset.path=JSON.stringify(a.ids.slice(0,Math.min(4,Math.max(0,Math.floor(lamp+.42)))))
  for(let i=0;i<4;i++){
    const f=i===0?span(t,.377,.415):span(lamp,i-.04,i+.58)
    const drawn=n===2?f:1
    if(drawn<=0)break
    const pts=i?[nodes[i-1],nodes[i]]:[base,point(W*.379,p.y,.625),point(W*.379,H*mix(.194,.33,fold),.63),nodes[0]]
    pathLine('link'+i,pts,drawn,3*u)
    const open=n===2?span(lamp,i+.47,i+.78):1
    if(open<=0)continue
    const r=(13-5*fold)*u*open
    const node=mesh('edge'+i,ball,()=>new T.MeshPhongMaterial({color:gold,specular:0xffe693,shininess:32}))
    node.position.copy(nodes[i]);node.scale.setScalar(px(r))
    const pulse=n===2?span(lamp,i+.5,i+1.47):1
    if(pulse<1){
      const q=nodes[i].clone().project(camera)
      halo('pulse'+i,(q.x+1)*W/2,(1-q.y)*H/2,r*(1.25+.8*pulse),.63+.026*i)
    }
    if(fold>=.9)continue
    const label=texture('label'+pt+i+a.ids[i],328,86,(c,w,h)=>{
      text(c,kinds[i],0,21,'bold 17px monospace',honey)
      const title=names[i]
      const lines=title.length>26?[title.slice(0,title.lastIndexOf(' ',23)),title.slice(title.lastIndexOf(' ',23)+1)]:[title]
      lines.forEach((line,j)=>text(c,line,0,50+j*26,'bold 24px Arial',paper,325))
    })
    const w=W*.453,h=w*86/328
    face('caption'+i,label,xx+W*(.27+.055*(1-open)),H*(.194+.199*i)+h*.14,w,h,.59+.025*i,-.09*(1-open),0,open*(1-span(fold,0,.9)))
  }
  return nodes[3]
}
function plate(n,t){
  const s=n===5?span(t,cue.swap-.09,cue.swap+.09):0
  const a=answers[n===5 && t>=cue.swap?1:0]
  const tex=texture('serial'+pt+a.machine.serial,220,44,(c,w,h)=>{
    c.fillStyle='#172024';c.fillRect(0,0,w,h)
    c.fillStyle=honey;c.fillRect(0,0,5,h)
    text(c,words('SERIAL','SÉRIE'),18,29,'bold 18px monospace',paper)
    text(c,String(a.machine.serial),202,32,'bold 26px monospace',honey,100,'right')
  })
  const w=Math.min(.31*W,224)
  face('serial',tex,W*.96-w/2,H*.082,w,w*.2,.56,(s-(s>=.5?1:0))*pi)
}
function pageTexture(a,isBulletin,showValue){
  const rev=a.source.revision
  return texture('page'+pt+rev+showValue,320,374,(c,w,h)=>{
    const accent=isBulletin?'#225d58':ink
    c.fillStyle=paper;c.fillRect(0,0,w,h)
    c.fillStyle=accent;c.fillRect(0,0,w,64)
    text(c,isBulletin?words('BULLETIN','BOLETIM'):words('SERVICE MANUAL','MANUAL DE SERVIÇO'),19,40,'bold 20px Arial',paper,193)
    text(c,isBulletin?rev:'REV. '+rev,w-16,40,'bold 21px monospace',honey,78,'right')
    text(c,a.machine.model,20,100,'bold 19px monospace','#4f6165')
    text(c,sectionTitle(a,pt?'pt':'en'),20,140,'bold 23px Arial',ink,280)
    c.fillStyle='#acb6b1';c.fillRect(20,158,280,1.5)
    const context=isBulletin?
      words('From serial '+a.step.serial_from,'A partir da série '+a.step.serial_from):
      words('Before serial '+a.step.serial_to,'Para séries abaixo de '+a.step.serial_to)
    text(c,context,20,197,'bold 21px Arial',ink,281)
    const lines=isBulletin?[words('The torque is','O torque é de'),a.value+'.']:
      [words('The seal torque is','O torque do retentor é de'),a.value+'.']
    if(showValue)text(c,lines[0],20,237,'22px Arial',ink,280)
    if(showValue)text(c,lines[1],20,282,'bold 35px Arial',ink)
    c.fillStyle=accent;c.fillRect(20,313,280,2)
    text(c,words('Hydraulic lockout first','Bloqueie o circuito hidráulico'),20,348,'bold 18px Arial',accent,280)
  })
}
function leaf(key,a,bulletin,f,mark,leave,showValue=true){
  const x=W*(.716+.165*(1-f)+.51*leave)
  const y=H*(.528-.064*(1-f)-.18*leave)
  const w=Math.min(W*.469,H*.61)*(.82+.18*f)
  const h=w*374/320,depth=.76+.105*(1-f)+.07*leave
  const yaw=1.08*(1-f)-.067+.65*leave,roll=-.026+.15*(1-f)-.31*leave
  const page=face(key,pageTexture(a,bulletin,showValue),x,y,w,h,depth,yaw,roll,f*(1-leave))
  const backing=texture('back',80,88,(c,w,h)=>{
    c.fillStyle='#aab7b8';c.fillRect(0,0,w,h)
  })
  for(let j=1;j<=2;j++){
    const back=face(key+'back'+j,backing,x-j*w*.018,y+j*w*.022,w,h,depth+.006*j,yaw,roll+.018*j,.73*f*(1-leave))
    back.renderOrder=page.renderOrder-j
  }
  if(mark>0){
    const high=texture('highlight',10,10,c=>{c.fillStyle='#ffbf1e';c.fillRect(0,0,10,10)})
    const sw=mark*.915
    page.updateMatrixWorld()
    const o=face(key+'mark',high,x,y,w*sw,h*.24,depth,yaw,roll,.43*f*(1-leave))
    o.position.copy(page.localToWorld(vec(-.457+sw/2,-.165,.0005)))
    o.material.premultipliedAlpha=true;o.material.blending=T.MultiplyBlending
    o.renderOrder=page.renderOrder+1
  }
  return {x,y,w,h}
}
function valueFromPage(key,a,leaf,f,p,opacity=1){
  if(f<=0||opacity<=0)return
  if(f>=1)root.dataset.landed=a.value
  const tex=texture('value'+a.value,240,72,(c,w,h)=>{
    c.fillStyle=honey;c.fillRect(0,0,w,h)
    text(c,a.value,120,52,'bold 46px Arial',ink,222,'center')
  })
  const x=mix(leaf.x-leaf.w*.20,p.x,f)
  const y=mix(leaf.y+leaf.h*.2,p.y+.205*H,f)-.25*H*Math.sin(f*pi)
  const w=Math.min(W,H*1.45)*(.15+.185*f)
  face(key,tex,x,y,w,w*.3,.66-.31*f,-.42*Math.sin(f*pi),.065*Math.sin(f*pi),opacity*span(f,0,.1))
  if(f>.94)wire('pin',point(p.x,p.y+.097*H,.46),point(p.x,y,.44),2)
}
function sources(n,t,p,end){
  const start=n===3?span(t,.235,.58):1
  const mark=n===3?span(t,.59,.85):1
  const depart=n===5?span(t,.04,cue.swap):0
  const release=n===5?span(t,0,.13):0
  const attach=n===5?span(t,.19,cue.bulletin):0
  if(start>0){
    if(depart<1){
      const doc=leaf('manual',answers[0],false,start,mark,depart)
      if(n===4||n===5)valueFromPage('answer',answers[0],doc,n===4?span(t,.045,cue.manual):1,p,1-depart)
    }
    const w=Math.min(W*.469,H*.61)
    const target=point(W*.716-w*.47,H*.64,.73)
    const travel=release<1?start*(1-release):attach
    pathLine('citation',[end,point(W*.465,H*.64,.72),target],travel,small?2:3)
    if(attach>0){
      const bulletin=leaf('bulletin',answers[1],true,attach,span(t,.354,.48),0,t>=cue.bulletin)
      valueFromPage('answer',answers[1],bulletin,span(t,.455,cue.landing),p)
    }
  }
}
function frame(n,t,p){
  if(n===1)signal(n,t,p)
  if(n>=2&&n<=5){
    if(p.zoom>.48){
      const w=Math.min(W*.229,H*.263)
      face('mini',mini,W*.021+w/2,H*.09,w,w*280/480,.43,0,0,span(p.zoom,.48,1))
    }
    if(n!==2||t>.392)plate(n,t)
    const end=graph(n,t,p)
    if(n>=3)sources(n,t,p,end)
  }
  if(n===6)lock(t)
  if(n===7)training(t,p)
}
const padlockArc=new T.TorusGeometry(1,.22,16,42,pi)
const lockFace=new T.BoxGeometry(1,1,1)
function lock(t){
  // Use the open space beneath the boom, independent of the seal position.
  const spanHeight=Math.min(H,W/1.75)
  const x=.5*W+.285*spanHeight,y=.5*H+.16*spanHeight
  const close=span(t,.425,.57)
  const bump=1+.12*Math.sin(pi*span(t,.38,.64))
  const unit=spanHeight*.067*bump
  const a=mesh('arch',padlockArc,()=>new T.MeshPhongMaterial({color:0xf2f6f5,shininess:40}))
  const r=unit*.68
  const yy=y-unit*(1+.52*(1-close))
  a.position.copy(point(x,yy,.55))
  a.quaternion.copy(camera.quaternion)
  a.scale.setScalar(px(r,.55))
  for(const sign of [-1,1]){
    const X=x+sign*r
    wire('stem'+sign,point(X,yy,.55),point(X,y-unit*(sign>0?.52+.5*(1-close):.55),.55),r*.35,0xdde3db)
  }
  const box=mesh('lock-box',lockFace,()=>new T.MeshPhongMaterial({color:gold,shininess:15}))
  box.position.copy(point(x,y,.53));box.quaternion.copy(camera.quaternion)
  box.scale.set(px(2.38*unit,.53),px(1.8*unit,.53),px(.55*unit,.53))
  const key=texture('key',42,60,c=>{
    c.fillStyle=ink;c.beginPath();c.arc(21,19,16,0,pi*2);c.fill()
    c.fillRect(14,28,14,30)
  })
  face('keyhole',key,x,y,.61*unit,.88*unit,.44)
}
function training(t,p){
  const fold=span(t,.35,.74),card=span(t,.55,.89)
  const a=answers[0]
  const names=[words(symptom.names[0],'Giro lento'),...labels(symptom,pt?'pt':'en').slice(1,3)]
  const w=Math.min(W*.422,H*.54),h=w*1.08
  const x=.757*W,y=.505*H
  const pts=names.map((_,i)=>{
    const sx=W*(.225+i*.267),sy=H*.824
    const ex=x-w*.397,ey=y+h*(-.119+.18*i)
    return point(mix(sx,ex,fold),mix(sy,ey,fold)-Math.sin(fold*pi)*i*H*.082,.52+.035*(1-fold)*i)
  })
  pathLine('train',pts,span(t,0,.32),small?2.1:3)
  pts.forEach((v,i)=>{
    const size=span(t,.13*i,.13*i+.09)
    if(size>0)dot('report'+i,v,(small?5:9)*size)
  })
  if(!card)return
  const img=texture('training'+pt,320,346,(c,w,h)=>{
    c.fillStyle=paper;c.fillRect(0,0,w,h)
    c.fillStyle='#245750';c.fillRect(0,0,w,86)
    text(c,words('TEAM TRAINING CARD','CARTÃO PARA TREINAR A EQUIPE'),18,35,'bold 19px Arial',paper,275)
    text(c,a.machine.model+'    /    '+a.machine.serial,18,67,'bold 19px monospace',paper)
    names.forEach((s,i)=>text(c,s,55,140+i*62,'bold 22px Arial',ink,231))
    c.fillStyle='#99ada2';c.fillRect(18,289,284,2)
    text(c,words('Review simulated','Revisão simulada'),20,324,'bold 19px Arial','#245750')
  })
  face('training',img,x+w*.27*(1-card),y,w,h,.66,-1.35*(1-card),.04*(1-card),card)
}
