/* Active Youth Lab's own GLB asset. Uses local WebGL; no remote libraries or tracking. */
(() => {
  'use strict';
  const stage = document.getElementById('ayl-3d-stage');
  const canvas = document.getElementById('ayl-3d-canvas');
  if (!stage || !canvas) return;
  const toggle = stage.querySelector('.ayl-3d-motion');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (reduced.matches) return;
  const modelUrl = 'assets/brand/Active_Youth_Lab_3D.glb';
  let gl, ready = false, inView = true, paused = false, failed = false;
  let raf = 0, last = 0, elapsed = 0, aimX = 0, aimY = 0, yaw = -.13, pitch = -.08;
  const geometry = [];
  let program, loc, center = [0,0,0], extent = [1,1,1];
  const vs = `
    attribute vec3 aPosition;
    attribute vec3 aNormal;
    uniform vec3 uCenter;
    uniform vec2 uScale;
    uniform float uYaw;
    uniform float uPitch;
    uniform float uLift;
    varying vec3 vNormal;
    vec3 rotate(vec3 v) {
      float a=cos(uYaw), b=sin(uYaw), c=cos(uPitch), d=sin(uPitch);
      vec3 q=vec3(v.x, c*v.y-d*v.z, d*v.y+c*v.z);
      return vec3(a*q.x+b*q.z,q.y,-b*q.x+a*q.z);
    }
    void main() {
      vec3 p=rotate(aPosition-uCenter);
      vNormal=rotate(aNormal);
      gl_Position=vec4(p.x*uScale.x,(p.y+uLift)*uScale.y,-p.z*.14,1.0);
    }`;
  const fs = `
    precision mediump float;
    uniform vec3 uColor;
    uniform float uRoughness;
    uniform float uMetallic;
    varying vec3 vNormal;
    void main() {
      vec3 n=normalize(vNormal);
      vec3 key=normalize(vec3(-.48,.65,1.0));
      vec3 fill=normalize(vec3(.82,.20,.64));
      vec3 rim=normalize(vec3(.05,-.75,.4));
      float lk=max(dot(n,key),0.0), lf=max(dot(n,fill),0.0), lr=max(dot(n,rim),0.0);
      float gloss=mix(85.0,12.0,uRoughness);
      float spec=pow(max(dot(n,normalize(key+vec3(0,0,1))),0.0),gloss);
      vec3 color=uColor*(.38+.96*lk+.28*lf+.15*lr);
      color+=spec*mix(vec3(.055),uColor*.19,uMetallic);
      color=pow(clamp(color,0.0,1.0),vec3(1.0/2.2));
      gl_FragColor=vec4(color,1.0);
    }`;
  function compile(kind, code) {
    const shader=gl.createShader(kind);
    gl.shaderSource(shader,code); gl.compileShader(shader);
    if (!gl.getShaderParameter(shader,gl.COMPILE_STATUS)) throw Error('3D logo shader failed');
    return shader;
  }
  function parseGlb(bytes) {
    const view=new DataView(bytes);
    if(view.byteLength<20 || view.getUint32(0,true)!==0x46546c67 || view.getUint32(4,true)!==2 || view.getUint32(8,true)!==view.byteLength) throw Error('Invalid GLB');
    let json, bin, offset=12;
    while(offset+8<=view.byteLength) {
      const length=view.getUint32(offset,true), type=view.getUint32(offset+4,true);
      offset+=8;
      if(offset+length>view.byteLength) throw Error('Invalid GLB chunk');
      if(type===0x4e4f534a) json=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,offset,length)).trim());
      if(type===0x004e4942) bin=bytes.slice(offset,offset+length);
      offset+=length;
    }
    if(!json || !bin) throw Error('Missing GLB data');
    return {json,bin};
  }
  function loadMesh({json,bin}) {
    const mins=[Infinity,Infinity,Infinity], maxs=[-Infinity,-Infinity,-Infinity];
    const access=(i,role) => {
      const a=json.accessors[i], v=json.bufferViews[a.bufferView];
      const index=role==='indices', expected=index?'SCALAR':'VEC3';
      if(a.type!==expected || v.buffer!==0 || a.sparse || v.byteStride || (index?![5123,5125].includes(a.componentType):a.componentType!==5126))
        throw Error('Unsupported logo mesh format');
      const range=(v.byteOffset||0)+(a.byteOffset||0);
      const data=index?(a.componentType===5123?new Uint16Array(bin,range,a.count):new Uint32Array(bin,range,a.count)):new Float32Array(bin,range,a.count*3);
      if (index && a.componentType===5125 && !gl.getExtension('OES_element_index_uint')) throw Error('32-bit indices unavailable');
      const buffer=gl.createBuffer(), target=index?gl.ELEMENT_ARRAY_BUFFER:gl.ARRAY_BUFFER;
      gl.bindBuffer(target,buffer);gl.bufferData(target,data,gl.STATIC_DRAW);
      if(role==='position') for(let j=0;j<data.length;j++) { const k=j%3; mins[k]=Math.min(mins[k],data[j]); maxs[k]=Math.max(maxs[k],data[j]); }
      return {buffer,count:a.count,type:a.componentType};
    };
    // These are static, identity-transform nodes generated for this specific logo.
    for(const node of json.nodes) {
      if(node.mesh===undefined) continue;
      if(node.matrix || node.translation || node.rotation || node.scale) throw Error('Unexpected mesh transform');
      for(const prim of json.meshes[node.mesh].primitives) {
        if(prim.mode!==undefined && prim.mode!==4) throw Error('Invalid logo primitive');
        const p=access(prim.attributes.POSITION,'position'), n=access(prim.attributes.NORMAL,'normal'), i=access(prim.indices,'indices');
        const mat=json.materials[prim.material].pbrMetallicRoughness;
        geometry.push({p,n,i,color:mat.baseColorFactor.slice(0,3),roughness:mat.roughnessFactor,metallic:mat.metallicFactor});
      }
    }
    center=mins.map((v,i)=>(v+maxs[i])*.5);
    extent=mins.map((v,i)=>maxs[i]-v);
    if(geometry.length!==4 || !extent.every(v=>Number.isFinite(v)&&v>0)) throw Error('Incomplete AYL logo model');
  }
  function setup() {
    gl=canvas.getContext('webgl',{alpha:true,antialias:true,premultipliedAlpha:false,preserveDrawingBuffer:false});
    if(!gl) throw Error('WebGL unavailable');
    program=gl.createProgram();
    const vert=compile(gl.VERTEX_SHADER,vs), frag=compile(gl.FRAGMENT_SHADER,fs);
    gl.attachShader(program,vert);gl.attachShader(program,frag);gl.linkProgram(program);
    gl.deleteShader(vert);gl.deleteShader(frag);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error('3D logo program failed');
    gl.useProgram(program);
    loc={position:gl.getAttribLocation(program,'aPosition'),normal:gl.getAttribLocation(program,'aNormal')};
    for(const name of ['uCenter','uScale','uYaw','uPitch','uLift','uColor','uRoughness','uMetallic']) loc[name]=gl.getUniformLocation(program,name);
    gl.enable(gl.DEPTH_TEST);gl.clearColor(0,0,0,0);
    gl.enableVertexAttribArray(loc.position);gl.enableVertexAttribArray(loc.normal);
  }
  function resize() {
    const rect=stage.getBoundingClientRect(), dpr=Math.min(window.devicePixelRatio||1,2);
    const w=Math.max(1,Math.round(rect.width*dpr)),h=Math.max(1,Math.round(rect.height*dpr));
    if(canvas.width!==w || canvas.height!==h) {canvas.width=w;canvas.height=h;}
    gl.viewport(0,0,w,h);
  }
  function draw() {
    if(!ready || failed) return;
    resize();
    const a=canvas.width/canvas.height, scale=Math.min(1.69/extent[0],1.54/(extent[1]*a));
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform3fv(loc.uCenter,center);gl.uniform2f(loc.uScale,scale,scale*a);
    gl.uniform1f(loc.uYaw,yaw);gl.uniform1f(loc.uPitch,pitch);gl.uniform1f(loc.uLift,paused?0:.055*Math.sin(elapsed*.62));
    for(const g of geometry) {
      gl.bindBuffer(gl.ARRAY_BUFFER,g.p.buffer); gl.vertexAttribPointer(loc.position,3,gl.FLOAT,false,0,0);
      gl.bindBuffer(gl.ARRAY_BUFFER,g.n.buffer); gl.vertexAttribPointer(loc.normal,3,gl.FLOAT,false,0,0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,g.i.buffer);
      gl.uniform3fv(loc.uColor,g.color);gl.uniform1f(loc.uRoughness,g.roughness);gl.uniform1f(loc.uMetallic,g.metallic);
      gl.drawElements(gl.TRIANGLES,g.i.count,g.i.type,0);
    }
  }
  function canAnimate() {return ready && !failed && !paused && !reduced.matches && inView && !document.hidden;}
  function stop() {if(raf) cancelAnimationFrame(raf);raf=0;last=0;}
  function tick(now) {
    raf=0;
    if(!canAnimate()) {last=0;return;}
    const dt=last?Math.min((now-last)/1000,.065):0; last=now;elapsed+=dt;
    const ease=1-Math.exp(-dt*5);
    yaw+=( -.13+.22*Math.sin(elapsed*.59)+aimX-yaw)*ease;
    pitch+=( -.09+.045*Math.sin(elapsed*.48)+aimY-pitch)*ease;
    draw();
    raf=requestAnimationFrame(tick);
  }
  function schedule() {if(canAnimate()&&!raf) raf=requestAnimationFrame(tick);else if(!canAnimate()) stop();}
  function syncMotion() {
    stage.classList.toggle('is-paused',paused);
    toggle.setAttribute('aria-pressed',String(paused));
    toggle.setAttribute('aria-label',paused?'Resume 3D logo animation':'Pause 3D logo animation');
    toggle.children[0].textContent=paused?'▶':'Ⅱ';
    toggle.children[1].textContent=paused?'Resume motion':'Pause motion';
    draw();schedule();
  }
  function fallback() {
    failed=true;ready=false;stop();stage.classList.remove('has-model');
    stage.classList.add('has-poster-motion');toggle.hidden=reduced.matches;syncMotion();
  }
  canvas.addEventListener('webglcontextlost',event=>{event.preventDefault();fallback();});
  stage.addEventListener('pointermove',event=>{
    if(event.pointerType!=='mouse' || paused || reduced.matches)return;
    const rect=stage.getBoundingClientRect();
    aimX=((event.clientX-rect.left)/rect.width-.5)*.37;
    aimY=-((event.clientY-rect.top)/rect.height-.5)*.26;
    if(failed) {stage.style.setProperty('--ayl-tilt-x', (aimX*36).toFixed(2)+'deg'); stage.style.setProperty('--ayl-tilt-y', (aimY*36).toFixed(2)+'deg');}
  },{passive:true});
  stage.addEventListener('pointerleave',()=>{aimX=0;aimY=0;stage.style.setProperty('--ayl-tilt-x','0deg');stage.style.setProperty('--ayl-tilt-y','0deg');});
  toggle.addEventListener('click',()=>{paused=!paused;aimX=aimY=0;syncMotion();});
  reduced.addEventListener('change',()=>{if(reduced.matches){paused=true;syncMotion();}else {toggle.hidden=false;syncMotion();}});
  document.addEventListener('visibilitychange',schedule);
  if('IntersectionObserver' in window) new IntersectionObserver(entries=>{
    inView=entries[0].isIntersecting; schedule();
  },{threshold:.01}).observe(stage);
  if('ResizeObserver' in window) new ResizeObserver(()=>{if(ready) draw();}).observe(stage);
  else window.addEventListener('resize',()=>{if(ready)draw();});
  (async () => {
    try {
      // The poster stays visible until a complete first frame is drawn.
      setup();
      const response=await fetch(modelUrl);
      if(!response.ok) throw Error('3D logo asset unavailable');
      loadMesh(parseGlb(await response.arrayBuffer()));
      if(failed)return;
      ready=true;draw();stage.classList.add('has-model');toggle.hidden=false;syncMotion();
    } catch {fallback();}
  })();
})();
