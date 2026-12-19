---
name: motion-polish
description: 任何涉及动画的视频/图表/UI 任务必须默认应用(用户既定指令):讲解视频画面流畅度规范——缓动与 spring 优先、时长表、交错与重叠、微动填充死帧、30fps 位移纪律、转场有方向、文字不动容器动。适用于 Remotion 版面/图表/图文、Manim 动画(rate_functions)、ffmpeg 合成转场。纯静态图除外。
---

# 画面流畅度规范(motion-polish)

非公式内容的"流畅感"不靠帧率堆,靠**运动曲线 + 节奏 + 微动**。七条规范按优先级排列,
前三条是灵魂,违反任何一条画面就会显得"廉价"。

## 七条规范

1. **缓动是默认,线性是例外**。进场 `easeOutExpo/easeOutCubic`(快起长收),退场时长 =
   进场 ×0.6;位移用 spring(自然过冲);**禁止 Easing.linear 和不写 easing 的 tween**。
   为什么:人眼对匀速运动极其敏感,匀速=机械感=AI 味。
2. **时长表**:微动 0.15-0.25s;元素进出 0.3-0.5s;场景转场 0.6-0.8s;大幅位移 ≥1.0s。
   同屏多元素错帧 stagger 2-4 帧,不要齐刷刷同帧出现。
3. **重叠而非串行**:下一元素在上一元素完成 60% 时启动;两个动画之间不留"全静止间隙"
   ——这条与 manim-hybrid 的动感审计同源(8 采样帧变化像素占比 ≥0.0015,长停留必须配微动)。
4. **30fps 位移纪律**:匀速横移 >800px/s 在 30fps 下会顿挫。三选一:降速 / 加 motion
   blur(@remotion/motion-blur 的 Trail/MotionBlur,或后期 tblend)/ 整集统一 60fps。
   混用 30/60 素材 = 抖动加倍,禁止。
5. **微动填充死帧**:长旁白停留时给背景层持续微动(网格漂移 1-2px/帧、呼吸 scale
   1.00→1.015、光效/粒子缓移);**文字与关键数字本体不动**(可读性优先),动的是容器。
6. **转场有方向**:相邻场景进出方向一致(左进则左出),交叉溶解只用于同义内容,换主题
   才硬切;ffmpeg 合成侧用 `xfade=duration=0.6`(段间需重叠时长,现 compose 是硬切,
   需要时在 concat 前加)。
7. **先快后慢、先慢后快不可混**:同一场景所有元素用同一族缓动曲线,两族曲线混用 =
   各动各的散架感。

## Remotion 标准进场(Remotion 4.x,直接抄)

```tsx
import { interpolate, spring, useVideoConfig, Easing } from "remotion";

const { fps } = useVideoConfig();
const t = frame - enterAt;

// 位移:spring——damping 12 有轻过冲(活泼),damping 200 无过冲(沉稳)
const slide = spring({ frame: t, fps, config: { damping: 12, stiffness: 120, mass: 0.8 } });
// 透明度:不用 spring(会过冲到 >1),用 interpolate + easeOutCubic
const opacity = interpolate(t, [0, 10], [0, 1], {
  easing: Easing.out(Easing.cubic), extrapolateRight: "clamp",
});

// style={{ opacity, transform: `translateX(${(1 - slide) * 40}px)` }}
```

交错:
```tsx
{items.map((it, i) => (
  <Sequence key={i} from={enterAt + i * 3}>   {/* 每项错 3 帧 */}
    <Item data={it} />
  </Sequence>
))}
```

## Manim 对照

- 默认 `Write/Create/FadeIn` 自带 `rate_functions.smooth`(缓出),够用;
- 需要更陡收敛:`b.play(..., rate_func=lambda t: 1 - 2 ** (-10 * t))`(ease_out_expo);
- 节拍编排照 manim-hybrid-pipeline 的 Beat 类,动画间不留静隙。

## 完成标准

动感审计通过(≥0.0015)+ contact sheet 无死帧格 + 快速拖动进度条目测无顿挫。
"看起来流畅"的可执行定义:**任何 0.5s 窗口内画面都在变,且变化都有缓动**。
