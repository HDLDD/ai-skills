# 《云阙》实机检查

从项目目录开始，当前项目可用 Skygarden 的 package.json、walk/people.js 和 Cloudrise-Walk.html 辨认。先确认文件和接口仍在。以下为 v0.22 的路径，后续以实际代码为准。

- 用 node walk/build.mjs --test 生成测试页。发布用 npm run build:walk，测试页的 window.lab 不进入发布文件。用浏览器打开离线成品，复查装扮、捏脸、动作和回到街区。
- models/heads.py 生成 walk/head-data.js。头部朝向局部负 Z，Y 向上，单位米。改下颌和眼皮时先看 walk/anatomy.js、facefit.js、portrait.js，再看 dermis.js。眉睫、嘴腔、眼球和配件都有独立顶点，调形后检查它们在表情中的遮挡。深肤色要检查唇缘，调色顺序见 facepaint.js。
- 身体形变从绑定姿态重算。检查 bodyfit.js 的肩、胸、腰、胯参数，不能把预览结果累加回原模板。锁骨和袖褶在 shoulders.js，抬臂时检查同一旋转有没有算两次。用 node test/shoulders21.mjs 检查权重与动作，用 node test/fit.mjs 检查体型极值。
- 飞行服、体型层和旅行装由 flightwear.js 从男女各自的 HM08 参考网格派生。夹克、斜襟衫及裙裤见 wardrobe-mesh.js。材质和配件见 suitpaint.js、textile.js、ornaments.js、accessory-fit.js。修改上衣后连带检查肩带、胸前装饰和领口。closet-mesh.js 负责图层选择，需核对实际绘制的索引范围。不能只比较三角形数量。
- G 打开行者手册，在捏身体里切换白模、体型层、穿搭，捏脸里试四种造型。试装时不覆盖存档。若首次修改，请先复制基线并记录当前外观。用 node test/face18.mjs 和 node test/closet.mjs 检查捏脸、混搭和重置。
- test/round22.py 记录本次实机机位，test/studies22 保存历史图及构建摘要。复用时为新迭代选新目录，更新旧版测试页路径和轮次，避免覆盖旧的对照证据。每轮检查正面、侧面、白模、四件上衣和挥手，定稿时再核对四种发型、配色、动作及衣领。灯光和取景有变化时说明差异。
