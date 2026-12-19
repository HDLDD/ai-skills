// Three.js, Y up, metres. Visually compare the "body" groups before ornament.
// Pass in the host's THREE module to avoid importing another renderer.
export function massingStudies(T) {
  const stone = new T.MeshStandardMaterial({color:0xdad6c7, roughness:.56, side:T.DoubleSide})
  const glass = new T.MeshStandardMaterial({color:0x284957, metalness:.24, roughness:.27, side:T.DoubleSide})
  const edge = new T.MeshStandardMaterial({color:0xc69250, metalness:.38, roughness:.33, side:T.DoubleSide})
  const roof = new T.MeshStandardMaterial({color:0x507462, roughness:.95,side:T.DoubleSide})
  const result=[]
  let body,trim
  function building(name){
    const model=new T.Group()
    body=new T.Group();trim=new T.Group()
    model.name=body.name=name;trim.name='细部'
    model.add(body,trim);result.push({model,body,trim})
  }
  function mesh(g,m,group=body){
    const o=new T.Mesh(g,m)
    o.castShadow=o.receiveShadow=true;group.add(o);return o
  }
  function box(x,y,z,w,h,d,m=stone,group=body){
    const o=mesh(new T.BoxGeometry(w,h,d),m,group)
    o.position.set(x,y,z);return o
  }
  // Each section gives height, centre X/Z, total width/depth, and corner radius.
  function loft(sections,material=stone,group=body){
    const v=[],idx=[],N=24
    for(const [y,x,z,w,d,r] of sections){
      for(let i=0;i<N;i++){
        const side=Math.floor(i/6),a=(side+(i%6)/5)*Math.PI/2
        v.push(x+(side===0||side===3?1:-1)*(w/2-r)+r*Math.cos(a),y,
               z+(side<2?1:-1)*(d/2-r)+r*Math.sin(a))
      }
    }
    for(let k=1;k<sections.length;k++)for(let i=0;i<N;i++){
      const a=(k-1)*N+i,b=(k-1)*N+(i+1)%N
      idx.push(a,a+N,b,b,a+N,b+N)
    }
    const last=(sections.length-1)*N
    for(let i=1;i<N-1;i++)idx.push(0,i,i+1,last,last+i+1,last+i)
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(v,3));g.setIndex(idx);g.computeVertexNormals()
    const flat=g.toNonIndexed();flat.computeVertexNormals();g.dispose()
    return mesh(flat,material,group)
  }
  function deck(x,y,z,w,d,r){
    loft([[y-2.7,x,z,w-4,d-4,r-1],[y-.6,x,z,w,d,r],[y,x,z,w,d,r]])
    loft([[y-.63,x,z,w+.12,d+.12,r],[y-.26,x,z,w+.12,d+.12,r]],edge,trim)
    loft([[y+.01,x,z,w-1.8,d-1.8,r-.85],[y+.16,x,z,w-1.8,d-1.8,r-.85]],roof,trim)
  }
  function rod(a,b,r,m=edge,group=trim){
    const start=new T.Vector3(...a),end=new T.Vector3(...b)
    const o=mesh(new T.CylinderGeometry(r,r,start.distanceTo(end),8),m,group)
    o.position.copy(start).lerp(end,.5)
    o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),end.sub(start).normalize())
  }

  // A bent pair of legs opens a view through the central gorge.
  building('折岭水门')
  for(const s of [-1,1]){
    const crest=s<0?116:102
    const nodes=[[0,34,0,29,31],[13,33,0,26,29],[37,23,-2,15,24],
                 [53,22,-3,16,23],[70,25,-4,19,23],[crest,25,-5,15,17]]
    loft(nodes.map(([y,x,z,w,d])=>[y,x*s,z,w,d,2.3]),glass)
    for(const side of [-1,1]){
      loft(nodes.map(([y,x,z,w,d])=>[y,s*(x+side*(w/2-2.9)),z,1.9,d+1.7,.49]))
      loft(nodes.map(([y,x,z,w,d])=>[y,s*(x+side*(w/2-1.82)),z,.33,d+1.2,.12]),edge,trim)
    }
    deck(s*34,13,2,42,39,5)
    deck(s*27,31,-1,28,33,4)
    deck(s*25,crest-11,-5,22,23,4)
    for(let i=1;i<=4;i++)box(25*s,crest-10+i*2.42,4.4,10,.18,.37,edge,trim)
  }
  deck(0,68,-3,89,28,6)
  box(0,62.9,-3,59,5,19,glass)
  for(let i=-17;i<=17;i++)box(i*1.4,62.9,6.6,.18,5,.47,edge,trim)
  for(let i=-7;i<=7;i++)box(i*2,60,-3,.54,1.1,20,edge,trim)
  // This lower path frames the water instead of closing the upper opening.
  deck(0,6,5,64,11,3.1)

  // Offset slabs meet the spine at different elevations and project toward different banks.
  building('汐台公馆')
  loft([[0,-16,-7,34,26,5],[44,-17,-9,19,20,5],[98,-20,-10,17,19,4]],glass)
  for(const s of [-1,1])loft([[0,-16+s*12,-7,2.3,28,.5],[44,-17+s*7,-9,2,22,.5],[100,-20+s*6,-10,1.8,20,.4]])
  const steps=[[7,15,5,82,46,9],[-11,34,-4,69,44,13],[4,52,-10,64,30,7],[-19,77,-5,43,37,12]]
  for(const [x,y,z,w,d,r] of steps){
    loft([[y-10,x-1,z-1,w-11,d-9,r-3],[y-2.2,x,z,w-8,d-7,r-3]],glass)
    deck(x,y,z,w,d,r)
    for(let i=-1;i<=1;i++)box(x,y-4.7+i*2.08,z+(d-7)/2,w-2*r-.7,.22,.45,edge,trim)
  }
  for(const [x,y,z,w,d] of [[-3,15,4,29,20],[-15,34,-1,22,21],[2,52,-10,18,14]]){
    loft([[y,x,z,w,d,3],[y+6.5,x,z,w-1,d-1,3]],glass)
    deck(x,y+7.4,z,w+6,d+5,4)
  }
  for(const sign of [-1,1])rod([-12,22,-6+sign*6],[20,43,-8+sign*6],1.29,stone,body)

  // Asymmetric, inhabited shell. Sections change in both rise and width along the river.
  building('潮声会堂')
  function vault(t,a,offset=0){
    const z=-37+74*t
    const r=29+Math.sin(4.9*t)*7
    const h=13+27*Math.sin(.27+2.57*t)**2
    return [8*Math.sin(t*4.83)+(r+offset)*Math.cos(a),6+(h+offset)*Math.sin(a),z]
  }
  const p=[],ix=[],M=32,N=36
  for(let j=0;j<=N;j++)for(let i=0;i<=M;i++){
    p.push(...vault(j/N,i*Math.PI/M))
    const a=j*(M+1)+i
    if(j*i>0)ix.push(a-1,a,a-M-1,a-M-1,a-M-2,a-1)
  }
  const surface=new T.BufferGeometry()
  surface.setAttribute('position',new T.Float32BufferAttribute(p,3))
  surface.setIndex(ix);surface.computeVertexNormals();mesh(surface,glass)
  for(let j=0;j<=N;j+=2){
    const line=new T.CatmullRomCurve3(Array.from({length:27},(_,i)=>new T.Vector3(...vault(j/N,Math.PI*i/26,.33))))
    mesh(new T.TubeGeometry(line,44,j%6===0?.74:.29,8,false),j%6===0?stone:edge,trim)
  }
  for(const s of [-1,1])for(let j=0;j<=N;j+=4){
    const [x,,z]=vault(j/N,s===1?0:Math.PI)
    rod([x-s*2,0,z],[x,6.2,z],.78,stone,body)
  }
  deck(0,6,0,93,89,14)
  for(const s of [-1,1]){
    box(s*29,2.1,0,14,4.2,68,glass)
    box(s*36,7.6,-9,6,3.2,31,glass)
  }
  return result
}
