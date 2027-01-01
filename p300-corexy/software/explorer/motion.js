// G0 Studio · G0-300 motion in printer coordinates. CAD (X,Y,Z) maps to Three (X,Z,-Y).
import * as THREE from 'three';
import {carrier,bedLength,bedPath,bowden,umbilical} from 'g0-flex';

const home = [150, 150, 60];
const point = ([x,y,z]) => new THREE.Vector3(x,z,-y).multiplyScalar(.001);
const clamp = THREE.MathUtils.clamp;

// The pulley arcs stay rigid. Only the two spans between the beam and the fixed ends stretch.
// Work in world coordinates, since Studio quantizes and translates each GLB mesh separately.
function flexible(mesh) {
  const geometry = mesh.geometry = mesh.geometry.clone();
  const pos = geometry.getAttribute('position'), points = [], weights = [];
  const world = mesh.matrixWorld.clone(), inverse = world.clone().invert();
  for (let i=0; i<pos.count; ++i) {
    const p = new THREE.Vector3().fromBufferAttribute(pos, i).applyMatrix4(world);
    const x = p.x*1000, y = -p.z*1000;
    const moving = y > -55 && y < 5;
    weights.push([moving && Math.abs(x) < 40 ? 1 : 0, moving ? 1 : 0]);
    points.push(p);
  }
  const attr = new THREE.Float32BufferAttribute(new Float32Array(pos.count*3), 3);
  geometry.setAttribute('position', attr);
  const v = new THREE.Vector3();
  return delta => {
    points.forEach((p,i) => {
      v.copy(p);
      v.x += delta.x * weights[i][0];
      v.z += delta.z * weights[i][1];
      v.applyMatrix4(inverse);
      attr.setXYZ(i,v.x,v.y,v.z);
    });
    attr.needsUpdate = true;
    geometry.computeBoundingBox();
    geometry.computeBoundingSphere();
    mesh.userData.box.copy(geometry.boundingBox).applyMatrix4(world);
    if (mesh.userData.lines) {
      mesh.userData.lines.geometry.dispose();
      mesh.userData.lines.geometry = new THREE.EdgesGeometry(geometry,30);
    }
  };
}

export function cadMesh(record, inverse) {
  const xyz = [];
  for(let i=0;i<record.xyz.length;i+=3) {
    const p=point(record.xyz.slice(i,i+3));
    if(inverse) p.applyMatrix4(inverse);
    xyz.push(p.x,p.y,p.z);
  }
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(xyz,3));
  g.setIndex(record.faces);
  g.computeVertexNormals();
  g.computeBoundingBox();
  g.computeBoundingSphere();
  return g;
}

// Keep bends circular even next to long straight runs. Reuse the vertex buffer and
// transport the cross-section normal along the centreline without frame flips.
function sweep(mesh, pts, radius, sides=12) {
  const rows=pts.length, stride=sides+1;
  let g=mesh.geometry;
  if(g.attributes.position?.count!==rows*stride) {
    g.dispose();
    g=mesh.geometry=new THREE.BufferGeometry();
    const index=[];
    for(let i=1;i<rows;i++) for(let j=0;j<sides;j++) {
      const a=(i-1)*stride+j, b=a+1;
      index.push(a,b,a+stride,b,b+stride,a+stride);
    }
    g.setIndex(index);
    for(const k of ['position','normal','uv']) {
      const n=k==='uv'?2:3;
      g.setAttribute(k,new THREE.BufferAttribute(new Float32Array(rows*stride*n),n));
    }
  }
  const {position,normal,uv}=g.attributes;
  const u=new THREE.Vector3(1,0,0), v=u.clone(), t=u.clone(), n=u.clone(), prev=u.clone(), next=u.clone();
  let len=0;
  for(let i=0;i<rows;i++) {
    const p=pts[i];
    if(i) len+=p.distanceTo(pts[i-1]);
    prev.subVectors(p,pts[Math.max(0,i-1)]).normalize();
    next.subVectors(pts[Math.min(i+1,rows-1)],p).normalize();
    t.addVectors(prev,next).normalize();
    if(Math.abs(u.dot(t))>.999) u.set(0,1,0);
    v.crossVectors(t,u).normalize();
    u.crossVectors(v,t).normalize();
    for(let j=0;j<=sides;j++) {
      const a=2*Math.PI*j/sides,k=i*stride+j;
      n.copy(u).multiplyScalar(Math.cos(a)).addScaledVector(v,Math.sin(a));
      normal.setXYZ(k,n.x,n.y,n.z);
      position.setXYZ(k,p.x+n.x*radius,p.y+n.y*radius,p.z+n.z*radius);
      uv.setXY(k,j/sides,len/.012);
    }
  }
  position.needsUpdate=normal.needsUpdate=uv.needsUpdate=true;
  g.computeBoundingSphere();
}

