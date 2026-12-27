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

// Vertical end tangents. Solve the cubic's rise for 670 mm of reverse Bowden tube.
export function bowden(x,y) {
  const dx=287.5-x, dy=186-y, dz=450-550, span=hypot(dx,dy);
  let lo=0, hi=560;
  for(let k=0;k<20;k++) {
    const h=(lo+hi)/2;
    let length=0;
    for(let j=0;j<96;j++) {
      const t=(j+.5)/96, a=6*t*(1-t);
      length+=Math.sqrt((span*a)**2+(dz*a+3*h*(1-2*t))**2);
    }
    if(length<670*96) lo=h; else hi=h;
  }
  const pts=[[x,y,524]];
  for(let i=0;i<=120;i++) {
    const t=i/120, f=t*t*(3-2*t);
    pts.push([x+dx*f,y+dy*f,550+dz*f+3*(lo+hi)/2*t*(1-t)]);
  }
  pts.push([287.5,186,429.05]);
  return pts;
}
