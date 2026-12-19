// Turn written physics prose into speakable Chinese for TTS.
// Symbols/operators become the words a lecturer actually says; Latin variable
// names stay as letters (the TTS reads mixed zh/en text fine).

const CN_NUM = { 1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八", 9: "九" };
const FN = { sin: "正弦", cos: "余弦", tan: "正切", arcsin: "反正弦", exp: "指数", log: "对数" };

const GREEK = [
  ["ε0", "伊普西龙零"], ["εr", "伊普西龙 r"], ["ε", "伊普西龙"],
  ["μ0", "缪零"], ["μr", "缪 r"], ["μ", "缪"],
  ["η0", "艾塔零"], ["η", "艾塔"],
  ["π", "派"], ["ω", "欧米伽"],
  ["θB", "西塔 B"], ["θc", "西塔 c"], ["θi", "西塔 i"], ["θr", "西塔 r"],
  ["θt", "西塔 t"], ["θ1", "西塔一"], ["θ2", "西塔二"], ["θ", "西塔"],
  ["λ", "兰布达"], ["σs", "西格玛 s"], ["σ", "西格玛"], ["ρ", "柔"],
  ["ΦE", "电通量"], ["ΦB", "磁通量"], ["Φ", "菲"],
  ["Δz", "德尔塔 z"], ["Δt", "时间延迟"], ["Δ", "德尔塔"],
  ["α", "阿尔法"], ["β", "贝塔"], ["γ", "伽马"],
];

// Whole-formula phrases that need word order, not just token substitution.
const PHRASE = [
  [/∂[²2]\s*([A-Za-zεμηθλσωρΦΔπ][A-Za-z0-9]*)\s*\/\s*∂\s*[a-zA-Zεμ][²2]/g, "$1 对时间的二阶偏导"],
  [/∂([A-Za-zεμηθλσωρΦΔπ][A-Za-z0-9]*)\s*\/\s*∂([a-zA-Zεμ])/g, "$1 对 $2 的偏导"],
  [/∇·\(\s*([^()]+?)\s*\)/g, "$1 的散度"],
  [/∇×\(\s*([^()]+?)\s*\)/g, "$1 的旋度"],
  [/∇·([A-Za-z][A-Za-z0-9]*)/g, "$1 的散度"],
  [/∇×([A-Za-z][A-Za-z0-9]*)/g, "$1 的旋度"],
  [/∇[²2]\s*([A-Za-z][A-Za-z0-9]*)/g, "$1 的拉普拉斯"],
  [/([A-Za-z])\(([^()]*)\)/g, "$1 关于 $2 的函数"],
  [/([一-鿿])\s*\/\s*(?=[一-鿿])/g, "$1 或"],
  [/10\^\{?(-?\d)\}?/g, (m, d) => `十的${d.startsWith("-") ? "负" : ""}${CN_NUM[+d.replace("-", "")]}次方`],
  [/1\s*\/\s*([A-Za-z][A-Za-z0-9]*[²³]?)/g, "$1 分之一"],
  [/\b(sin|cos|tan)\s*([²³])\s*([A-Za-zθ][A-Za-z0-9]*)/g, "$1 $3 的$2"],
  [/\b(sin|cos|tan|arcsin|exp|log)\b/g, (m, f) => FN[f] || f],
];

const OPS = [
  [/[√]/g, "根号下"],
  [/±/g, "正负"],
  [/≈/g, "约等于"],
  [/≥/g, "不小于"],
  [/≤/g, "不大于"],
  [/[²]/g, "平方"],
  [/[³]/g, "立方"],
  [/\^/g, ""],
  [/([A-Za-z])\s*×\s*(?=[A-Za-z])/g, "$1 叉乘"],
  [/×/g, "乘以"],
  [/·/g, "点乘"],
  [/\+/g, "加"],
  [/([A-Za-z0-9)\]])\s*-\s*/g, "$1 减"],
  [/-\s*([A-Za-z0-9])/g, "负 $1"],
  [/=/g, "等于"],
  [/\//g, "除以"],
];

export function speak(text) {
  let s = text.replace(/Wi-Fi/gi, "WiFi");
  for (const [re, rep] of PHRASE) s = s.replace(re, rep);
  for (const [g, v] of GREEK) s = s.split(g).join(v);
  for (const [re, rep] of OPS) s = s.replace(re, rep);
  s = s
    .replace(/[()]/g, " ")
    .replace(/([A-Za-z])([一-鿿])/g, "$1 $2")
    .replace(/\s{2,}/g, " ")
    .replace(/\s*([。，、；：！？])\s*/g, "$1")
    .trim();
  return s;
}