function harness(view, motion) {
  const {scene,meshes}=view;
  const group=new THREE.Group(), head=new THREE.Group(), bed=new THREE.Group();
  group.add(head,bed); scene.add(group);
  const material=(color,metalness=.1)=>new THREE.MeshStandardMaterial({color,metalness,roughness:.53});
  const graphite=material(0x252a30,.34), silver=material(0x849098,.68), cyan=material(0x2bb6ac);
  const housing=material(0x272c33,.32), rubber=material(0x111418,.04);
  // Alternating diagonal strands. The same weave drives albedo and grazing reflections.
  const wTex=256,hTex=128, weave=new Uint8Array(wTex*hTex*4);
  for(let x=0;x<wTex;x++) for(let y=0;y<hTex;y++) {
    const a=(x+y)/32, b=(x-y)/32;
    const strand=(Math.floor(a)+Math.floor(b))%2===0 ? a:b;
    const arc=Math.sin(Math.PI*(strand-Math.floor(strand)));
    const c=Math.round(28+191*arc**.68+33*Math.sin(strand*Math.PI*8));
    weave.set([c,c,c,255],(y*wTex+x)*4);
  }
  const braid=new THREE.DataTexture(weave,wTex,hTex);
  braid.wrapS=braid.wrapT=THREE.RepeatWrapping;
  braid.anisotropy=8;
  braid.magFilter=THREE.LinearFilter;
  braid.generateMipmaps=true;
  braid.minFilter=THREE.LinearMipmapLinearFilter;
  braid.needsUpdate=true;
  const sleeve=new THREE.MeshStandardMaterial({
    color:0x34383b, metalness:.13, roughness:.59, map:braid, bumpMap:braid, bumpScale:.00021
  });
  const leads=[], finishes=[], panels=new THREE.Group();
  group.add(panels);
  for(const w of motion.wires) {
    const isHead=w.name.endsWith('_free_umbilical'), isBed=w.name.endsWith('_service_loop');
    const diagnostic=material(new THREE.Color(...w.rgb).convertSRGBToLinear());
    const finish=!w.name.endsWith('_mains_sleeve') && (w.diameter>=3 || w.name.startsWith('W05_')) ? sleeve : rubber;
    const cable=new THREE.Mesh(new THREE.BufferGeometry(),finish);
    finishes.push({cable,finish,diagnostic});
    cable.name=w.name;
    const owner=/_(tie|extruder|heater|thermistor|blower|heatsink|probe)$/.test(w.name) ? head :
      /_(bed_bridge|bed_red|bed_black|bed_ntc|thermal_disc)$/.test(w.name) ? bed : group;
    owner.add(cable);
    if(isHead || isBed) leads.push({mesh:cable,head:isHead,radius:w.diameter/2000});
    else sweep(cable,w.points.map(point),w.diameter/2000);
  }
  for(const mount of motion.mounts) {
    if(mount.mechanical) continue;
    const name=mount.name;
    const panel=name.startsWith('cover_'), boot=name.startsWith('boot_');
    const mat=name==='cover_inlay'?cyan:panel?housing:boot?rubber:graphite;
    const mesh=new THREE.Mesh(cadMesh(mount),mat);
    mesh.name=name;
    mesh.castShadow=mesh.receiveShadow=true;
    const parent=panel?panels:name==='boot_head'?head:name==='carrier_bed_bridge'?bed:group;
    parent.add(mesh);
  }
  const links=[];
  const bar=new THREE.BoxGeometry(.014,.002,.0088), wall=new THREE.BoxGeometry(.002,.010,.0088);
  const pin=new THREE.CylinderGeometry(.0023,.0023,.0007,12);
  for(let i=0;i<motion.links;i++) {
    const link=new THREE.Group(), mat=i===0 || i===motion.links-1 ? cyan:graphite;
    for(const s of [-1,1]) {
      const cap=new THREE.Mesh(bar,mat), side=new THREE.Mesh(wall,mat), rivet=new THREE.Mesh(pin,silver);
      cap.position.y=s*.006; side.position.x=s*.006;
      rivet.position.y=s*.0071;
      link.add(cap,side,rivet);
    }
    group.add(link); links.push(link);
  }
  // Thin pivot straps span the pin centres, within the carrier's swept envelope.
  // The STEP links use the larger rigid section as a clearance envelope.
  const strap=new THREE.BoxGeometry(.0048,.0003,1);
  const hinges=links.slice(1).map(()=>{
    const pair=new THREE.Group();
    for(const s of [-1,1]) {
      const plate=new THREE.Mesh(strap,graphite);
      plate.position.y=s*.00715;
      pair.add(plate);
    }
    group.add(pair);
    return pair;
  });
  const tube=meshes.find(m=>m.userData.part.name.startsWith('ptfe_tube'));
  const inverse=tube.matrixWorld.clone().invert();
  let last=[];
  return {group, panels, trace(enabled) {
    for(const {cable,finish,diagnostic} of finishes) cable.material=enabled?diagnostic:finish;
  }, update(xy,z,pose) {
    const [x,y,h]=pose;
    head.position.copy(xy); bed.position.copy(z);
    const changed=x!==last[0]||y!==last[1];
    if(changed) {
      const points=bowden(x-150,y-177).map(point);
      sweep(tube,points,.002);
      tube.geometry.applyMatrix4(inverse);
      tube.userData.box.setFromPoints(points);
    }
    for(const lead of leads) {
      if(lead.head?!changed:h===last[2]) continue;
      const p=lead.head?umbilical(x-150,y-177):bedPath(h);
      sweep(lead.mesh,p.map(point),lead.radius,16);
    }
    if(h!==last[2]) links.forEach((link,i)=>{
      const [x,y,z,a]=carrier((i+.5)*bedLength/links.length,h);
      link.position.copy(point([x,y,z]));
      link.rotation.set(Math.PI/2,0,-a,'ZXY');
      if(i) {
        const p=links[i-1].position, q=link.position, joint=hinges[i-1];
        joint.position.lerpVectors(p,q,.5);
        joint.rotation.set(Math.PI/2,0,Math.atan2(q.x-p.x,p.y-q.y),'ZXY');
        joint.scale.z=p.distanceTo(q);
      }
    });
    last=pose;
  }};
}

