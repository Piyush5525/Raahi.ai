// @ts-nocheck  Geometry only. Nose points to +x, 1 unit = 1 m.
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

const mk=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
const LX=5.4,HY=2.6; // side texture covers x -2.7..2.7, y 0..2.6
function sideTex(flip,logo){
  const W=4096,H=Math.round(W*HY/LX),S=W/LX,c=mk(W,H),g=c.getContext('2d'),r=mk(W,H),q=r.getContext('2d');
  const X=x=>flip?(2.7-x)*S:(x+2.7)*S,Y=y=>H-y*S;
  g.fillStyle='#fdfdff';g.fillRect(0,0,W,H);q.fillStyle='rgb(0,70,0)';q.fillRect(0,0,W,H);
  const path=(pts)=>{g.beginPath();pts.forEach((p,i)=>i?g.lineTo(X(p[0]),Y(p[1])):g.moveTo(X(p[0]),Y(p[1])));g.closePath()};
  // sweeping indigo band
  g.beginPath();g.moveTo(X(-2.8),Y(1.02));g.bezierCurveTo(X(-1),Y(1.02),X(.2),Y(.98),X(2.8),Y(.86));g.lineTo(X(2.8),Y(.62));g.bezierCurveTo(X(.6),Y(.66),X(-.8),Y(.52),X(-2.8),Y(.52));g.closePath();g.fillStyle='#4f55e0';g.fill();
  g.beginPath();g.moveTo(X(-2.8),Y(1.13));g.bezierCurveTo(X(-1),Y(1.13),X(.2),Y(1.07),X(2.8),Y(.93));g.lineTo(X(2.8),Y(.89));g.bezierCurveTo(X(.2),Y(1.02),X(-1),Y(1.07),X(-2.8),Y(1.07));g.closePath();g.fillStyle='#ee4748';g.fill();
  g.fillStyle='#2a2d45';g.fillRect(0,Y(.46),W,H);
  const glass=(fn)=>{for(const k of [g,q]){k.save();k.beginPath();fn(k);k.closePath();k.lineJoin='round';k.lineWidth=.07*S;const col=k===g?'#1a1d3a':'rgb(0,14,0)';k.strokeStyle=col;k.fillStyle=col;k.fill();k.stroke();k.restore()}};
  glass(k=>{k.moveTo(X(.98),Y(2.12));k.lineTo(X(1.28),Y(2.12));k.lineTo(X(1.86),Y(1.46));k.lineTo(X(1.86),Y(1.36));k.lineTo(X(.98),Y(1.36))});
  glass(k=>{k.moveTo(X(-.28),Y(2.12));k.lineTo(X(.72),Y(2.12));k.lineTo(X(.72),Y(1.52));k.lineTo(X(-.28),Y(1.52))});
  g.strokeStyle='#b9bdd8';g.lineWidth=.014*S;const ln=(...p)=>{g.beginPath();p.forEach((a,i)=>i?g.lineTo(X(a[0]),Y(a[1])):g.moveTo(X(a[0]),Y(a[1])));g.stroke()};
  ln([.87,2.26],[.87,.5],[1.55,.5]);ln([-.44,2.26],[-.44,.5],[.8,.5],[.8,2.26],[-.44,2.26]);ln([1.95,1.36],[1.95,.95]);
  g.fillStyle='#30345a';for(const x of [1.0,.55]){g.beginPath();g.roundRect(X(x)-(flip?.2*S:0),Y(1.27),.2*S,.045*S,20);g.fill()}
  // wordmark on the rear quarter
  g.fillStyle='#4348d2';g.textAlign='center';g.textBaseline='middle';g.font=`700 ${.25*S}px Jost`;g.fillText('AMBULANCE',X(-1.5),Y(1.42));
  g.font=`700 ${.27*S}px Jost`;const w=g.measureText('RAAHI').width,lh=.42*S,lw=lh*375/525,x0=X(-1.5)-(w+lw+.09*S)/2;g.drawImage(logo,x0,Y(1.9)-lh/2,lw,lh);g.textAlign='left';g.fillStyle='#0674b8';g.fillText('RAAHI',x0+lw+.09*S,Y(1.89));
  for(const wx of [-1.62,1.62]){g.fillStyle='#14162b';g.beginPath();g.arc(X(wx),Y(.4),.475*S,0,7);g.fill()}
  return [c,r];
}
function frontTex(back){
  const S=900,W=2.2*S,H=2.6*S,c=mk(W,H),g=c.getContext('2d'),r=mk(W,H),q=r.getContext('2d'),X=z=>(z+1.1)*S,Y=y=>H-y*S;
  g.fillStyle='#fdfdff';g.fillRect(0,0,W,H);q.fillStyle='rgb(0,70,0)';q.fillRect(0,0,W,H);
  const gl=(x0,y0,x1,y1,rad)=>{for(const k of [g,q]){k.fillStyle=k===g?'#1a1d3a':'rgb(0,14,0)';k.beginPath();k.roundRect(X(x0),Y(y1),(x1-x0)*S,(y1-y0)*S,rad*S);k.fill()}};
  if(!back){gl(-.86,1.42,.86,2.26,.1);
    g.save();g.translate(X(0),Y(1.2));g.scale(-1,1);g.fillStyle='#4348d2';g.font=`700 ${.17*S}px Jost`;g.textAlign='center';g.textBaseline='middle';g.fillText('AMBULANCE',0,0);g.restore();
    g.fillStyle='#22253f';g.beginPath();g.roundRect(X(-.5),Y(1.0),1.0*S,.2*S,.06*S);g.fill();g.fillStyle='#4a4f7d';for(let i=0;i<4;i++)g.fillRect(X(-.46),Y(.965-i*.045),.92*S,.012*S);
    g.fillStyle='#e9ebff';for(const s of [-1,1]){g.beginPath();g.roundRect(X(s*.72-.17),Y(1.0),.34*S,.2*S,.07*S);g.fill()}
    g.fillStyle='#4f55e0';g.fillRect(0,Y(.75),W,.09*S)}
  else{gl(-.8,1.5,-.05,2.15,.06);gl(.05,1.5,.8,2.15,.06);g.fillStyle='#4f55e0';g.fillRect(0,Y(1.02),W,.5*S);g.fillStyle='#ee4748';g.fillRect(0,Y(1.13),W,.06*S);g.strokeStyle='#b9bdd8';g.lineWidth=12;g.beginPath();g.moveTo(X(0),Y(2.3));g.lineTo(X(0),Y(.5));g.stroke();g.fillStyle='#4348d2';g.font=`700 ${.2*S}px Jost`;g.textAlign='center';g.fillText('AMBULANCE',X(0),Y(1.24));g.fillStyle='#d93636';for(const s of [-1,1])g.fillRect(X(s*.9-.06),Y(1.5),.12*S,.4*S)}
  g.fillStyle='#2a2d45';g.fillRect(0,Y(.5),W,H);return [c,r];
}
const tex=(c,srgb)=>{const t=new THREE.CanvasTexture(c);t.colorSpace=srgb?THREE.SRGBColorSpace:THREE.NoColorSpace;t.anisotropy=8;return t};
export function ambulance(logo){
  const G=new THREE.Group();
  // loft
  const key=[[-2.62,2.44],[.95,2.44],[1.2,2.36],[1.98,1.5],[2.12,1.4],[2.45,1.27],[2.62,1.16]];
  const top=x=>{for(let i=1;i<key.length;i++)if(x<=key[i][0]){const a=key[i-1],b=key[i],t=(x-a[0])/(b[0]-a[0]);return a[1]+(b[1]-a[1])*t}return 1.16};
  const topS=x=>{let s=0;for(let k=-3;k<=3;k++)s+=top(Math.min(2.62,Math.max(-2.62,x+k*.045)));return s/7};
  const xs=[];const R=.2;for(let i=0;i<=14;i++)xs.push(-2.62+R*(1-Math.cos(i/14*Math.PI/2)));for(let i=1;i<70;i++)xs.push(-2.42+4.84*i/70);for(let i=0;i<=14;i++)xs.push(2.42+R*Math.sin(i/14*Math.PI/2));
  const N=88,pos=[],yb=.34;
  for(const x of xs){const e=Math.max(0,Math.abs(x)-2.42)/R,sh=R*(1-Math.sqrt(Math.max(0,1-e*e)));const h=topS(x)-sh,w=(x>1.6?.97-.09*((x-1.6)/1.02)**2:.97)-sh,b=yb+sh*.6;const cy=(h+b)/2,hh=(h-b)/2;
    for(let j=0;j<N;j++){const a=j/N*Math.PI*2,ca=Math.cos(a),sa=Math.sin(a),n=2/ (x>1.3?7:9);let z=Math.sign(ca)*Math.abs(ca)**n*w,y=cy+Math.sign(sa)*Math.abs(sa)**(2/9)*hh;z*=1-Math.max(0,y-1.3)*.085;pos.push(x,y,z)}}
  const idx=[];for(let i=0;i<xs.length-1;i++)for(let j=0;j<N;j++){const a=i*N+j,b=i*N+(j+1)%N,c=a+N,d=b+N;idx.push(a,c,b,b,c,d)}
  for(const [i,s] of [[0,1],[xs.length-1,-1]]){const c=pos.length/3;const o=i*N;let y=0;for(let j=0;j<N;j++)y+=pos[(o+j)*3+1];pos.push(xs[i],y/N,0);for(let j=0;j<N;j++)s>0?idx.push(c,o+j,o+(j+1)%N):idx.push(c,o+(j+1)%N,o+j)}
  let g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setIndex(idx);g.computeVertexNormals();
  const nn=g.attributes.normal;g=g.toNonIndexed();const P=g.attributes.position,M=g.attributes.normal,uv=new Float32Array(P.count*2),bk=[[],[],[],[],[]];
  const A=new THREE.Vector3(),B=new THREE.Vector3(),C=new THREE.Vector3();
  for(let i=0;i<P.count;i+=3){A.fromBufferAttribute(P,i);B.fromBufferAttribute(P,i+1);C.fromBufferAttribute(P,i+2);const f=B.clone().sub(A).cross(C.clone().sub(A)).normalize();const mx=(A.x+B.x+C.x)/3;
    let k=4;if(Math.abs(f.z)>.55)k=f.z>0?0:1;else if(f.x>.3&&mx>1)k=2;else if(f.x<-.5)k=3;
    for(let q=i;q<i+3;q++){const x=P.getX(q),y=P.getY(q),z=P.getZ(q);if(k===0){uv[q*2]=(x+2.7)/LX;uv[q*2+1]=y/HY}else if(k===1){uv[q*2]=(2.7-x)/LX;uv[q*2+1]=y/HY}else if(k===2){uv[q*2]=(1.1-z)/2.2;uv[q*2+1]=y/2.6}else{uv[q*2]=(z+1.1)/2.2;uv[q*2+1]=y/2.6}}bk[k].push(i,i+1,i+2)}
  g.setAttribute('uv',new THREE.BufferAttribute(uv,2));const all=[];bk.forEach((b,k)=>{g.addGroup(all.length,b.length,k);all.push(...b)});g.setIndex(all);
  const pm=([c,r])=>new THREE.MeshPhysicalMaterial({map:tex(c,true),roughnessMap:tex(r,false),roughness:1,clearcoat:.8,clearcoatRoughness:.12,envMapIntensity:.9});
  const white=new THREE.MeshPhysicalMaterial({color:'#fdfdff',roughness:.28,clearcoat:.8,clearcoatRoughness:.12});
  const body=new THREE.Mesh(g,[pm(sideTex(false,logo)),pm(sideTex(true,logo)),pm(frontTex(false)),pm(frontTex(true)),white]);G.add(body);
  const dark=new THREE.MeshStandardMaterial({color:'#23263f',roughness:.55}),rub=new THREE.MeshStandardMaterial({color:'#191b2c',roughness:.85}),rim=new THREE.MeshStandardMaterial({color:'#d8dbea',roughness:.25,metalness:.8});
  const add=(geo,mat,x,y,z,rx=0,ry=0,rz=0)=>{const m=new THREE.Mesh(geo,mat);m.position.set(x,y,z);m.rotation.set(rx,ry,rz);G.add(m);return m};
  const box=(w,h,d,r=.04)=>new RoundedBoxGeometry(w,h,d,4,r);
  for(const x of [-1.62,1.62])for(const s of [-1,1]){const t=new THREE.LatheGeometry([[.2,-.12],[.34,-.12],[.375,-.09],[.385,-.03],[.385,.03],[.375,.09],[.34,.12],[.2,.12]].map(p=>new THREE.Vector2(...p)),48);add(t,rub,x,.385,s*.89,Math.PI/2);add(new THREE.CylinderGeometry(.235,.235,.2,40),rim,x,.385,s*.895,Math.PI/2);add(new THREE.CylinderGeometry(.07,.07,.23,24),dark,x,.385,s*.895,Math.PI/2);for(let k=0;k<6;k++){const a=k*Math.PI/3;add(new THREE.CylinderGeometry(.038,.038,.205,14),dark,x+Math.cos(a)*.15,.385+Math.sin(a)*.15,s*.895,Math.PI/2)}}
  add(box(.22,.26,1.86,.08),dark,2.55,.5,0);add(box(.16,.2,1.86,.06),dark,-2.62,.48,0);
  const hl=new THREE.MeshStandardMaterial({color:'#fff',emissive:'#fff6dd',emissiveIntensity:1.1,roughness:.1});for(const s of [-1,1]){add(box(.07,.13,.27,.03),hl,2.585,.9,s*.7);add(box(.12,.26,.17,.05),dark,1.62,1.55,s*1.09);add(box(.05,.05,.2,.02),dark,1.66,1.44,s*.98)}
  // light bar
  add(box(.42,.08,1.5,.04),dark,.8,2.49,0);const L=(c,z,w)=>add(box(.36,.17,w,.07),new THREE.MeshPhysicalMaterial({color:c,emissive:c,emissiveIntensity:.75,roughness:.12,clearcoat:1}),.8,2.6,z);L('#ee2f35',.46,.56);L('#2f5cff',-.46,.56);add(box(.3,.14,.3,.05),white,.8,2.59,0);
  add(box(1.0,.16,1.1,.07),white,-1.1,2.5,0);add(box(.6,.05,.7,.02),dark,-1.1,2.57,0);
  for(const s of [-1,1])for(const x of [-2.3,-.2])add(box(.22,.07,.05,.02),new THREE.MeshStandardMaterial({color:'#ee2f35',emissive:'#ee2f35',emissiveIntensity:.5}),x,2.27,s*.885);
  G.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true}});return G;
}
