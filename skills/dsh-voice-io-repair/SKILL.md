---
name: dsh-voice-io-repair
description: 诊断并修复 DSH 桌面版的语音输入/输出链路：桌宠 pet_speak 没声音、pet_listen 报 "Speech provider is unavailable"、TTS/ASR provider 未注册、百炼 key 或 patch 配置缺失。当用户说"耳朵/嘴巴不通""听不见我""说不出话""语音输入用不了"时使用。
---

# DSH 语音 I/O 排障（嘴 / 耳）

## 概览

DSH 的语音能力是两个**独立**的 provider 通道，经常只有一个挂掉：

| 通道 | 工具 | 宿主缝 | provider 示例 |
| --- | --- | --- | --- |
| 嘴（TTS） | `pet_speak` / 桌宠朗读 | text-to-speech | `dsh-bailian-tts`、`dsh-xiaomi-tts` |
| 耳（ASR） | `pet_listen` | speech-to-text | `dsh-bailian-asr`（云）、`speech-to-text-sensevoice`（本地） |

先分开判定，别把"没声音"和"听不见"当同一个 bug。

## 判定顺序

1. **先看是哪一半坏**
   - `pet_speak` 返回 `She is reading it out loud: "..."` → 嘴通（真出声了）。
   - `pet_listen` 返回 `Speech provider is unavailable: <id>` → 耳坏，且宿主**知道这个 id**，说明配置里写了 defaultProvider 但**没有进程内注册**。
   - `pet_listen` 报插件缺失 → 根本没装语音输入插件，另路处理。

2. **验 key（排除凭证问题）**
   ```bash
   python - <<'EOF'
   import re, urllib.request, urllib.error
   t = open(r"C:\Users\<user>\.dsh\.credentials.yaml", encoding='utf-8').read()
   key = re.search(r'^\s*DASHSCOPE_API_KEY:\s*(\S+)', t, re.M).group(1)
   req = urllib.request.Request("https://dashscope.aliyuncs.com/compatible-mode/v1/models",
                                headers={"Authorization": "Bearer " + key})
   try:
       print("HTTP", urllib.request.urlopen(req, timeout=25).status)
   except urllib.error.HTTPError as e:
       print("HTTP", e.code, e.read()[:200])
   EOF
   ```
   HTTP 200 = key 有效，别再折腾凭证。

3. **验包本身能不能 apply（排除代码问题）**
   ```bash
   node -e "
   const m = await import('file:///C:/Users/<user>/.dsh/local-plugins/node_modules/dsh-bailian-asr/lib/index.js');
   let reg=null;
   m.apply({ effect:f=>f(), speechToText:{register:p=>{reg=p;return{dispose(){}}}} },
     {providerId:'bailian-qwen3-asr',model:'qwen3-asr-flash',apiKeyRef:'DASHSCOPE_API_KEY',language:'auto',timeoutMs:60000});
   console.log('registered:', reg?.info.id, reg?.preparation.snapshot());
   "
   ```
   能打出 `registered: bailian-qwen3-asr {"phase":"ready"}` → **包没问题，问题在加载**。

4. **查 patch 配置三件套**（缺一不可）
   路径：`C:\Users\<user>\.dsh\profiles\<profile>\cordis.patch.yml`
   ```yaml
   - insert:
       - id: dsh-bailian-asr        # 实例 id
         name: dsh-bailian-asr      # 包名，必须在 profile/node_modules 里可解析
         config:
           providerId: bailian-qwen3-asr
           model: qwen3-asr-flash
           apiKeyRef: DASHSCOPE_API_KEY
           language: auto
           timeoutMs: 60000
   ```
   再确认 `defaultProvider` 指的就是这个 `providerId`：
   ```yaml
   - id: speech-to-text
     config:
       defaultProvider: bailian-qwen3-asr
       language: auto
   ```
   还要确认 `profiles/<profile>/node_modules/dsh-bailian-asr` 这个 junction/symlink 存在。

5. **判断需不需要重启**
   - 只改 provider 的 **config**（比如换 model）：patch 层热重载，通常几秒生效。
   - **新增一个包/新插件实例**（insert 一条从未加载过的 name）：必须重启 DSH 进程。cordis patch 的重载只重算配置，不会 import 新模块。
   - 验证信号：重启后 `pet_listen` 不再报 unavailable，并返回识别文本。

## 坑

- **包自带 `cordis.patch.yml` 不等于被应用**。只有当包 package.json 里声明了 `dsh.bundle.patch` 才算 bundle，它的 patch 才会被自动应用。裸插件（只有 name/inject/apply）必须手工在 profile 的 `cordis.patch.yml` 里加 `insert`。
- `dsh-bailian-asr` 的 key 解析只认 `.credentials.yaml` 顶层 `DASHSCOPE_API_KEY:` 这种扁平写法；写成嵌套结构会解析不到（但 DSH 自己的 credentials 服务仍可用，插件有 fallback）。
- **麦克风 ≠ 能听见电脑自己的声音**。麦克风只能收环境声和人声；要听音乐/视频/来电，需要录"系统内部音频"（WASAPI loopback 或虚拟声卡），是另一条独立链路，别用麦克风方案硬凑。
- 改 `cordis.patch.yml` 前一定先备份：`cp cordis.patch.yml cordis.patch.yml.bak-$(date +%Y%m%d-%H%M%S)`。该文件被重置过多次，备份是唯一回滚手段。
- 桌面版没有稳定可查的应用日志（`~/.dsh/logs` 常为空），别指望日志；用"探针脚本 + 逐步复现"定位。

## 验证

```bash
# 1. 配置语法
python -c "import yaml;yaml.safe_load(open(r'C:\Users\<user>\.dsh\profiles\desktop\cordis.patch.yml',encoding='utf-8'));print('YAML OK')"
# 2. 重启后实测
#    pet_speak  → 真出声
#    pet_listen → 返回识别文本（不是 unavailable）
```