// Signed travel at the pitch circle. The joint idlers translate with the beam,
// so their angular motion depends only on carriage travel relative to that beam.
function drive(mesh, axis) {
  const name=mesh.userData.part.name;
  if(!/^(drive_pulley_|motor_[ab]_shaft|front_idler_(left|right)_(upper|lower)|xy_idler_|pulley_20t_|leadscrew_|lock_collar_|z_motor_shaft)/.test(name)) return;
  const {box,home:origin}=mesh.userData, center=box.getCenter(new THREE.Vector3());
  const base=origin.clone(), q=mesh.quaternion.clone(), turn=new THREE.Quaternion();
  const up=new THREE.Vector3(0,1,0), tau=2*Math.PI;
  const joint=name.startsWith('xy_idler_'), upper=/_upper$|_a(_shaft)?$/.test(name);
  const back=upper===name.includes('_left_'), z=/^(pulley_20t_|leadscrew_|lock_collar_|z_motor_shaft)/.test(name);
  if(/^(drive_pulley_|lock_collar_|pulley_20t_|xy_idler_|front_idler_(left|right)_)/.test(name)) {
    const mark=new THREE.BoxGeometry(.003,.0002,.0013);
    mark.translate(center.x+.0049,box.max.y+.00012,center.z).applyMatrix4(mesh.matrixWorld.clone().invert());
    mesh.add(new THREE.Mesh(mark,new THREE.MeshBasicMaterial({color:z?0x54ceff:0xffac51})));
  }
  return ([x,y,h],offsets) => {
    const dx=x-home[0],dy=y-home[1];
    const angle=z ? (h-home[2])*tau/2 : joint ? dx/(back?6.488:-6.366) : ((upper?dy:-dy)-dx)*tau/40;
    turn.setFromAxisAngle(up,angle);
    origin.copy(base).sub(center).applyQuaternion(turn).add(center);
    if(axis) origin.add(offsets[axis]);
    mesh.position.copy(origin);
    mesh.quaternion.copy(turn).multiply(q);
  };
}

