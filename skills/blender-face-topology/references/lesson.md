# 从 Box 到五官环线｜课程复习笔记

原课为 [《从拉 Box 开始，人物五官布线思路技巧》](https://www.bilibili.com/video/BV1qdW269EYT/)，发布账号「blender人物建模」，片长 1:52:46。以下依据全长语音识别和 51 个抽样画面整理。时间为复习定位，可能与具体操作相差几秒。省略闲聊、广告和软件无关段落。快捷键按常用键位校正，未把模糊转写当成命令。

## 这堂课最值得记住的事

**第一根线要能改形，下一根线要有理由。** 少量控制点时，移动一处就能改变一段轮廓。过早应用细分后，原来的一处偏差会变成一片需要逐点修正的面。讲师开头用了一级细分，后面又专门反对盲目加密。两件事并不矛盾。预览用来判断曲面，应用后则改变了下一步要编辑的网格。

## 跟着时间线复习

| 跳转原课 | 讲师在做什么 | 暂停时看哪里 |
|---|---|---|
| [00:00](https://www.bilibili.com/video/BV1qdW269EYT/?t=0) · [04:00](https://www.bilibili.com/video/BV1qdW269EYT/?t=240) | 放入立方体，对齐正侧参考，调整后脑，用镜像只处理半张脸。 | 先把头顶、后脑和脸下半部的体块放对。留意中线及对称。 |
| [05:36](https://www.bilibili.com/video/BV1qdW269EYT/?t=336) · [09:10](https://www.bilibili.com/video/BV1qdW269EYT/?t=550) | 演示过早细分后很难改顺弧线，再把头部概括为简洁几何形。 | 先用少数点找到轮廓转折。复制备份后再做密度对照。 |
| [12:48](https://www.bilibili.com/video/BV1qdW269EYT/?t=768) · [14:48](https://www.bilibili.com/video/BV1qdW269EYT/?t=888) | 对齐眼区，向里收，打开眼眶，旋转检查眉弓和眼眶外缘。 | 眼眶外侧若整块向前顶，正面可能很像，斜侧却会失真。 |
| [16:24](https://www.bilibili.com/video/BV1qdW269EYT/?t=984) · [19:12](https://www.bilibili.com/video/BV1qdW269EYT/?t=1152) | 从下巴沿下颌骨向耳侧找形，定位颧弓和脸颊的起伏。 | 顺着颧部、颊下、口周看凸凹节奏，同一侧面不能一路削平。 |
| [20:48](https://www.bilibili.com/video/BV1qdW269EYT/?t=1248) · [24:00](https://www.bilibili.com/video/BV1qdW269EYT/?t=1440) | 用局部切线和连接建立眼眶、口部的走向，分别往外绕。 | 眼眶和唇缝各是一套环的起点。沿线追踪它们在面颊怎样衔接。 |
| [32:48](https://www.bilibili.com/video/BV1qdW269EYT/?t=1968) · [34:24](https://www.bilibili.com/video/BV1qdW269EYT/?t=2064) | 结合头像参考修正下颌角，分析正面过于三角的原因。 | 区分脸颊外侧的饱满和下颌角的转折。保留角度，不必把骨点刻得很硬。 |
| [36:00](https://www.bilibili.com/video/BV1qdW269EYT/?t=2160) · [44:00](https://www.bilibili.com/video/BV1qdW269EYT/?t=2640) | 先定位唇缝，调整嘴角和口周。侧面反复推敲相邻区域的收与放。 | 沿鼻底、上唇、唇缝、下唇、下巴连续读轮廓。嘴角不应只在一个平面上横移。 |
| [48:24](https://www.bilibili.com/video/BV1qdW269EYT/?t=2904) · [55:12](https://www.bilibili.com/video/BV1qdW269EYT/?t=3312) | 局部切线、重新连接，讨论什么时候用三角面。 | 旧边妨碍走向时，可先切出需要的路径再消解旧边，避免逐点硬掰。 |
| [57:20](https://www.bilibili.com/video/BV1qdW269EYT/?t=3440) · [61:12](https://www.bilibili.com/video/BV1qdW269EYT/?t=3672) | 比较细分、雕刻时局部拉扯和不同对角线造成的面转折。 | “三角面”数面的边，“五价点”数点连接的边。全四边面也可能有五价点。游戏导出前检查扭曲四边面的剖分方向。 |
| [69:12](https://www.bilibili.com/video/BV1qdW269EYT/?t=4152) · [70:24](https://www.bilibili.com/video/BV1qdW269EYT/?t=4224) | 调整眼部形状和朝向，将眼眶边向内延伸出内层，再转动视角检查边缘关系。 | 观察眼部与眶缘的间距，仰视尤其容易发现穿出或悬空。 |
| [71:36](https://www.bilibili.com/video/BV1qdW269EYT/?t=4296) · [74:24](https://www.bilibili.com/video/BV1qdW269EYT/?t=4464) | 从眼眶复制边，原地分离，转曲线、加倒角，调截面的倾斜和粗细，之后再转网格修片。 | 复制边能继承原来的三维弧线。注意这里只继承形状，动画贴合仍需另验。 |
| [81:36](https://www.bilibili.com/video/BV1qdW269EYT/?t=4896) · [87:12](https://www.bilibili.com/video/BV1qdW269EYT/?t=5232) | 从侧面看睫毛的翘起，整理多余面，继续演示复制边、分离和转曲线。 | 把睫毛根部的贴合和尖端的弯曲分开检查。 |
| [90:00](https://www.bilibili.com/video/BV1qdW269EYT/?t=5400) · [92:24](https://www.bilibili.com/video/BV1qdW269EYT/?t=5544) | 借用现有发型对照头部，继续处理口部内部，并提醒保留前面步骤。 | 展示的完整发型来自已有模型。耳朵也只概括到大形。 |
| [103:12](https://www.bilibili.com/video/BV1qdW269EYT/?t=6192) · [104:48](https://www.bilibili.com/video/BV1qdW269EYT/?t=6288) | 单独示范一撮刘海。路径控制走向，另一条曲线当倒角截面，把靠头皮一面压平。 | 先改截面再看反光。均匀圆截面容易看成绳子。 |
| [106:24](https://www.bilibili.com/video/BV1qdW269EYT/?t=6384) · [108:48](https://www.bilibili.com/video/BV1qdW269EYT/?t=6528) | 从侧面调出发根支撑、发梢下垂，再复制、扭转和前后错开相邻发束。 | 看侧面有没有空气层，发根是否接头皮，转头时前后遮挡能否变化。 |
| [110:48](https://www.bilibili.com/video/BV1qdW269EYT/?t=6648) | 回顾方块、圆环、面片等不同起手法，重新强调骨点和侧面。 | 从方块练能帮助理解拓扑。已有基础头模时，沿用合适网格同样合理。 |

## 回到 Blender 做三次短练习

以下练习由我根据课程设计，便于复用，未出现在原视频的完整操作顺序中。

1. **同一张脸，两套密度。** 保存稀疏控制笼，复制一份应用细分。两份都把颧部向外推、颊下收回，比较多少点需要重调。回到稀疏版本，标出真正缺少转折的位置。
2. **同一条眶缘，做一次闭眼。** 编辑模式选上睑边段，`Shift+D` 后右键取消移动，`P → 选中项`，物体模式转曲线。以小倒角起步。用 `Ctrl+T` 调倾斜，`Alt+S` 调控制点半径。保留曲线副本再转网格。半闭眼时检查睫毛根部是否仍贴合。
3. **同一束刘海，拍三个角度。** 先做一条主束，复制两条副束。分别改分缝位置、截面倾斜和梢端深度。隐藏材质后转到侧面，若只能靠不同颜色分辨发束，回去改路径。

键位与概念可对照 [Blender 4.2 曲线控制点手册](https://docs.blender.org/manual/en/4.2/modeling/curves/editing/control_points.html)。讲师使用的局部半透明辅助工具并非复现这些步骤的前提。
