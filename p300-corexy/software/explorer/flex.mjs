// Shared by the live viewer and the travel test. Millimetres, CAD Z up.
const {sin, cos, atan2, hypot, PI, max, min} = Math;
export const bedLength = 185 + 35*PI;
export function carrier(s,z) {
  const high = 382.2-z, h = (high+227-185)/2;
  const d = s-(high-h), a = max(0,min(PI,d/35));
  return [91-35*cos(a),200,h-35*sin(a)+max(0,d-PI*35)-min(0,d),-a];
}

export function bedPath(z) {
  const points = [];
  for (let i=0;i<=128;i++) points.push(carrier(i*bedLength/128,z).slice(0,3));
  return points;
}

export function umbilical(x,y) {
  const ax=x-20.05, ay=y+62, dx=-8-ax, dy=223-ay, d=hypot(dx,dy);
  const pts=[], r=48, s=max(0,(2*r-d)/2), rise=92;
  const at=(u,z)=>[ax+u*dx/d,ay+u*dy/d,z];
  // Horizontal exit through the tie, then a 32 mm quarter turn above the beam.
  for(let i=0;i<=20;i++) {
    const a=i*PI/40;
    pts.push([ax,y+30+32*sin(a),511-32*cos(a)]);
  }
  // Two equal tangent arcs on each leg widen the crown when the head is under the mast.
  const theta=2*atan2(s,rise), R=s ? (rise*rise+s*s)/(4*s) : 0;
  const extra=s ? 2*R*theta-rise : 0;
  const straight=max(0,d-2*r);
  const h=(570-16*PI-PI*r-straight-2*extra+511+545)/2;
  const flare = sign => {
    const a=[];
    if (s) {
      for(let i=0;i<=24;i++) {
        const t=theta*min(i,24-i)/12;
        const u=2*R*sin(t/2)**2, v=R*sin(t);
        a.push(at((sign===1?d:0)+sign*(i<=12?u:s-u),555+(i<=12?v:rise-v)));
      }
    }
    return a;
  };
  pts.push(...flare(-1));
  for(let i=0;i<=48;i++) {
    const t=PI*i/48;
    pts.push(at(-s+r*(1-cos(t))+(i>24?straight:0),h+r*sin(t)));
    if(i===24 && straight>1e-6) pts.push(at(-s+r+straight,h+r));
  }
  pts.push(...flare(1).reverse(),[-8,223,545]);
  return pts;
}

// Fixed-length reverse Bowden. Blend the short-span arch into the long-span
// cubic over 60 mm of travel. Solve the rise again after blending so neither
// length nor shape jumps at the transition.
export function bowden(x,y) {
  const dx=287.5-x, dy=186-y, span=hypot(dx,dy), r=span/2;
  const w=max(0,min(1,(span-290)/60)), mix=w*w*(3-2*w);
  const rise=(570-PI*r)/2, steps=160, curve=[];
  for(let i=0;i<=steps;i++) {
    const t=i/steps, s=670*t-rise, angle=max(0,min(PI,s/r));
    const f=t*t*(3-2*t);
    const u=(1-mix)*(1-cos(angle))/2+mix*f;
    const z=(1-mix)*(rise+r*sin(angle)+min(0,s)-max(0,s-PI*r))-mix*100*f;
    curve.push([u,z,3*t*(1-t)]);
  }
  let lo=0,hi=560;
  for(let k=0;k<21;k++) {
    const h=(lo+hi)/2;
    let length=0;
    for(let i=1;i<=steps;i++) {
      const a=curve[i-1], b=curve[i];
      length+=Math.sqrt(((b[0]-a[0])*span)**2+(b[1]-a[1]+h*(b[2]-a[2]))**2);
    }
    if(length<670) lo=h; else hi=h;
  }
  const pts=[[x,y,524]];
  for(const [u,z,k] of curve) pts.push([x+u*dx,y+u*dy,550+z+k*lo]);
  pts.push([287.5,186,429.05]);
  return pts;
}