// Trapezoidal profiles with the P300 printer.cfg speed and acceleration limits.
function profile(distance, speed, acceleration) {
  const v=Math.min(speed,Math.sqrt(distance*acceleration));
  const rise=v/acceleration, duration=distance?rise+distance/v:0;
  return {duration, at(t) {
    if(t>=duration) return 1;
    if(t<=rise) return acceleration*t*t/(2*distance);
    if(t>=duration-rise) return 1-acceleration*(duration-t)**2/(2*distance);
    return v*(t-rise/2)/distance;
  }};
}

export function installMotion(view, motion) {
  const {canvas, camera, controls, renderer, scene, meshes, ray, hit, select, invalidate} = view;
  const root = canvas.closest('.explorer'), side = root.querySelector('.side');
  const dock = new Set(motion.dock), bed = new Set(motion.bed), axes = new Map(), deform = [];
  const cables = harness(view, motion), drives=[];
  for (const m of meshes) {
    const {name,sub} = m.userData.part;
    const axis = bed.has(name) ? 'Z' :
      (sub === 'Toolhead' && !dock.has(name)) || name === 'x_carriage' ? 'XY' :
      sub === 'XY_Gantry' && /^(x_beam_|x_rail|y_carriage_|xy_|dowel_|m[35]_(joint|y_carriage))/.test(name) ? 'Y' : '';
    if (axis) axes.set(m,{axis, origin:m.userData.home.clone(), box:m.userData.box.clone()});
    // Keep the perforated supply lid in the same graphite finish as the vented bezel.
    if(name==='psu_lrs350_24') {
      m.material=m.material.clone();
      m.material.color.setHex(0x555d63);
      m.material.roughness=.58;
    }
    if(motion.replacements?.[name]) {
      m.geometry=cadMesh(motion.replacements[name],m.matrixWorld.clone().invert());
      m.userData.part={...m.userData.part,stl:null,note:'Revised geometry. Use the matching branch exports.'};
    }
    if(name==='toolhead_backplate') {
      m.geometry=cadMesh(motion.plate,m.matrixWorld.clone().invert());
      m.userData.part={...m.userData.part,stl:null,note:'Wired concept with three lead passages. The release STL has no passages.'};
    }
    const rotate=drive(m,axis);
    if(rotate) drives.push(rotate);
    if (/^belt_[ab]_/.test(name)) deform.push(flexible(m));
  }

  const panel = document.createElement('section');
  panel.className = 'motion';
  const specs=side.firstElementChild;
  specs.querySelector('h2').textContent='Original release';
  side.append(specs);
  panel.innerHTML = `
    <div class="row"><h3>Motion</h3><button class="link origin">Reset position</button></div>
    <p class="dim hint"></p>
    <div class="axes">${['X','Y','Z'].map(axis => `<label class="axis"><b class="m">${axis}</b>
      <input aria-label="${axis} position in millimetres" type="range" min="0" max="300" step="0.1">
      <output class="m"></output></label>`).join('')}</div>
    <button class="run" aria-pressed="false">Run travel</button>
    <div class="routing">
      <div class="row"><h3>Cable routing</h3>
        <label class="chk"><input type="checkbox" checked class="harness" aria-label="Show wiring"><i></i></label>
      </div>
      <button class="route sleeve" title="Look at the toolhead loom"><i></i>Toolhead sleeve<span class="m">570 mm</span></button>
      <button class="route chain" title="Look at the rolling bed carrier"><i></i>Bed carrier<span class="m">R35 mm</span></button>
      <div class="bay-line">
        <button class="route bay" title="Look at the electronics bay"><i></i>Electronics bay</button>
        <button class="lid" aria-pressed="false">Lift covers</button>
      </div>
      <button class="focus" aria-pressed="false">Trace wiring</button>
    </div>`;
  side.prepend(panel);
  canvas.setAttribute('aria-label','Drag the toolhead in XY, the beam in Y or the bed in Z. Drag the frame to orbit. Scroll to zoom.');
  const sliders = [...panel.querySelectorAll('input[type=range]')], show = panel.querySelector('.harness');
  const run=panel.querySelector('.run'), focus=panel.querySelector('.focus');
  const lid=panel.querySelector('.lid');
  let pose = home.slice(), drag = null, frame=0, tracing=false, open=false;
  function updateLid() {
    const lifted=tracing || open;
    cables.panels.visible=!lifted;
    lid.textContent=tracing?'Covers off':open?'Refit covers':'Lift covers';
    lid.disabled=tracing || !cables.group.visible;
    lid.setAttribute('aria-pressed',String(lifted));
    renderer.shadowMap.needsUpdate=true;
    invalidate();
  }
  lid.onclick=()=>{ open=!open; updateLid(); };
  const hint = panel.querySelector('.hint');
  function stop() {
    cancelAnimationFrame(frame);
    frame=0;
    run.textContent='Run travel';
    run.setAttribute('aria-pressed','false');
  }
  function trace(enabled) {
    tracing=enabled;
    focus.setAttribute('aria-pressed',String(enabled));
    focus.textContent=enabled?'Show finished assembly':'Trace wiring';
    cables.trace(enabled);
    panel.classList.toggle('tracing',enabled);
    updateLid();
    view.trace(enabled);
  }
  const sync = () => {
    const apart = view.exploded() > 0;
    const complete = !apart && !view.isolated() && [...view.subs.values()].every(g => g.visible);
    cables.group.visible = show.checked && complete;
    if(!cables.group.visible && tracing) trace(false);
    updateLid();
    if(apart) stop();
    for (const el of [...sliders, run, panel.querySelector('.origin')]) el.disabled = apart;
    show.disabled=!complete;
    for (const el of [focus,...panel.querySelectorAll('button.route')]) el.disabled=!cables.group.visible;
    hint.textContent = apart ? 'Set Explode to 0% to move parts.' : !complete ? 'Show all subsystems to see wiring.' :
      'Drag the head in XY, the beam in Y or the bed in Z. Drag the frame to orbit.';
    invalidate();
  };
  function move(values) {
    pose = values.map(x => clamp(x,0,300));
    const xy = point([pose[0]-home[0], pose[1]-home[1], 0]);
    const offsets = { XY:xy, Y:point([0,pose[1]-home[1],0]), Z:point([0,0,home[2]-pose[2]]) };
    for (const [mesh, {axis,origin,box}] of axes) {
      const v = offsets[axis];
      mesh.userData.home.copy(origin).add(v);
      mesh.position.copy(mesh.userData.home);
      mesh.userData.box.copy(box).translate(v);
    }
    for (const rotate of drives) rotate(pose,offsets);
    for (const update of deform) update(xy);
    cables.update(xy,offsets.Z,pose);
    sliders.forEach((el,i) => {
      el.value = pose[i];
      el.style.setProperty('--pct',pose[i]/3+'%');
      el.nextElementSibling.value = Number(pose[i].toFixed(1)) + ' mm';
    });
    scene.updateMatrixWorld(true);
    renderer.shadowMap.needsUpdate = true;
    invalidate();
  }
  run.onclick=()=>{
    if(frame) return stop();
    const path=[[0,0,0],[300,0,60],[300,300,140],[0,300,220],[150,150,300],home];
    let start=performance.now(), from=pose;
    run.textContent='Stop travel';
    run.setAttribute('aria-pressed','true');
    function segment() {
      const target=path.shift(), delta=target.map((x,i)=>x-from[i]);
      const xy=profile(Math.hypot(delta[0],delta[1]),300,4300);
      const z=profile(Math.abs(delta[2]),10,100);
      // Slow the XY motion to keep it coordinated with the much slower lift.
      const duration=Math.max(xy.duration,z.duration);
      const tick=now=>{
        const t=duration?Math.max(0,(now-start)/1000/duration):1;
        if(t>=1) {
          move(target);
          if(!path.length) return stop();
          from=target; start=now;
          segment();
        } else {
          move(delta.map((d,i)=>{ const p=i===2?z:xy; return from[i]+d*p.at(t*p.duration); }));
          frame=requestAnimationFrame(tick);
        }
      };
      frame=requestAnimationFrame(tick);
    }
    segment();
  };
  sliders.forEach((el,i) => el.oninput = () => {
    stop();
    const next = pose.slice();
    next[i] = +el.value;
    move(next);
  });
  panel.querySelector('.origin').onclick = () => { stop(); move(home); };
  show.onchange = sync;
  focus.onclick=()=>trace(!tracing);
  panel.querySelector('.bay').onclick=()=>view.frame([-230,-16,20],[211,180,102],[.30,-1,.48]);
  panel.querySelector('.chain').onclick=()=>view.frame([38,174,16],[144,218,396],[.15,1,.1]);
  panel.querySelector('.sleeve').onclick=()=>{
    const bounds=new THREE.Box3().setFromPoints(umbilical(pose[0]-150,pose[1]-177).map(p=>new THREE.Vector3(...p)));
    const dir=bounds.max.y-bounds.min.y>bounds.max.x-bounds.min.x?[1,.35,.4]:[.24,1,.42];
    view.frame(bounds.min.addScalar(-34).toArray(),bounds.max.addScalar(24).toArray(),dir);
  };
  root.querySelector('.t-reset').addEventListener('click', () => {
    stop(); open=false; trace(false); show.checked=true; move(home); sync();
  });
  sync();
  move(home);

  // Capture the pointer before OrbitControls only when the first visible hit can move.
  const listen = (name,fn) => canvas.addEventListener(name,fn,true);
  const cursors = {XY:'move', Y:'move', Z:'ns-resize'};
  const movable = new Map([...axes].map(([m,a]) => [m.userData.part.name,a.axis]));
  // Reuse Studio's hover raycast. OrbitControls keeps the background and stationary hardware.
  view.cursor(p => {
    if (!drag) canvas.style.cursor = view.exploded() ? '' : cursors[movable.get(p?.name)] || '';
  });
  listen('pointerdown', e => {
    if (drag) { e.stopImmediatePropagation(); return; }
    if (e.button !== 0 || !e.isPrimary || view.exploded() || e.shiftKey) return;
    const mesh = hit(e), entry = axes.get(mesh);
    if (!entry) return;
    const grab = ray.intersectObject(mesh,false)[0]?.point;
    if (!grab) return;
    e.stopImmediatePropagation();
    stop(); view.pause();
    controls.enabled = false;
    canvas.setPointerCapture(e.pointerId);
    const scale = 2000 * camera.position.distanceTo(grab) * Math.tan(THREE.MathUtils.degToRad(camera.fov/2)) / canvas.clientHeight;
    drag = { id:e.pointerId, mesh, axis:entry.axis, x:e.clientX, y:e.clientY, grab, scale, pose:pose.slice() };
    canvas.style.cursor = 'grabbing';
  });
  listen('pointermove', e => {
    if (!drag || drag.id !== e.pointerId) return;
    e.stopImmediatePropagation();
    const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
    if (!drag.moved && Math.hypot(dx,dy)<4) return;
    drag.moved = true;
    const next = drag.pose.slice();
    if (drag.axis === 'Z') {
      next[2] += dy*drag.scale / Math.max(.5, Math.sin(controls.getPolarAngle()));
    } else {
      const rect=canvas.getBoundingClientRect();
      ray.setFromCamera({x:2*(e.clientX-rect.left)/rect.width-1, y:1-2*(e.clientY-rect.top)/rect.height},camera);
      const plane = new THREE.Plane(new THREE.Vector3(0,1,0),-drag.grab.y);
      const p = ray.ray.intersectPlane(plane,new THREE.Vector3());
      if (p && Math.abs(ray.ray.direction.y)>.08) {
        if (drag.axis==='XY') next[0] += 1000*(p.x-drag.grab.x);
        next[1] -= 1000*(p.z-drag.grab.z);
      } else {
        if (drag.axis==='XY') next[0] += dx*drag.scale;
        next[1] -= dy*drag.scale;
      }
    }
    move(next);
  });
  function end(e) {
    if (!drag || e.pointerId !== drag.id) return;
    e.stopImmediatePropagation();
    const last = drag;
    drag = null;
    if (canvas.hasPointerCapture(last.id)) canvas.releasePointerCapture(last.id);
    controls.enabled = true;
    canvas.style.cursor = '';
    if (!last.moved && e.type === 'pointerup') select(last.mesh);
  }
  for (const event of ['pointerup','pointercancel','lostpointercapture']) listen(event,end);
  return sync;
}
