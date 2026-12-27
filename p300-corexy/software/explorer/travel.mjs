// node travel.mjs [report.json]   Same centreline functions and integer coordinates as the explorer.
import {writeFileSync} from 'node:fs';
import {umbilical, bowden, carrier, bedLength} from './flex.mjs';
const {min,max,sqrt,abs,hypot,PI} = Math;
const dist=(a,b)=>sqrt((a[0]-b[0])**2+(a[1]-b[1])**2+(a[2]-b[2])**2);
function length(path) {
  let l=0;
  for(let i=1;i<path.length;i++) l+=dist(path[i],path[i-1]);
  return l;
}
const report={xy:0,z:0,hits:[],minTubeGap:Infinity, maxTubeChordError:0, maxHeadChordError:0,maxBedError:0,
              maxTubeStep:0, minTubeRadius:Infinity, minCrownZ:Infinity, minLinkGap:Infinity};
// Use a 3 mm maximum chord interval along long straight sections. The spacing error is
// subtracted from the measured separation so a near miss never gets rounded into a pass.
function points(line) {
  const out=[line[0]];
  for(let i=1;i<line.length;i++) {
    const a=line[i-1],b=line[i],n=Math.ceil(dist(a,b)/3);
    for(let j=1;j<n;j++) out.push([a[0]+j*(b[0]-a[0])/n,a[1]+j*(b[1]-a[1])/n,a[2]+j*(b[2]-a[2])/n]);
    out.push(b);
  }
  return out;
}
for(let z=0;z<=300;z++) {
  const a=carrier(0,z), b=carrier(bedLength,z), h=(382.2-z+227-185)/2;
  const L=a[2]+b[2]-2*h+PI*35;
  report.maxBedError=max(report.maxBedError,abs(L-bedLength));
  if(h-35-8.5<18 || min(a[2],b[2])<h || dist(a,[56,200,382.2-z])>1e-6 || dist(b,[126,200,227])>1e-6)
    report.hits.push({z,issue:'carrier limits'});
  for(let i=1;i<24;i++) {
    const p=carrier((i-.5)*bedLength/24,z),q=carrier((i+.5)*bedLength/24,z);
    // Separating axis along the line joining adjacent link centres, 14 x 8.8 mm rectangles.
    const ang=Math.atan2(q[0]-p[0],p[2]-q[2]);
    const ext=r=>4.4*abs(Math.cos(r[3]+ang))+7*abs(Math.sin(r[3]+ang));
    report.minLinkGap=min(report.minLinkGap,dist(p,q)-ext(p)-ext(q));
  }
  report.z++;
}
// Compare points at a fixed distance along the tube across consecutive
// 1 mm head positions on both axes. A discontinuity can pass static tests.
function stations(p) {
  let left=0, next=10;
  const out=[];
  for(let i=2;i<p.length-1;i++) {
    const a=p[i-1],b=p[i],d=dist(a,b);
    while(next<left+d && next<670) {
      const t=(next-left)/d;
      out.push([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t]);
      next+=10;
    }
    left+=d;
  }
  return out;
}
const prevX=new Map();
let prevY;
for(let x=-150;x<=150;x++) for(let y=-177;y<=134;y++) {
  const head=umbilical(x,y), tube=bowden(x,y);
  for(let i=1;i<tube.length-1;i++) {
    const a=dist(tube[i-1],tube[i]), b=dist(tube[i],tube[i+1]), c=dist(tube[i-1],tube[i+1]);
    const s=(a+b+c)/2;
    const area=sqrt(max(0,s*(s-a)*(s-b)*(s-c)));
    if(area>1e-7) report.minTubeRadius=min(report.minTubeRadius,a*b*c/(4*area));
  }
  const fixed=stations(tube);
  for(const prev of [prevX.get(y),y>-177 && prevY]) if(prev) {
    for(let i=0;i<fixed.length;i++) report.maxTubeStep=max(report.maxTubeStep,dist(prev[i],fixed[i]));
  }
  prevX.set(y,fixed);
  prevY=fixed;
  const tubeError=abs(length(tube.slice(1,-1))-670);
  report.maxTubeChordError=max(report.maxTubeChordError,tubeError);
  const error=abs(length(head)-570);
  report.maxHeadChordError=max(report.maxHeadChordError,error);
  report.minCrownZ=min(report.minCrownZ,head[21][2]);
  if(!Number.isFinite(tubeError+error) || tubeError>.15 || error>.1 ||
     head.slice(21,-1).some(p=>p[2]<555-1e-6) ||
     dist(head.at(-1),[-8,223,545])>.001 || dist(head[0],[x-20.05,y+30,479])>.001 ||
     dist(head[20],[x-20.05,y+62,511])>.001)
    report.hits.push({x,y,issue:'arch limits'});
  // Only the spans above the toolhead can cross. Each path is monotone along its
  // own horizontal chord except for the two short S turns at the back.
  const a=points(head), b=points(tube);
  let d2=(min(60,report.minTubeGap+8.5))**2;
  for(const p of a) {
    if(p[0]<min(x,287.5)-sqrt(d2) || p[1]>186+sqrt(d2)) continue;
    for(const q of b) {
      const dx=q[0]-p[0];
      if(dx>0 && dx*dx>d2) break;
      if(dx*dx>=d2) continue;
      const dy=q[1]-p[1];
      if(dx*dx+dy*dy>=d2) continue;
      d2=min(d2,dx*dx+dy*dy+(q[2]-p[2])**2);
    }
  }
  const gap=sqrt(d2)-3.5-2-3;
  if(gap<report.minTubeGap) { report.minTubeGap=gap;report.closestXY=[x+150,y+177]; }
  report.xy++;
}
if(!(report.maxTubeStep<3)) report.hits.push({issue:"PTFE discontinuity"});
if(!Number.isFinite(report.minTubeRadius) || report.minTubeRadius<40) report.hits.push({issue:"PTFE bend"});
if(!(report.minTubeGap>0) || !(report.minLinkGap>0)) report.hits.push({issue:'clearance'});
if(process.argv[2]) writeFileSync(process.argv[2],JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report).slice(0,650));
if(report.hits.length) process.exitCode=1;
