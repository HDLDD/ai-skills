/**
 * 仅传主结构灰模，Y 向上。用不同名称标记每栋建筑的 Object3D 根节点。
 * compareMassing([east, west], {size:64, threshold:0.86}) 返回所有建筑对，
 * 按 score 降序。a、b 是名称，front、side、top 是同一朝向下的投影 IoU，
 * score 是三者均值，review 表示建议人工复查。分数范围 0 至 1。
 *
 * 每轴独立归一化，忽略位置、长宽高变化和材质。比较所有水平直角旋转与
 * 镜像。仅分析可见静态 Mesh 和 InstancedMesh 的三角形，不模拟着色器
 * 位移、骨骼、变形或透明度。三视图可能掩盖背部、内部和细小凹槽的差异。
 */
export function compareMassing(roots, {size = 64, threshold = 0.86} = {}) {
  if (!Number.isInteger(size) || size < 8 || size > 256) throw Error('size 应为 8 至 256 的整数')
  if (!(threshold >= 0 && threshold <= 1)) throw Error('threshold 应在 0 至 1 之间')
  const names = roots.map(r => r.name)
  if (names.some(n => !n?.trim()) || new Set(names).size !== names.length)
    throw Error('每栋建筑都要设置独立的根节点名称')
  const models = roots.map(root => profiles(root, size))
  const pairs = []
  for (let i = 0; i < models.length; i++) for (let j = i + 1; j < models.length; j++) {
    let best = {score:-1}
    for (const variant of models[j]) {
      const [front, side, top] = variant.map((view, k) => iou(models[i][0][k], view))
      const score = (front + side + top) / 3
      if (score > best.score) best = {a:names[i], b:names[j], score, front, side, top, review:score >= threshold}
    }
    pairs.push(best)
  }
  return pairs.sort((a,b) => b.score - a.score)
}

function profiles(root, size) {
  const lo = [Infinity,Infinity,Infinity], hi = [-Infinity,-Infinity,-Infinity], meshes = []
  root.updateWorldMatrix(true, true)
  root.traverseVisible(mesh => {
    if (!mesh.isMesh) return
    const {attributes:{position:p}, index, drawRange} = mesh.geometry
    if (!p) return
    const begin = drawRange.start, end = Math.min(begin + drawRange.count, index?.count ?? p.count)
    if (end - begin < 3) return
    const matrix = mesh.matrixWorld.clone()
    for (let instance = 0; instance < (mesh.isInstancedMesh ? mesh.count : 1); instance++) {
      if (mesh.isInstancedMesh) {
        mesh.getMatrixAt(instance, matrix)
        matrix.premultiply(mesh.matrixWorld)
      }
      const e = matrix.elements, xyz = new Float64Array(3 * (end - begin))
      for (let i = begin; i < end; i++) {
        const k = index ? index.getX(i) : i, x = p.getX(k), y = p.getY(k), z = p.getZ(k)
        for (let d = 0; d < 3; d++) {
          const v = x*e[d] + y*e[d+4] + z*e[d+8] + e[d+12]
          xyz[3*(i-begin)+d] = v
          lo[d] = Math.min(lo[d], v)
          hi[d] = Math.max(hi[d], v)
        }
      }
      meshes.push(xyz)
    }
  })
  const span = hi.map((h,i) => h - lo[i])
  if (span.some(s => !Number.isFinite(s) || s <= 0)) throw Error(root.name + ' 未找到有效的立体体量')
  const masks = [0,1,2].map(() => new Uint8Array(size * size))
  for (const xyz of meshes) {
    for (let i = 0; i < xyz.length; i++) xyz[i] = size * (xyz[i] - lo[i%3]) / span[i%3]
    for (let i = 0; i+8 < xyz.length; i += 9) {
      raster(masks[0],size,xyz,i,0,1)
      raster(masks[1],size,xyz,i,2,1)
      raster(masks[2],size,xyz,i,0,2)
    }
  }
  if (masks.some(m => !m.some(Boolean))) throw Error(root.name + ' 投影为空，请检查模型或提高 size')
  // 对整栋楼施加同一次变换，禁止各个视图各自挑选最有利的翻转。
  const variants = []
  for (const swap of [0,1]) for (const flipX of [0,1]) for (const flipZ of [0,1]) {
    const views = masks.map(() => new Uint32Array(Math.ceil(size*size/32)))
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      const k = x + y*size, u = flipX ? size-1-x : x, v = flipZ ? size-1-y : y
      views[0][k>>>5] |= masks[swap][u + y*size] << (k&31)
      views[1][k>>>5] |= masks[1-swap][(flipZ ? size-1-x : x) + y*size] << (k&31)
      views[2][k>>>5] |= masks[2][swap ? v + u*size : u + v*size] << (k&31)
    }
    variants.push(views)
  }
  return variants
}

// 按每一行像素中心处的三角形截线填充，不把架空层和大开口填成实心。
function raster(mask, size, p, start, u, v) {
  const low = Math.min(p[start+v],p[start+v+3],p[start+v+6])
  const high = Math.max(p[start+v],p[start+v+3],p[start+v+6])
  for (let y = Math.ceil(low-.5); y+.5 < high; y++) {
    let left = Infinity, right = -Infinity
    for (let i = 0; i < 3; i++) {
      const a = start+3*i, b = start+3*((i+1)%3)
      if ((p[a+v] > y+.5) === (p[b+v] > y+.5)) continue
      const x = p[a+u] + (p[b+u]-p[a+u]) * (y+.5-p[a+v]) / (p[b+v]-p[a+v])
      left = Math.min(left,x)
      right = Math.max(right,x)
    }
    if (left < right) mask.fill(1,y*size+Math.ceil(left-.5),y*size+Math.ceil(right-.5))
  }
}

function bits(x) {
  x -= (x >>> 1) & 0x55555555
  x = (x & 0x33333333) + ((x >>> 2) & 0x33333333)
  return ((x + (x >>> 4)) & 0x0f0f0f0f) * 0x01010101 >>> 24
}
function iou(a,b) {
  let intersection = 0, union = 0
  for (let i = 0; i < a.length; i++) {
    intersection += bits(a[i] & b[i])
    union += bits(a[i] | b[i])
  }
  return intersection / union
}
